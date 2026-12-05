// Shared by the launcher and the installer.
using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

static class Common
{
    public const string Name = "Skyforge";
    public const string ExeName = "Skyforge.exe";
    public const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\Skyforge";
    // Names for "is it running?", "please quit" (the installer, so files can be replaced) and
    // "show your window" (starting it again). One set per install folder, so copies in different
    // folders don't get in each other's way.
    public static string Tag(string root)
    {
        using (var sha = System.Security.Cryptography.SHA1.Create())
        {
            var h = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(Path.GetFullPath(root).TrimEnd('\\').ToLowerInvariant()));
            return BitConverter.ToString(h, 0, 6).Replace("-", "");
        }
    }
    public static string QuitEventName(string root) { return "Skyforge.QuitRequest." + Tag(root); }
    public static string MutexName(string root) { return "Skyforge.Launcher." + Tag(root); }
    public static string ShowEventName(string root) { return "Skyforge.ShowRequest." + Tag(root); }
    // what version 1.0 used (one for the whole computer), so updating from it still closes it
    const string LegacyQuitEvent = "Skyforge.QuitRequest", LegacyMutex = "Skyforge.Launcher";

    // Allow paths over 260 characters ("\\?\" paths). Call first thing in Main.
    public static void EnableLongPaths()
    {
        AppContext.SetSwitch("Switch.System.IO.UseLegacyPathHandling", false);
        AppContext.SetSwitch("Switch.System.IO.BlockLongPaths", false);
    }

    public static string Long(string p)
    {
        if (p.StartsWith(@"\\?\")) return p;
        return @"\\?\" + Path.GetFullPath(p);
    }

    // Coding agents' links to Skyforge (app\mcp_stdio.py run by this folder's Python: Claude Code starts one per open
    // session, and keeps it as long as the session lives). They only pass messages to Skyforge's own server, so updating
    // or removing Skyforge closes them; their sessions reconnect (Claude Code: /mcp) or are restarted. Before test42 they
    // kept the Python folder in use and Setup stopped with "Could not replace …\python" (the owner, 5 Dec 2026).
    // Returns how many were closed.
    public static int CloseAgentLinks(string root)
    {
        int n = 0;
        string py = Path.GetFullPath(Path.Combine(root, "python")).TrimEnd('\\') + "\\";
        try
        {
            using (var q = new System.Management.ManagementObjectSearcher(
                "SELECT ProcessId, ExecutablePath, CommandLine FROM Win32_Process WHERE Name = 'python.exe' OR Name = 'pythonw.exe'"))
                foreach (System.Management.ManagementObject o in q.Get())
                {
                    string exe = o["ExecutablePath"] as string, cmd = o["CommandLine"] as string;
                    if (exe == null || cmd == null) continue;
                    try { exe = Path.GetFullPath(exe); } catch { }      // (short 8.3 names and long ones alike)
                    if (!exe.StartsWith(py, StringComparison.OrdinalIgnoreCase)) continue;
                    if (cmd.IndexOf("mcp_stdio.py", StringComparison.OrdinalIgnoreCase) < 0) continue;
                    try
                    {
                        var p = Process.GetProcessById(Convert.ToInt32(o["ProcessId"]));
                        p.Kill();
                        p.WaitForExit(5000);
                        n++;
                    }
                    catch { }
                }
        }
        catch { }
        return n;
    }

    public static void DeleteTree(string dir)
    {
        string d = Long(dir);
        if (Directory.Exists(d)) Directory.Delete(d, true);
    }

    public static string DefaultFolder()
    {
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Name);
    }

    // Where Skyforge keeps its own files (settings, log, running file, backups): its folder, or when that can't be
    // written (a portable copy in Program Files) %LOCALAPPDATA%\Skyforge: the same rule as app/home.py, so the
    // launcher and the server agree without telling each other.
    public static string Home(string root)
    {
        try
        {
            string probe = Path.Combine(root, ".skyforge-write-test-" + Process.GetCurrentProcess().Id);
            File.WriteAllText(probe, "x");
            File.Delete(probe);
            return root;
        }
        catch { }
        string alt = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Skyforge");
        try { Directory.CreateDirectory(alt); } catch { }
        return alt;
    }

    public static string RunningFile(string root) { return Path.Combine(Home(root), "skyforge_running.json"); }

    // The address of a Skyforge that is running from this folder, or null. A busy one counts (its process there and
    // listening on its port): asked with a 2 s limit, a busy Skyforge looked gone (PIN2's "could not start", 2026-11-02)
    public static string RunningUrl(string root)
    {
        try
        {
            string text = File.ReadAllText(RunningFile(root));
            Match m = Regex.Match(text, "\"url\"\\s*:\\s*\"([^\"]+)\"");
            Match pid = Regex.Match(text, "\"pid\"\\s*:\\s*(\\d+)");
            Match port = Regex.Match(text, "\"port\"\\s*:\\s*(\\d+)");
            if (!m.Success || !pid.Success || !port.Success) return null;
            using (var p = Process.GetProcessById(int.Parse(pid.Groups[1].Value)))
                if (p.HasExited) return null;
            using (var c = new System.Net.Sockets.TcpClient())
            {
                if (!c.ConnectAsync("127.0.0.1", int.Parse(port.Groups[1].Value)).Wait(2000)) return null;
                return m.Groups[1].Value;
            }
        }
        catch { return null; }
    }

    // Whether the running Skyforge's mod has unsaved changes (false when it can't be asked)
    public static bool HasUnsaved(string root)
    {
        string url = RunningUrl(root);
        if (url == null) return false;
        try
        {
            var req = (HttpWebRequest)WebRequest.Create(url + "api/changes?since=2000000000");
            req.Timeout = 5000;
            req.Proxy = null;
            req.Headers.Add("X-Skyforge-Window", "launcher");
            using (var res = req.GetResponse())
            using (var s = new StreamReader(res.GetResponseStream(), Encoding.UTF8))
                return Regex.IsMatch(s.ReadToEnd(), "\"unsaved\"\\s*:\\s*true");
        }
        catch { return false; }
    }

    // The running Skyforge's File > Save. Null when saved, else what went wrong.
    public static string SaveMod(string root)
    {
        string url = RunningUrl(root);
        if (url == null) return "Skyforge isn't answering.";
        try
        {
            var req = (HttpWebRequest)WebRequest.Create(url + "api/save");
            req.Method = "POST";
            req.Timeout = req.ReadWriteTimeout = 300000;
            req.Proxy = null;
            req.ContentType = "application/json";
            req.Headers.Add("X-Skyforge-Window", "launcher");
            byte[] body = Encoding.ASCII.GetBytes("{}");
            req.ContentLength = body.Length;
            using (var s = req.GetRequestStream()) s.Write(body, 0, body.Length);
            using (req.GetResponse()) { }
            return null;
        }
        catch (WebException e)
        {
            try
            {
                using (var s = new StreamReader(e.Response.GetResponseStream(), Encoding.UTF8))
                {
                    var m = Regex.Match(s.ReadToEnd(), "\"error\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"");
                    if (m.Success) return Regex.Unescape(m.Groups[1].Value);
                }
            }
            catch { }
            return e.Message;
        }
        catch (Exception e) { return e.Message; }
    }

    // Ask a running Skyforge to stop (discard: its unsaved changes thrown away, "Don't save"; otherwise they stay in
    // the recovery copy). True when it has stopped.
    public static bool AskToQuit(string root, int waitMs, bool discard = false)
    {
        string url = RunningUrl(root);
        if (url == null) return true;
        try
        {
            var req = (HttpWebRequest)WebRequest.Create(url + "api/quit");
            req.Method = "POST";
            req.Timeout = 3000;
            req.Proxy = null;
            req.ContentLength = 0;
            req.Headers.Add("X-Skyforge-Quit", "1");
            if (discard) req.Headers.Add("X-Skyforge-Discard", "1");
            using (req.GetResponse()) { }
        }
        catch { }
        var sw = Stopwatch.StartNew();
        while (sw.ElapsedMilliseconds < waitMs)
        {
            Thread.Sleep(250);
            if (RunningUrl(root) == null) return true;
        }
        return false;
    }

    public static void OpenUrl(string url)
    {
        try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); } catch { }
    }

    // A Windows shortcut (.lnk), through the shell's documented shortcut interface (IShellLink).
    public static void Shortcut(string lnk, string target, string workDir, string description)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(lnk));
        var link = (IShellLinkW)new ShellLink();
        link.SetPath(target);
        link.SetWorkingDirectory(workDir);
        link.SetIconLocation(target, 0);
        link.SetDescription(description);
        ((IPersistFile)link).Save(lnk, true);
    }

    public static string ShortcutTarget(string lnk)
    {
        try
        {
            var link = (IShellLinkW)new ShellLink();
            ((IPersistFile)link).Load(lnk, 0);
            var sb = new StringBuilder(1024);
            link.GetPath(sb, sb.Capacity, IntPtr.Zero, 0);
            return sb.ToString();
        }
        catch { return ""; }
    }

    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    class ShellLink { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    interface IShellLinkW
    {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder file, int cch, IntPtr findData, int flags);
        void GetIDList(out IntPtr idl);
        void SetIDList(IntPtr idl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder name, int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string name);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder dir, int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string dir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder args, int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string args);
        void GetHotkey(out short hotkey);
        void SetHotkey(short hotkey);
        void GetShowCmd(out int showCmd);
        void SetShowCmd(int showCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int cch, out int icon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string path, int icon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string path, int reserved);
        void Resolve(IntPtr hwnd, int flags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string file);
    }

    public static string StartMenuLink()
    {
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), Name + ".lnk");
    }

    public static string DesktopLink()
    {
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Name + ".lnk");
    }

    // Tell the launcher running from this folder to quit (it stops the Skyforge cleanly first).
    public static void SignalLauncherQuit(string root, int waitMs)
    {
        Signal(QuitEventName(root), MutexName(root), waitMs);
        // a 1.0 launcher, if that's what is installed here
        string exe = Path.Combine(root, ExeName);
        bool legacyHere = false;
        try
        {
            foreach (var p in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(ExeName)))
                try { if (string.Equals(p.MainModule.FileName, exe, StringComparison.OrdinalIgnoreCase)) legacyHere = true; } catch { }
        }
        catch { }
        if (legacyHere) Signal(LegacyQuitEvent, LegacyMutex, waitMs);
    }

    static void Signal(string eventName, string mutexName, int waitMs)
    {
        try
        {
            EventWaitHandle ev;
            if (!EventWaitHandle.TryOpenExisting(eventName, out ev)) return;
            ev.Set();
            var sw = Stopwatch.StartNew();
            while (sw.ElapsedMilliseconds < waitMs)
            {
                Mutex m;
                if (!Mutex.TryOpenExisting(mutexName, out m)) return;
                m.Dispose();
                Thread.Sleep(250);
            }
        }
        catch { }
    }

    // ---- Skyforge's own taskbar button (not Edge's, not another app's) ----
    // Windows groups taskbar buttons by app ID. Skyforge's window is an Edge app window, so on its own it sits in
    // Edge's group (with every other Edge app window, Morrowind Workshop's too). The window, the tray program and the
    // Start menu shortcut all carry Skyforge's own ID, so they share one button of their own, with Skyforge's icon,
    // and pinning it starts Skyforge.exe.
    public const string AppId = "Nemo.Skyforge";

    [DllImport("shell32.dll")] static extern int SetCurrentProcessExplicitAppUserModelID([MarshalAs(UnmanagedType.LPWStr)] string id);
    [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr hwnd, ref Guid riid, [Out, MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
    [DllImport("ole32.dll")] static extern int PropVariantClear(ref PropVariant pv);

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    public struct PropertyKey { public Guid fmtid; public uint pid; public PropertyKey(Guid g, uint p) { fmtid = g; pid = p; } }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    public struct PropVariant
    {
        [FieldOffset(0)] public ushort vt;
        [FieldOffset(8)] public IntPtr p;
        public static PropVariant Text(string s) { var v = new PropVariant(); v.vt = 31; v.p = Marshal.StringToCoTaskMemUni(s); return v; }   // VT_LPWSTR
    }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    public interface IPropertyStore
    {
        void GetCount(out uint n);
        void GetAt(uint i, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropVariant v);
        void SetValue(ref PropertyKey key, ref PropVariant v);
        void Commit();
    }

    static readonly Guid AumFmt = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
    static PropertyKey KeyId = new PropertyKey(AumFmt, 5), KeyRelaunchCommand = new PropertyKey(AumFmt, 2),
                       KeyRelaunchIcon = new PropertyKey(AumFmt, 3), KeyRelaunchName = new PropertyKey(AumFmt, 4);

    static void Put(IPropertyStore s, PropertyKey key, string value)
    {
        var v = PropVariant.Text(value);
        try { s.SetValue(ref key, ref v); } finally { PropVariantClear(ref v); }
    }

    // The tray program's own ID (call first thing in Main)
    public static void UseAppId() { try { SetCurrentProcessExplicitAppUserModelID(AppId); } catch { } }

    // An Edge window showing Skyforge: Skyforge's button, icon and relaunch command (exe: Skyforge.exe)
    public static bool BrandWindow(IntPtr hwnd, string exe)
    {
        try
        {
            var iid = typeof(IPropertyStore).GUID;
            IPropertyStore s;
            if (SHGetPropertyStoreForWindow(hwnd, ref iid, out s) != 0 || s == null) return false;
            try
            {
                Put(s, KeyRelaunchCommand, "\"" + exe + "\"");
                Put(s, KeyRelaunchIcon, exe + ",0");
                Put(s, KeyRelaunchName, Name);
                Put(s, KeyId, AppId);                    // (the ID last, once the relaunch details are there)
            }
            finally { Marshal.ReleaseComObject(s); }
            return true;
        }
        catch { return false; }
    }

    // A shortcut that opens in Skyforge's own taskbar group
    public static void ShortcutAppId(string lnk)
    {
        try
        {
            var link = new ShellLink();
            ((IPersistFile)link).Load(lnk, 2);           // (STGM_READWRITE)
            var s = (IPropertyStore)link;
            Put(s, KeyId, AppId);
            s.Commit();
            ((IPersistFile)link).Save(lnk, true);
        }
        catch { }
    }
}
