// Skyforge Setup.exe: installs Skyforge for the current Windows user (no administrator rights needed).
// The files travel inside this program as payload.zip. Installing again over an existing copy updates it and
// keeps its backups, releases and settings. (After Morrowind Workshop's setup, packaging/setup.cs there.)
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

static class SetupMain
{
    [STAThread]
    static int Main(string[] args)
    {
        Common.EnableLongPaths();
        // "/extract <folder>": just unpack the files there (a portable copy: no shortcuts, not listed in Windows)
        if (args.Length >= 2 && args[0].Equals("/extract", StringComparison.OrdinalIgnoreCase))
        {
            try { SetupForm.Extract(Path.GetFullPath(args[1]), null); return 0; }
            catch (Exception ex) { Console.Error.WriteLine(ex.Message); return 1; }
        }
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new SetupForm());
        return 0;
    }
}

class SetupForm : Form
{
    // (Skyforge's Frost theme: web/theme.js)
    static readonly Color Bg = Color.FromArgb(12, 17, 22), Panel2 = Color.FromArgb(24, 33, 42),
        Gold = Color.FromArgb(201, 165, 96), Text1 = Color.FromArgb(221, 230, 238), Muted = Color.FromArgb(133, 151, 166),
        Line = Color.FromArgb(51, 66, 78);

    readonly TextBox folder = new TextBox();
    readonly CheckBox desktop = new CheckBox(), startNow = new CheckBox();
    readonly Button install = new Button(), cancel = new Button(), browse = new Button();
    readonly ProgressBar bar = new ProgressBar();
    readonly Label status = new Label(), title = new Label(), intro = new Label();
    readonly Panel options = new Panel(), progress = new Panel(), done = new Panel();
    readonly string existing;
    bool finished;

    public SetupForm()
    {
        Text = Common.Name + " " + BuildInfo.Version + " setup";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.Font;
        Font = new Font("Segoe UI", 9.5f);
        ClientSize = new Size(560, 470);
        BackColor = Bg;
        ForeColor = Text1;

        existing = InstalledFolder();
        title.Text = existing != null ? "Update Skyforge" : "Install Skyforge";
        title.Font = new Font("Georgia", 17f, FontStyle.Bold);
        title.ForeColor = Gold;
        title.SetBounds(24, 18, 512, 36);
        intro.Text = existing != null
            ? "Skyforge is already installed. This puts version " + BuildInfo.Version + " in its place. Your backups, releases and settings are kept."
            : "An editor for Skyrim Special Edition that works the way the Creation Kit does: build places, people, " +
              "items, quests and dialogue in a 3D view, and try them in the game right away.";
        intro.ForeColor = Text1;
        intro.SetBounds(26, 58, 508, 46);
        // what you need, said before anything is installed
        var needs = new Label
        {
            Text = "What you need\n" +
                   "•  Windows 10 or 11 (64-bit)\n" +
                   "•  Skyrim Special Edition or Anniversary Edition (for example from Steam)\n" +
                   "•  For compiling scripts only: the Creation Kit (free, from Steam)\n\n" +
                   "Everything else comes with Skyforge: no Python or other downloads, no administrator rights. " +
                   "Your game's own files are never changed.",
            ForeColor = Muted
        };
        needs.SetBounds(26, 108, 508, 124);
        Controls.AddRange(new Control[] { title, intro, needs });

        foreach (var p in new[] { options, progress, done })
        {
            p.SetBounds(0, 244, 560, 160);
            Controls.Add(p);
        }

        // ---- options
        var lf = Lbl("Install to", 26, 4);
        folder.SetBounds(26, 26, 420, 26);
        folder.Text = existing ?? Common.DefaultFolder();
        Style(folder);
        browse.Text = "Browse…";
        browse.SetBounds(454, 25, 80, 28);
        Style(browse);
        browse.Click += (s, e) => Pick(folder);
        desktop.Text = "Put a shortcut on the desktop";
        desktop.Checked = existing == null || File.Exists(Common.DesktopLink());
        desktop.SetBounds(26, 66, 500, 24);
        var note = Lbl("Not inside Skyrim's own folder: Skyforge keeps its backups next to itself.", 26, 98);
        note.ForeColor = Muted;
        options.Controls.AddRange(new Control[] { lf, folder, browse, desktop, note });

        // ---- progress
        status.SetBounds(26, 30, 508, 44);
        bar.SetBounds(26, 80, 508, 22);
        progress.Controls.AddRange(new Control[] { status, bar });
        progress.Visible = false;

        // ---- done
        var dl = Lbl("", 26, 20);
        dl.Name = "doneText";
        dl.SetBounds(26, 4, 508, 96);
        startNow.Text = "Start Skyforge now";
        startNow.Checked = true;
        startNow.SetBounds(26, 108, 500, 24);
        done.Controls.AddRange(new Control[] { dl, startNow });
        done.Visible = false;

        install.Text = existing != null ? "Update" : "Install";
        install.SetBounds(350, 420, 92, 32);
        Style(install);
        install.BackColor = Color.FromArgb(70, 58, 34);
        install.Click += (s, e) => { if (finished) Finish(); else Start(); };
        cancel.Text = "Cancel";
        cancel.SetBounds(450, 420, 86, 32);
        Style(cancel);
        cancel.Click += (s, e) => Close();
        Controls.AddRange(new Control[] { install, cancel });
        AcceptButton = install;
    }

