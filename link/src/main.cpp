// SkyforgeLink: the live link between Skyforge and a game Skyforge's Play started (docs/live-link.md).
//
// Loaded by SKSE. It reads SkyforgeLink.json beside it ({port, key}, written by Play for this one run); without it, it
// does nothing. Once the game's data is loaded it connects OUT to Skyforge on 127.0.0.1: a worker thread long-polls
// GET /api/live/next for commands, runs each on the game's own thread (SKSE task interface), and posts what happened
// to POST /api/live/report. A fault inside a command is caught and reported, never taken to the desktop.
//
// Copyright (C) 2026 Skyforge. GPL-3.0-or-later (it links CommonLibSSE-NG, which is): see link/LICENSE.

#include <RE/Skyrim.h>
#include <SKSE/SKSE.h>

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <winhttp.h>

#include <atomic>
#include <chrono>
#include <cmath>
#include <vector>
#include <filesystem>
#include <fstream>
#include <functional>
#include <string>
#include <thread>
#include <unordered_map>

#include <nlohmann/json.hpp>

using json = nlohmann::json;

// (Skyforge recognises its own DLL by this mark before ever writing over a file of this name: liveserve._ours)
extern "C" __declspec(dllexport) const char SkyforgeLinkMark[] = "SkyforgeLink by Skyforge";

namespace {
	std::wstring  g_dir;
	int           g_port = 0;
	std::string   g_key;
	std::atomic_bool g_started{ false };
	std::atomic_bool g_stop{ false };

	std::wstring Widen(const std::string& s)
	{
		if (s.empty())
			return {};
		int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
		std::wstring w(n, L'\0');
		MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
		return w;
	}

	std::string Escape(const std::string& s)
	{
		static const char* hex = "0123456789ABCDEF";
		std::string out;
		for (unsigned char c : s) {
			if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~')
				out += (char)c;
			else {
				out += '%';
				out += hex[c >> 4];
				out += hex[c & 15];
			}
		}
		return out;
	}

	// One HTTP request to Skyforge (WinHTTP: Windows' own, nothing to ship). Returns the body, or "" on any failure
	// (status set to 0 then).
	std::string Http(const wchar_t* verb, const std::string& path, const std::string& body, int timeoutMs, int& status)
	{
		status = 0;
		std::string out;
		HINTERNET s = WinHttpOpen(L"SkyforgeLink/1", WINHTTP_ACCESS_TYPE_NO_PROXY, WINHTTP_NO_PROXY_NAME,
			WINHTTP_NO_PROXY_BYPASS, 0);
		if (!s)
			return out;
		WinHttpSetTimeouts(s, 3000, 3000, timeoutMs, timeoutMs);
		HINTERNET c = WinHttpConnect(s, L"127.0.0.1", (INTERNET_PORT)g_port, 0);
		HINTERNET r = c ? WinHttpOpenRequest(c, verb, Widen(path).c_str(), nullptr, WINHTTP_NO_REFERER,
							  WINHTTP_DEFAULT_ACCEPT_TYPES, 0) :
		                  nullptr;
		if (r) {
			const wchar_t* hdr = L"Content-Type: application/json\r\n";
			BOOL ok = WinHttpSendRequest(r, hdr, (DWORD)-1L, body.empty() ? WINHTTP_NO_REQUEST_DATA : (LPVOID)body.data(),
				(DWORD)body.size(), (DWORD)body.size(), 0);
			if (ok && WinHttpReceiveResponse(r, nullptr)) {
				DWORD code = 0, len = sizeof(code);
				WinHttpQueryHeaders(r, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX,
					&code, &len, WINHTTP_NO_HEADER_INDEX);
				status = (int)code;
				DWORD avail = 0;
				while (WinHttpQueryDataAvailable(r, &avail) && avail) {
					std::string chunk(avail, '\0');
					DWORD got = 0;
					if (!WinHttpReadData(r, chunk.data(), avail, &got) || !got)
						break;
					out.append(chunk.data(), got);
				}
			}
			WinHttpCloseHandle(r);
		}
		if (c)
			WinHttpCloseHandle(c);
		WinHttpCloseHandle(s);
		return out;
	}

	void Report(json j)
	{
		j["key"] = g_key;
		int status = 0;
		Http(L"POST", "/api/live/report", j.dump(), 5000, status);
	}

	// ---------------------------------------------------------------- commands (run on the game's thread)
	struct Fault
	{
		DWORD code = 0;
	};

