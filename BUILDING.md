# Building the installer

`Skyforge <version> Setup.exe` and the portable zip are built on Windows from the files in this repository. Nothing
is downloaded during the build.

## You need

- Windows 10 or 11, 64-bit, with Microsoft Edge (part of Windows: it draws the icon from `app/web/mark.svg`).
- **Python 3.13, 64-bit**, from [python.org](https://www.python.org/downloads/) (the test builds used 3.13.5). The
  build copies this Python into the installer, so people who install Skyforge don't need Python. Skyforge uses the
  standard library only: no packages to install.
- The C# compiler of the .NET Framework 4.8, which is part of Windows:
  `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Nothing to install.

## Build

From the folder this file is in:

```
py -3 packaging\build.py
```

It takes a minute and makes `packaging\out\Skyforge <version> Setup.exe` and `packaging\out\Skyforge <version>
portable.zip`, the version taken from `app/version.py`. Along the way it:

1. Draws the icon from `app/web/mark.svg` at 16 to 256 pixels.
2. Copies `app/`, and assembles a private Python: Python's own files and standard library (without tests, IDLE and
   tkinter) and the DLLs its modules need (found by reading the programs' import tables). A `._pth` file makes it
   ignore any other Python on the computer.
3. Checks that this Python imports every Skyforge module with nothing else on the path.
4. Compiles `Skyforge.exe` (packaging/launcher.cs, appwindow.cs, common.cs): it starts Skyforge with no console,
   opens it in its own window (Edge's app mode, else the default browser), keeps an icon by the clock, asks about
   unsaved changes when you quit, and uninstalls.
5. Packs everything into the installer (packaging/setup.cs: per user, no administrator rights, listed in Installed
   apps) and into the portable zip.

To unpack the installer's files without installing, from PowerShell: `& ".\Skyforge <version> Setup.exe" /extract <folder>`.