    Label Lbl(string text, int x, int y)
    {
        var l = new Label { Text = text, AutoSize = true };
        l.Location = new Point(x, y);
        return l;
    }

    void Style(Control c)
    {
        c.BackColor = Panel2;
        c.ForeColor = Text1;
        var b = c as Button;
        if (b != null) { b.FlatStyle = FlatStyle.Flat; b.FlatAppearance.BorderColor = Line; }
        var t = c as TextBox;
        if (t != null) t.BorderStyle = BorderStyle.FixedSingle;
    }

    void Pick(TextBox box)
    {
        using (var d = new FolderBrowserDialog())
        {
            if (Directory.Exists(box.Text)) d.SelectedPath = box.Text;
            if (d.ShowDialog(this) == DialogResult.OK) box.Text = d.SelectedPath;
        }
    }

    static string InstalledFolder()
    {
        try
        {
            using (var k = Registry.CurrentUser.OpenSubKey(Common.UninstallKey))
            {
                var loc = k == null ? null : k.GetValue("InstallLocation") as string;
                return loc != null && File.Exists(Path.Combine(loc, Common.ExeName)) ? loc : null;
            }
        }
        catch { return null; }
    }

    static bool LongPathsOn()
    {
        try
        {
            using (var k = Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\FileSystem"))
                return k != null && Convert.ToInt32(k.GetValue("LongPathsEnabled", 0)) == 1;
        }
        catch { return false; }
    }

    // Skyrim's own folder (or its Data): Skyforge must not be installed there
    static bool IsGameFolder(string d)
    {
        try
        {
            return File.Exists(Path.Combine(d, "SkyrimSE.exe")) || File.Exists(Path.Combine(d, "Skyrim.esm")) ||
                   File.Exists(Path.Combine(d, "Data", "Skyrim.esm"));
        }
        catch { return false; }
    }

    void Start()
    {
        string target = folder.Text.Trim();
        if (target.Length < 4 || !Path.IsPathRooted(target))
        {
            MessageBox.Show(this, "Choose a full folder path to install to.", Text);
            return;
        }
        if (Path.GetFullPath(target).Length + 1 + BuildInfo.LongestPath > 259 && !LongPathsOn())
        {
            MessageBox.Show(this, "That folder's path is too long for some of Skyforge's files on this computer " +
                "(Windows limits paths to 260 characters). Choose a shorter folder, like the suggested one.", Text);
            return;
        }
        if (IsGameFolder(target))
        {
            MessageBox.Show(this, "That is Skyrim's own folder:\n" + target + "\n\nSkyforge finds the game by itself. " +
                "Install it somewhere of its own, like the suggested folder.", Text);
            return;
        }
        if (Directory.Exists(target) && Directory.EnumerateFileSystemEntries(target).Any() &&
            !File.Exists(Path.Combine(target, Common.ExeName)) && existing == null &&
            MessageBox.Show(this, target + " already has other files in it. Install there anyway?", Text,
                            MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
            return;
        options.Visible = false;
        progress.Visible = true;
        install.Enabled = cancel.Enabled = false;
        bool wantDesktop = desktop.Checked;
        var t = new Thread(() =>
        {
            string err = null;
            try { Work(target, wantDesktop); }
            catch (Exception ex) { err = ex.Message; }
            BeginInvoke((Action)(() => Done(target, err)));
        });
        t.IsBackground = true;
        t.Start();
    }

    void Say(string text, int pct)
    {
        BeginInvoke((Action)(() => { status.Text = text; if (pct >= 0) bar.Value = Math.Min(100, pct); }));
    }

    void Work(string target, bool wantDesktop)
    {
        Say("Closing Skyforge if it is running…", 2);
        Common.SignalLauncherQuit(target, 12000);
        if (!Common.AskToQuit(target, 10000))
            throw new Exception("Skyforge is still running and could not be closed. Quit it (right-click its icon by the clock) and try again.");

        Extract(target, Say);

        Say("Making shortcuts…", 95);
        string exe = Path.Combine(target, Common.ExeName);
        Common.Shortcut(Common.StartMenuLink(), exe, target, "Make Skyrim Special Edition mods");
        Common.ShortcutAppId(Common.StartMenuLink());
        if (wantDesktop) { Common.Shortcut(Common.DesktopLink(), exe, target, "Make Skyrim Special Edition mods"); Common.ShortcutAppId(Common.DesktopLink()); }
        else if (File.Exists(Common.DesktopLink()) && Common.ShortcutTarget(Common.DesktopLink()).StartsWith(target, StringComparison.OrdinalIgnoreCase))
            File.Delete(Common.DesktopLink());

        // listed in Windows' "Installed apps", which removes it with the launcher's /uninstall
        using (var k = Registry.CurrentUser.CreateSubKey(Common.UninstallKey))
        {
            k.SetValue("DisplayName", Common.Name);
            k.SetValue("DisplayVersion", BuildInfo.Version);
            k.SetValue("Publisher", "Nemo");
            k.SetValue("DisplayIcon", exe + ",0");
            k.SetValue("InstallLocation", target);
            k.SetValue("UninstallString", "\"" + exe + "\" /uninstall");
            k.SetValue("QuietUninstallString", "\"" + exe + "\" /uninstall /quiet");
            k.SetValue("NoModify", 1, RegistryValueKind.DWord);
            k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            k.SetValue("EstimatedSize", (int)BuildInfo.SizeKB, RegistryValueKind.DWord);
        }
        // (Windows keeps the icons of a program it has seen before; told they changed, it reads them again)
        try { SHChangeNotify(0x08000000, 0x0000, IntPtr.Zero, IntPtr.Zero); } catch { }
        Say("Done.", 100);
    }

    [System.Runtime.InteropServices.DllImport("shell32.dll")]
    static extern void SHChangeNotify(int eventId, int flags, IntPtr item1, IntPtr item2);

    // Which running programs live in the install folder: named in the error
    static string Holding(string target)
    {
        var names = new System.Collections.Generic.List<string>();
        try
        {
            foreach (var pr in Process.GetProcesses())
            {
                string path = null;
                try { path = pr.MainModule.FileName; } catch { continue; }
                if (path != null && path.StartsWith(target, StringComparison.OrdinalIgnoreCase))
                {
                    string cmd = pr.ProcessName + " (pid " + pr.Id + ")";
                    try { if (!string.IsNullOrEmpty(pr.MainWindowTitle)) cmd += " \"" + pr.MainWindowTitle + "\""; } catch { }
                    names.Add(cmd);
                }
            }
        }
        catch { }
        if (names.Count == 0) return "Is Skyforge still open? Close it and try again.";
        return "Still running from that folder: " + string.Join(", ", names) + ". Close it and try again.";
    }

    public static int Links;            // (coding agent links closed by the last Extract: said when it's done)

    // Replace the program files in target with the ones in this setup (backups etc. are left alone).
    public static void Extract(string target, Action<string, int> say)
    {
        if (say == null) say = (t, p) => { };
        Directory.CreateDirectory(Common.Long(target));
        say("Removing the old program files…", 5);
        int links = Common.CloseAgentLinks(target);
        if (links > 0)
            say("Closed " + links + " coding agent link" + (links == 1 ? "" : "s") + " to Skyforge (Claude Code: type /mcp to reconnect)…", 6);
        Links = links;
        foreach (var d in new[] { "python", "app" })
        {
            string p = Path.Combine(target, d);
            for (int i = 0; i < 10 && Directory.Exists(Common.Long(p)); i++)
            {
                try { Common.DeleteTree(p); }
                catch (IOException) { Thread.Sleep(500); }
                catch (UnauthorizedAccessException) { Thread.Sleep(500); }
            }
            if (Directory.Exists(Common.Long(p))) throw new Exception("Could not replace " + p + ". " + Holding(target));
        }

        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip"))
        using (var zip = new ZipArchive(s, ZipArchiveMode.Read))
        {
            int n = 0, total = zip.Entries.Count;
            string full = Path.GetFullPath(target).TrimEnd('\\') + "\\";
            foreach (var e in zip.Entries)
            {
                string dest = Path.GetFullPath(Path.Combine(target, e.FullName.Replace('/', '\\')));
                if (!dest.StartsWith(full, StringComparison.OrdinalIgnoreCase)) continue;
                if (e.FullName.EndsWith("/")) { Directory.CreateDirectory(Common.Long(dest)); continue; }
                Directory.CreateDirectory(Common.Long(Path.GetDirectoryName(dest)));
                for (int attempt = 0; ; attempt++)
                {
                    try { e.ExtractToFile(Common.Long(dest), true); break; }
                    catch (IOException) { if (attempt > 8) throw; Thread.Sleep(500); }
                }
                if (++n % 50 == 0) say("Copying files… " + n + " of " + total, 8 + n * 80 / total);
            }
        }
    }

    void Done(string target, string err)
    {
        progress.Visible = false;
        cancel.Enabled = true;
        if (err != null)
        {
            options.Visible = true;
            install.Enabled = true;
            MessageBox.Show(this, "Setup could not finish:\n\n" + err, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        finished = true;
        done.Visible = true;
        done.Controls["doneText"].Text = "Skyforge " + BuildInfo.Version + " is installed in\n" + target +
            "\n\nStart it from the Start menu" + (desktop.Checked ? " or the desktop" : "") +
            ". It opens in a window of its own; its icon by the clock lets you reopen or quit it." +
            (Links > 0 ? "\n\nClaude Code (or another coding agent) was linked to Skyforge: type /mcp there to reconnect." : "");
        install.Text = "Finish";
        install.Enabled = true;
        cancel.Visible = false;
        Tag = target;
    }

    void Finish()
    {
        if (startNow.Checked)
        {
            try
            {
                string target = (string)Tag;
                Process.Start(new ProcessStartInfo(Path.Combine(target, Common.ExeName)) { WorkingDirectory = target, UseShellExecute = true });
            }
            catch (Exception ex) { MessageBox.Show(this, ex.Message, Text); }
        }
        Close();
    }
}