	int Filter(EXCEPTION_POINTERS* info, Fault* f)
	{
		switch (info->ExceptionRecord->ExceptionCode) {
		case EXCEPTION_ACCESS_VIOLATION:
		case EXCEPTION_ARRAY_BOUNDS_EXCEEDED:
		case EXCEPTION_DATATYPE_MISALIGNMENT:
		case EXCEPTION_ILLEGAL_INSTRUCTION:
		case EXCEPTION_INT_DIVIDE_BY_ZERO:
		case EXCEPTION_PRIV_INSTRUCTION:
			f->code = info->ExceptionRecord->ExceptionCode;
			return EXCEPTION_EXECUTE_HANDLER;
		default:
			return EXCEPTION_CONTINUE_SEARCH;
		}
	}

	void Invoke(std::function<void()>* work) { (*work)(); }

	// (no objects with destructors in this frame: MSVC refuses them beside __try)
	bool Guarded(std::function<void()>* work, Fault* f)
	{
		__try {
			Invoke(work);
			return true;
		} __except (Filter(GetExceptionInformation(), f)) {
			return false;
		}
	}

	void RunConsole(const std::string& line)
	{
		auto* factory = RE::IFormFactory::GetConcreteFormFactoryByType<RE::Script>();
		auto* script = factory ? factory->Create() : nullptr;
		if (!script)
			throw std::runtime_error("the game made no script to run it");
		script->SetCommand(line);
		script->CompileAndRun(nullptr);
		delete script;
	}

	// Step 1: placed things as Skyforge has them now. A thing is found by the file that made it and its form ID in that
	// file (so the load order's slots don't matter). Turned before it's moved, as the game's own placing does; a thing
	// Skyforge had removed is enabled again only when Skyforge says so ('show'): the game's own initially-disabled
	// things stay as they are.
	// Step 2: things placed since Save. 'place' makes the reference in its cell (outside: the cell's world too) and
	// remembers it by Skyforge's '+' key; later entries with only that key find it there; 'gone' takes it away again
	// (disabled, and deleted when this link made it). The play plugin's own are found by file + form ID like the rest.
	std::unordered_map<std::string, RE::ObjectRefHandle> g_placed;   // (game thread only)

	RE::TESForm* Lookup(const json& j)
	{
		auto* data = RE::TESDataHandler::GetSingleton();
		if (!data || !j.is_object())
			return nullptr;
		return data->LookupForm(j.value("id", 0u) & 0xFFFFFF, j.value("plugin", std::string()));
	}

	RE::NiPointer<RE::TESObjectREFR> Find(const json& r)
	{
		if (r.contains("plugin")) {
			auto* form = Lookup(r);
			return RE::NiPointer<RE::TESObjectREFR>(form ? form->AsReference() : nullptr);
		}
		auto it = g_placed.find(r.value("key", std::string()));
		return it == g_placed.end() ? nullptr : it->second.get();
	}

	bool Place(const json& r)
	{
		auto* form = Lookup(r.value("base", json::object()));
		auto* base = form ? form->As<RE::TESBoundObject>() : nullptr;
		auto* cform = Lookup(r.value("cell", json::object()));
		auto* cell = cform ? cform->As<RE::TESObjectCELL>() : nullptr;
		const auto p = r.value("p", std::vector<float>{});
		if (!base || !cell || p.size() != 6)
			return false;
		auto* world = cell->IsExteriorCell() ? cell->GetRuntimeData().worldSpace : nullptr;
		auto handle = RE::TESDataHandler::GetSingleton()->CreateReferenceAtLocation(base, RE::NiPoint3(p[0], p[1], p[2]),
			RE::NiPoint3(p[3], p[4], p[5]), cell, world, nullptr, nullptr, RE::ObjectRefHandle(), false, false);
		auto ref = handle.get();
		if (!ref)
			return false;
		const float s = r.value("s", 1.0f);
		if (std::abs(s - 1.0f) > 0.0001f)
			ref->SetScale(s);
		g_placed[r.value("key", std::string())] = handle;
		return true;
	}

