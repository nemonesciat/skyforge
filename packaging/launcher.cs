// Skyforge.exe: starts Skyforge (its own Python, no console window) and keeps
// an icon in the notification area to open it again, see its log, or quit.
// "Skyforge.exe /uninstall" removes it (Windows' "Installed apps" calls that).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

static class Launcher
{
    // (a property, not a field: nothing may touch file paths before EnableLongPaths runs)
    public static string Root { get { return AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\'); } }

    [STAThread]
    static int Main(string[] args)
    {
        Common.EnableLongPaths();
        Common.UseAppId();
        Application.EnableVisualStyles();
        if (args.Length > 0 && args[0].Equals("/uninstall", StringComparison.OrdinalIgnoreCase))
            return Uninstaller.Run(args.Contains("/quiet"));
        if (args.Length >= 3 && args[0].Equals("/uninstall-finish", StringComparison.OrdinalIgnoreCase))
        {
            int pid; int.TryParse(args[2], out pid);
            return Uninstaller.Finish(args[1], args.Contains("/keepdata"), args.Contains("/quiet"), pid);
        }
        bool first;
        using (var mutex = new Mutex(true, Common.MutexName(Root), out first))
        {
            if (!first)
            {
                // already running: ask it to bring its window to the front
                EventWaitHandle show;
                if (EventWaitHandle.TryOpenExisting(Common.ShowEventName(Root), out show)) show.Set();
                else { string url = Common.RunningUrl(Root); if (url != null) Common.OpenUrl(url); }
                return 0;
            }
            string running = Common.RunningUrl(Root);
            if (running != null) { Common.OpenUrl(running); return 0; }   // started some other way
            // Skyforge keeps its backups, releases and settings next to itself (the portable download can be anywhere)
            try { string probe = Path.Combine(Root, ".write-test"); File.WriteAllText(probe, ""); File.Delete(probe); }
            catch
            {
                MessageBox.Show("Skyforge can't save in this folder:\n" + Root + "\n\nMove the Skyforge folder " +
                    "somewhere you can save files, such as Documents or the desktop, and start it from there.",
                    Common.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return 1;
            }
            if (!File.Exists(Path.Combine(Root, "python", "pythonw.exe")))
            {
                MessageBox.Show("Skyforge's files are missing (python folder). Please run the setup again.",
                                Common.Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
            using (var tray = new Tray()) Application.Run(tray);
        }
        return 0;
    }
}

class Tray : ApplicationContext
{
    readonly NotifyIcon icon;
    readonly Process proc;
    readonly StreamWriter logw;
    readonly string logPath;
    readonly EventWaitHandle quitEvent;
    readonly SynchronizationContext ui;
    volatile bool quitting;

    public Tray()
    {
        ui = new WindowsFormsSynchronizationContext();
        SynchronizationContext.SetSynchronizationContext(ui);
        string root = Launcher.Root;
        string home = Common.Home(root);       // (its own folder, or %LOCALAPPDATA%\Skyforge when that's read-only)
        logPath = Path.Combine(home, "skyforge.log");
        try { if (File.Exists(logPath)) File.Copy(logPath, Path.Combine(home, "skyforge.previous.log"), true); } catch { }
        logw = new StreamWriter(new FileStream(logPath, FileMode.Create, FileAccess.Write, FileShare.ReadWrite), new UTF8Encoding(false));
        logw.AutoFlush = true;
        logw.WriteLine("Skyforge " + BuildInfo.Version + " started " + DateTime.Now);

        icon = new NotifyIcon();
        icon.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        icon.Text = "Skyforge";
        var menu = new ContextMenuStrip();
        var open = menu.Items.Add("Open Skyforge", null, (s, e) => OpenSkyforge());
        open.Font = new Font(open.Font, FontStyle.Bold);
        menu.Items.Add("Open in my web browser", null, (s, e) =>
        {
            string url = Common.RunningUrl(Launcher.Root);
            if (url != null) Common.OpenUrl(url);
        });
        menu.Items.Add("Show log", null, (s, e) => ShowLog());
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Quit", null, (s, e) => Quit(true));
        icon.ContextMenuStrip = menu;
        icon.DoubleClick += (s, e) => OpenSkyforge();
        icon.Visible = true;

        // pythonw: the windowless Python, made for programs like this one
        var psi = new ProcessStartInfo(Path.Combine(root, "python", "pythonw.exe"),
                                       "-X utf8 \"" + Path.Combine(root, "app", "server.py") + "\" --no-browser");
        psi.WorkingDirectory = root;
        psi.UseShellExecute = false;
        psi.RedirectStandardOutput = true;
        psi.RedirectStandardError = true;
        psi.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
        psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        psi.EnvironmentVariables.Remove("PYTHONHOME");
        psi.EnvironmentVariables.Remove("PYTHONPATH");
        proc = new Process { StartInfo = psi, EnableRaisingEvents = true };
        proc.OutputDataReceived += (s, e) => Log(e.Data);
        proc.ErrorDataReceived += (s, e) => Log(e.Data);
        proc.Exited += (s, e) => ui.Post(_ => OnExited(), null);
        try
        {
            proc.Start();
            proc.BeginOutputReadLine();
            proc.BeginErrorReadLine();
        }
        catch (Exception ex)
        {
            MessageBox.Show("Skyforge could not start:\n" + ex.Message, Common.Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            ExitThread();
            return;
        }
        // the installer (when updating) asks us to quit through this (no question: unsaved changes stay in the
        // recovery copy and are offered again after the update)
        quitEvent = new EventWaitHandle(false, EventResetMode.AutoReset, Common.QuitEventName(Launcher.Root));
        var t = new Thread(() => { quitEvent.WaitOne(); ui.Post(_ => Quit(false), null); }) { IsBackground = true };
        t.Start();
        // starting Skyforge again brings its window to the front through this
        showEvent = new EventWaitHandle(false, EventResetMode.AutoReset, Common.ShowEventName(Launcher.Root));
        new Thread(() => { while (true) { showEvent.WaitOne(); ui.Post(_ => OpenSkyforge(), null); } }) { IsBackground = true }.Start();

        // open the window as soon as Skyforge answers, then quit when that window is closed
        new Thread(() =>
        {
            var sw = Stopwatch.StartNew();
            while (!quitting && Common.RunningUrl(Launcher.Root) == null && sw.ElapsedMilliseconds < 120000) Thread.Sleep(400);
            if (quitting) return;
            ui.Post(_ => OpenSkyforge(), null);
            Watch();
        }) { IsBackground = true }.Start();
    }

    // Quit when Skyforge's window is closed (asking first about unsaved changes)
    void Watch()
    {
        bool seen = false;
        int gone = 0;
        while (!quitting)
        {
            Thread.Sleep(1500);
            if (inBrowser) return;                   // (no Edge: a browser tab we can't watch)
            try { AppWindow.Brand(Application.ExecutablePath); } catch { }      // (its own taskbar button)
            bool showing = AppWindow.Windows(true).Count > 0;      // (a second window keeps it running too)
            if (showing) { seen = true; gone = 0; }
            else if (seen && ++gone >= 2) { ui.Post(_ => Quit(true), null); return; }
        }
    }

    // A question on top of everything (the launcher has no window of its own to show it over)
    DialogResult Ask(string text, MessageBoxButtons buttons, MessageBoxIcon kind)
    {
        var r = DialogResult.Cancel;
        ui.Send(_ =>
        {
            using (var owner = new Form { TopMost = true, ShowInTaskbar = false, FormBorderStyle = FormBorderStyle.None,
                                          StartPosition = FormStartPosition.CenterScreen, Size = new Size(1, 1), Opacity = 0 })
            {
                owner.Show();
                r = MessageBox.Show(owner, text, Common.Name, buttons, kind);
            }
        }, null);
        return r;
    }

    readonly EventWaitHandle showEvent;
    volatile bool inBrowser;

    void Log(string line)
    {
        if (line == null) return;
        lock (logw) { try { logw.WriteLine(line); } catch { } }
    }

    void OpenSkyforge()
    {
        string url = Common.RunningUrl(Launcher.Root);
        if (url == null) { icon.ShowBalloonTip(4000, "Skyforge", "Still starting up, one moment…", ToolTipIcon.Info); return; }
        if (inBrowser) { Common.OpenUrl(url); return; }
        bool ok = false, launched = false;
        try { ok = AppWindow.Show(url, out launched); } catch (Exception e) { Log("Opening Skyforge's window failed: " + e.Message); }
        if (!ok) { InBrowser(url, "It's open in your web browser. Right-click this icon to quit."); return; }
        if (!launched) return;
        // (Edge can take the request and show nothing, without an error: if no Skyforge window has come after a few
        // seconds, the browser instead, and why in the log)
        new Thread(() =>
        {
            var sw = Stopwatch.StartNew();
            while (sw.ElapsedMilliseconds < 12000)
            {
                Thread.Sleep(500);
                try { if (AppWindow.Windows().Count > 0) return; } catch { }
            }
            Log("Edge's app window didn't appear within 12 s (Edge: " + (AppWindow.FindEdge() ?? "not found") +
                (AppWindow.UnderMO2() ? "; started from Mod Organizer 2" : "") + "): opening Skyforge in the web browser.");
            ui.Post(_ => InBrowser(url, "Skyforge's own window didn't open, so it's in your web browser. Right-click this icon to quit."), null);
        }) { IsBackground = true }.Start();
    }

    void InBrowser(string url, string note)
    {
        inBrowser = true;
        Common.OpenUrl(url);
        icon.ShowBalloonTip(6000, "Skyforge", note, ToolTipIcon.Info);
    }

    void ShowLog()
    {
        try { Process.Start(new ProcessStartInfo("notepad.exe", "\"" + logPath + "\"")); } catch { }
    }

    void Quit(bool ask)
    {
        if (quitting) return;
        quitting = true;
        icon.Text = "Skyforge: closing…";
        new Thread(() =>
        {
            bool discard = false;
            if (ask && Common.HasUnsaved(Launcher.Root))
            {
                var r = Ask("Your plugin has unsaved changes. Save them before quitting?", MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question);
                if (r == DialogResult.Yes)
                {
                    string err = Common.SaveMod(Launcher.Root);
                    if (err != null)
                    {
                        Ask("Could not save: " + err + "\n\nSkyforge stays open.", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                        r = DialogResult.Cancel;
                    }
                }
                else if (r == DialogResult.No) discard = true;
                if (r == DialogResult.Cancel)
                {
                    // (carry on: the window back if it was closed, and watched again)
                    ui.Post(_ => { quitting = false; icon.Text = "Skyforge"; OpenSkyforge(); }, null);
                    new Thread(() => { Thread.Sleep(3000); Watch(); }) { IsBackground = true }.Start();
                    return;
                }
            }
            try { AppWindow.Close(); } catch { }
            Common.AskToQuit(Launcher.Root, 8000, discard);
            try { if (!proc.HasExited && !proc.WaitForExit(4000)) proc.Kill(); } catch { }
            ui.Post(_ => ExitThread(), null);
        }) { IsBackground = true }.Start();
    }

    void OnExited()
    {
        // (exit code 0: Skyforge was asked to quit (File › Quit Skyforge in the page, 4 Dec 2026), not a crash: its
        // window closes and the tray icon goes, without "stopped unexpectedly")
        int code = -1;
        try { code = proc.ExitCode; } catch { }
        if (!quitting && code == 0)
        {
            quitting = true;
            try { AppWindow.Close(); } catch { }
        }
        if (!quitting)
        {
            string tail = "";
            try
            {
                lock (logw) { }
                var lines = File.ReadAllLines(logPath, Encoding.UTF8);
                tail = string.Join("\n", lines.Skip(Math.Max(0, lines.Length - 12)));
            }
            catch { }
            var r = MessageBox.Show("Skyforge stopped unexpectedly.\n\n" + tail + "\n\nOpen the full log?",
                                    Common.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (r == DialogResult.Yes) ShowLog();
        }
        ExitThread();
    }

    protected override void ExitThreadCore()
    {
        icon.Visible = false;
        base.ExitThreadCore();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            icon.Dispose();
            try { logw.Dispose(); } catch { }
        }
        base.Dispose(disposing);
    }
}

static class Uninstaller
{
    // Step 1, from the installed program: ask, then hand over to a copy of this program in the
    // temporary folder (a running program can't remove its own file), like standard uninstallers do.
    public static int Run(bool quiet)
    {
        string root = Launcher.Root;
        if (!quiet && MessageBox.Show("Remove Skyforge from this computer?\n\n" +
                "Plugins you made stay in Skyrim's Data folder either way.",
                Common.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
            return 1;
        bool keepData = true;
        if (!quiet && Directory.Exists(Path.Combine(root, "backups")))
            keepData = MessageBox.Show("Keep Skyforge's backups, packed releases and settings?\n\n" +
                "Yes: they stay in " + root + " and are there again if you reinstall.\n" +
                "No: delete them too.", Common.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question,
                MessageBoxDefaultButton.Button1) == DialogResult.Yes;

        Common.SignalLauncherQuit(root, 10000);
        Common.AskToQuit(root, 8000);
        try
        {
            string tmp = Path.Combine(Path.GetTempPath(), "Skyforge uninstall");
            Directory.CreateDirectory(tmp);
            string helper = Path.Combine(tmp, "Skyforge Uninstall.exe");
            File.Copy(Application.ExecutablePath, helper, true);
            string args = "/uninstall-finish \"" + root + "\" " + Process.GetCurrentProcess().Id +
                          (keepData ? " /keepdata" : "") + (quiet ? " /quiet" : "");
            Process.Start(new ProcessStartInfo(helper, args) { UseShellExecute = false, WorkingDirectory = tmp });
            return 0;
        }
        catch
        {
            return Finish(root, keepData, quiet, 0);          // (no temporary folder: do it from here)
        }
    }

    // Step 2, from the temporary copy: once the installed program has closed, remove everything.
    public static int Finish(string root, bool keepData, bool quiet, int waitFor)
    {
        if (waitFor > 0)
            try { Process.GetProcessById(waitFor).WaitForExit(15000); } catch { }
        bool fromCopy = !string.Equals(Path.GetFullPath(Path.GetDirectoryName(Application.ExecutablePath)).TrimEnd('\\'),
                                       Path.GetFullPath(root).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);
        var gone = new[] { "python", "app", "cache", "packages" }.ToList();
        var files = new[] { "skyforge.log", "skyforge.previous.log", "skyforge_running.json", "README.txt",
                            "LICENSE.txt", "LICENSE.cc-by-nc-4.0.txt" }.ToList();
        if (fromCopy) files.Add(Common.ExeName);
        if (!keepData)
        {
            gone.AddRange(new[] { "releases", "backups" });
            files.AddRange(new[] { "skyforge_settings.json", "recovery.json" });
        }
        // (kept with the data: cache's lists of files Skyforge made itself (voices, faces, LOD, imported models, water flow…).
        // Without them a reinstalled Skyforge took its own earlier files for someone else's and wouldn't replace them; a
        // tester, 5 Dec 2026: "…_1.fuz is someone else's")
        var lists = new List<KeyValuePair<string, byte[]>>();
        if (keepData)
            try
            {
                foreach (var f in Directory.GetFiles(Path.Combine(root, "cache"), "*.json"))
                {
                    string n = Path.GetFileName(f).ToLowerInvariant();
                    if (n.EndsWith("-made.json") || n.EndsWith("-owner.json") || n == "voice-game.json" || n == "imported.json"
                        || n == "made-meshes.json")
                        lists.Add(new KeyValuePair<string, byte[]>(n, File.ReadAllBytes(f)));
                }
            }
            catch { }
        // (and the recordings waiting for Save: unsaved work kept in recovery.json points at them)
        string src = Path.Combine(root, "cache", "voice-src"), keptSrc = Path.Combine(root, "voice-src-kept");
        bool srcKept = false;
        if (keepData)
            try { if (Directory.Exists(src)) { Directory.Move(src, keptSrc); srcKept = true; } } catch { }
        Common.CloseAgentLinks(root);       // (Claude Code's links hold the Python folder: it was left behind)
        foreach (var d in gone)
            try { Common.DeleteTree(Path.Combine(root, d)); } catch { }
        if (srcKept)
            try { Directory.CreateDirectory(Path.Combine(root, "cache")); Directory.Move(keptSrc, src); } catch { }
        if (lists.Count > 0)
            try
            {
                Directory.CreateDirectory(Path.Combine(root, "cache"));
                foreach (var kv in lists) File.WriteAllBytes(Path.Combine(root, "cache", kv.Key), kv.Value);
            }
            catch { }
        foreach (var f in files)
            try { File.Delete(Path.Combine(root, f)); } catch { }
        foreach (var lnk in new[] { Common.StartMenuLink(), Common.DesktopLink() })
        {
            try
            {
                // only our own shortcut (pointing into this folder)
                if (File.Exists(lnk) && Common.ShortcutTarget(lnk).StartsWith(root, StringComparison.OrdinalIgnoreCase))
                    File.Delete(lnk);
            }
            catch { }
        }
        try { Registry.CurrentUser.DeleteSubKeyTree(Common.UninstallKey, false); } catch { }

        // the folder itself, when nothing is left in it (kept backups stay, and so does the folder)
        try { if (!Directory.EnumerateFileSystemEntries(root).Any()) Directory.Delete(root); } catch { }
        if (!quiet)
            MessageBox.Show("Skyforge has been removed." + (keepData ? "\nYour backups and releases are still in " + root + "." : ""),
                            Common.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
        return 0;
    }
}
