// The Skyforge's own window: Microsoft Edge (part of Windows 10 and 11) in "app mode", which
// has no tabs or address bar and a taskbar button of its own. It opens with your normal Edge
// profile on purpose: a separate Edge settings folder gets signed in to your Windows Microsoft
// account by Edge itself (and starts syncing), which Skyforge must never cause.
// The window is found by its title (an app window's title is just the page's: "Skyforge"), and only that window is ever closed, never Edge itself.
// Without Edge, Skyforge opens in your default web browser instead.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32;

static class AppWindow
{
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);

    const string Title = "Skyforge";

    public static string FindEdge()
    {
        foreach (var hive in new[] { Registry.CurrentUser, Registry.LocalMachine })
        {
            try
            {
                using (var k = hive.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"))
                {
                    var p = k == null ? null : k.GetValue(null) as string;
                    if (!string.IsNullOrEmpty(p) && File.Exists(p)) return p;
                }
            }
            catch { }
        }
        foreach (var pf in new[] { Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                                   Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles) })
        {
            string p = Path.Combine(pf, "Microsoft", "Edge", "Application", "msedge.exe");
            if (File.Exists(p)) return p;
        }
        return null;
    }

    // Edge windows showing Skyforge (normal Edge windows are titled "... - Microsoft Edge"; Skyforge's own
    // "Skyforge" or "<mod> · Skyforge"). A second
    // window opened from Skyforge (web/twowin.js) is titled "Skyforge: <place>": counted
    // only with seconds, so showing Skyforge fronts the main window and quitting closes them all.
    public static List<IntPtr> Windows(bool seconds = false)
    {
        var edge = new HashSet<uint>();
        try { foreach (var p in Process.GetProcessesByName("msedge")) edge.Add((uint)p.Id); } catch { }
        var found = new List<IntPtr>();
        if (edge.Count == 0) return found;
        EnumWindows((h, l) =>
        {
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            if (edge.Contains(pid) && IsWindowVisible(h))
            {
                var sb = new StringBuilder(256);
                GetWindowText(h, sb, sb.Capacity);
                string t = sb.ToString();
                // (the main window is titled "<mod> · Skyforge", with a * while anything is unsaved)
                if (t == Title || t.EndsWith(" \u00b7 " + Title) || (seconds && t.StartsWith(Title + ": "))) found.Add(h);
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int ht, uint flags);

    // Show Skyforge: bring its window to the front, or open it. False when Edge isn't there
    // (the caller then uses the default browser). launched: true when a new window was asked of Edge
    // (the caller checks it really came: Edge can fail without a word, e.g. under Mod Organizer 2's hooks).
    public static bool Show(string url, out bool launched)
    {
        launched = false;
        foreach (var h in Windows())
        {
            if (IsIconic(h)) ShowWindow(h, 9);              // (restore if minimised)
            OnScreen(h);
            SetForegroundWindow(h);
            return true;
        }
        string edge = FindEdge();
        if (edge == null) return false;
        Process.Start(new ProcessStartInfo(edge, "--app=\"" + url + "?launcher=1\" --window-size=1440,900") { UseShellExecute = false });
        launched = true;
        return true;
    }

    // (a window left where no screen is any more, e.g. on a monitor since unplugged, comes back onto the main one:
    // otherwise "Open Skyforge" seems to do nothing)
    static void OnScreen(IntPtr h)
    {
        RECT r;
        if (!GetWindowRect(h, out r)) return;
        var screen = System.Windows.Forms.SystemInformation.VirtualScreen;
        int w = r.Right - r.Left, ht = r.Bottom - r.Top;
        bool seen = r.Right > screen.Left + 80 && r.Left < screen.Right - 80 && r.Top >= screen.Top - 20 && r.Top < screen.Bottom - 60;
        if (seen) return;
        var work = System.Windows.Forms.Screen.PrimaryScreen.WorkingArea;
        SetWindowPos(h, IntPtr.Zero, work.Left + 40, work.Top + 40, Math.Min(w, work.Width - 80), Math.Min(ht, work.Height - 80),
                     0x0004 | 0x0010);              // (SWP_NOZORDER | SWP_NOACTIVATE)
    }

    // Started from Mod Organizer 2 (its file hooks, usvfs, are in this process): only noted in the log when the window
    // fails to come (a tester, 30 Nov 2026: "Open Skyforge does nothing"; the owner's MO2 opens it fine)
    public static bool UnderMO2()
    {
        try
        {
            foreach (ProcessModule m in Process.GetCurrentProcess().Modules)
                if (m.ModuleName.IndexOf("usvfs", StringComparison.OrdinalIgnoreCase) >= 0) return true;
        }
        catch { }
        return false;
    }

    // Skyforge's windows get its own taskbar button (Common.BrandWindow), each once
    static readonly HashSet<IntPtr> branded = new HashSet<IntPtr>();
    public static void Brand(string exe)
    {
        foreach (var h in Windows(true))
            if (!branded.Contains(h) && Common.BrandWindow(h, exe)) branded.Add(h);
    }

    // Close Skyforge's window (quitting from the tray, or updating), the way its ✕ does.
    public static void Close()
    {
        foreach (var h in Windows(true)) PostMessage(h, 0x0112, (IntPtr)0xF060, IntPtr.Zero);   // WM_SYSCOMMAND, SC_CLOSE
    }
}