	json ApplyRefs(const json& refs)
	{
		json missing = json::array();
		int done = 0;
		for (const auto& r : refs) {
			const auto key = r.value("key", std::string());
			if (r.value("place", false)) {
				if (Place(r))
					++done;
				else
					missing.push_back(key);
				continue;
			}
			auto ref = Find(r);
			if (r.value("gone", false)) {
				if (ref) {
					if (!ref->IsDisabled())
						ref->Disable();
					if (g_placed.erase(key))
						ref->SetDelete(true);
				}
				++done;
				continue;
			}
			if (!ref) {
				missing.push_back(key);
				continue;
			}
			if (r.value("removed", false)) {
				if (!ref->IsDisabled())
					ref->Disable();
				++done;
				continue;
			}
			const auto p = r.value("p", std::vector<float>{});
			if (p.size() == 6) {
				ref->SetAngle(RE::NiPoint3(p[3], p[4], p[5]));
				ref->SetPosition(RE::NiPoint3(p[0], p[1], p[2]));
			}
			const float s = r.value("s", 1.0f);
			if (std::abs(ref->GetScale() - s) > 0.0001f)
				ref->SetScale(s);
			if (r.value("show", false) && ref->IsDisabled())
				ref->Enable(false);
			++done;
		}
		return { { "done", done }, { "missing", missing } };
	}

	void Run(const json& cmd)
	{
		const auto id = cmd.value("id", 0);
		const auto kind = cmd.value("kind", std::string());
		json done{ { "kind", "done" }, { "id", id }, { "ok", true } };
		std::string error;
		std::function<void()> work = [&]() {
			try {
				if (kind == "notify")
					RE::SendHUDMessage::ShowHUDMessage(cmd.value("text", std::string()).c_str());
				else if (kind == "console")
					RunConsole(cmd.value("line", std::string()));
				else if (kind == "refs")
					done["result"] = ApplyRefs(cmd.value("refs", json::array()));
				else
					error = "unknown command " + kind;
			} catch (const std::exception& e) {
				error = e.what();
			}
		};
		Fault f;
		if (!Guarded(&work, &f)) {
			char buf[64];
			snprintf(buf, sizeof(buf), "the game faulted (0x%08lX); save to a new slot", f.code);
			error = buf;
		}
		if (!error.empty()) {
			done["ok"] = false;
			done["error"] = error;
		}
		std::thread([done]() { Report(done); }).detach();
	}

	// ---------------------------------------------------------------- the worker thread
	void Loop()
	{
		const auto& v = REL::Module::get().version();
		Report({ { "kind", "hello" }, { "game", v.string(".") }, { "skse", std::to_string(SKSE::GetSKSEVersion()) },
			{ "pid", (int)GetCurrentProcessId() } });
		const std::string path = "/api/live/next?wait=20&key=" + Escape(g_key);
		int failures = 0;
		while (!g_stop) {
			int status = 0;
			const auto body = Http(L"GET", path, "", 30000, status);
			if (status != 200) {
				// (Skyforge closed, or a new Play made a new key: stop after a while, never spin)
				if (status == 403 || ++failures > 60)
					break;
				std::this_thread::sleep_for(std::chrono::seconds(2));
				continue;
			}
			failures = 0;
			json got = json::parse(body, nullptr, false);
			if (got.is_discarded())
				continue;
			if (got.value("stop", false))
				break;
			for (const auto& cmd : got.value("run", json::array())) {
				SKSE::GetTaskInterface()->AddTask([cmd]() { Run(cmd); });
			}
		}
		SKSE::log::info("SkyforgeLink: the link has ended");
	}

	bool ReadConf()
	{
		std::ifstream f(std::filesystem::path(g_dir) / L"SkyforgeLink.json");
		if (!f)
			return false;
		json j = json::parse(f, nullptr, false);
		if (j.is_discarded() || j.value("skyforge", 0) != 1)
			return false;
		g_port = j.value("port", 0);
		g_key = j.value("key", std::string());
		return g_port > 0 && !g_key.empty();
	}

	void OnMessage(SKSE::MessagingInterface::Message* m)
	{
		if (m->type == SKSE::MessagingInterface::kDataLoaded && !g_started.exchange(true)) {
			std::thread(Loop).detach();
		}
	}
}

SKSEPluginLoad(const SKSE::LoadInterface* skse)
{
	SKSE::Init(skse);
	wchar_t buf[MAX_PATH] = {};
	HMODULE self = nullptr;
	GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
		reinterpret_cast<LPCWSTR>(&OnMessage), &self);
	GetModuleFileNameW(self, buf, MAX_PATH);
	g_dir = std::filesystem::path(buf).parent_path().wstring();
	if (!ReadConf()) {
		SKSE::log::info("SkyforgeLink: no SkyforgeLink.json from Skyforge's Play: staying off");
		return true;
	}
	SKSE::GetMessagingInterface()->RegisterListener(OnMessage);
	SKSE::log::info("SkyforgeLink: linking to Skyforge on port {}", g_port);
	return true;
}
