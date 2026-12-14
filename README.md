# NovaPulse Ultimate

A portable Windows 10 and 11 x64 dashboard for system performance, gaming sessions and opt-in activity tracking. Data stays on the computer. No cloud account is required.

<p align="center">
  <img src="Assets/NovaPulse.jpg" alt="NovaPulse Ultimate Dashboard" width="850">
</p>

## Run the app

If a release is available, download **NovaPulse-Ultimate.zip** from Releases, extract the entire folder and open **NovaPulse.exe**. The desktop app uses .NET Framework 4.7.2 or later and the Microsoft Edge WebView2 Runtime. The build is unsigned. For browser mode, run **Start.cmd** from the extracted release. See [the setup guide](START%20HERE.txt).

## Features

- Follow CPU, RAM, storage, network and battery readings. Some sensors require LibreHardwareMonitor.
- Record gaming sessions with Intel PresentMon and export CSV logs. FPS availability depends on Windows permissions and game support.
- Review active time by application, supported media playback, and network adapter totals.
- Explore a 3D laptop view, task manager, storage tools, local backup and automation rules.

## Develop from source

Use 64-bit Python 3.13 on Windows. In a terminal opened in the repository root, run the following commands.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe dashboard.py
```

This opens the local browser interface. The source checkout omits the bundled runtime, WebView2 binaries and PresentMon. Use the portable build to test desktop mode and FPS capture.

## Build the portable ZIP

Run `py -3.13 build.py` on Windows x64 with the .NET Framework C# compiler installed. The script downloads pinned dependencies, checks SHA-256 digests and packages a clean file list into `dist/NovaPulse-Ultimate.zip`. First build requires internet access.

## Architecture

| Component | Implementation |
| --- | --- |
| Desktop window, tray and mini monitor | C# WinForms, .NET Framework, Microsoft WebView2 |
| UI | HTML, CSS, vanilla JavaScript, Canvas, SVG and CSS 3D transforms |
| Local service | Python 3.13, standard library HTTP server on loopback, JSON requests |
| System monitoring | psutil, PowerShell, Windows CIM/WMI and Win32 APIs |
| Activity and settings | SQLite and local JSON files |
| Games | PresentMon, Steam manifests and optional F1 24 UDP telemetry |
| Utilities | fflate and qrcode-generator |

## Privacy and contributions

Activity recording is off by default. Media titles require separate opt-in and can include sensitive playback. Local data and backup ZIPs are unencrypted. Keep logs, settings, activity databases, screenshots and backups out of version control. Review files before publishing, especially when using GitHub's web uploader.

## Third-party notices

The source includes notices for WebView2, PresentMon, fflate and qrcode-generator. The portable package also contains Python and psutil licenses. No license has been selected for the original application code.

## Liquid metal dashboard

The overview uses a small React 19 component in `metal.jsx` with metal-fx 2.0.11.
Gaming Center opens the recorder. The circular star opens Nova insights.
WebGL2 animates the rings, text and badge. The plain controls remain available
when WebGL2 is unsupported, reduced motion is requested, or Animate galaxy is
off in Preferences. The rest of the dashboard uses vanilla JavaScript.

The compiled bundle is included for offline use. To edit the React component,
install Node.js with npm, run `npm ci`, then `npm run build` before building
the Windows package. See METAL-NOTICES.txt and metal.bundle.js.LEGAL.txt.

## Liquid metal navigation

All 20 navigation buttons have metallic borders, with one shared live chromatic
MetalFx surface for hover, keyboard focus and the selected page. Each feature
has a distinct icon gesture. Reducing system motion or disabling Animate galaxy
turns off these animations. Plain buttons remain available without WebGL2.

## Feature animations

The motion update adds a live overview to each feature page, with SVG illustrations,
meter transitions, and animations specific to the selected view. The dashboard graph
shows readings under the pointer. Select a library card to change the recording
target title, and drag the 3D laptop to rotate it. Reduced motion and the
Animate galaxy preference disable the decorative motion.

## License

MIT License. See [LICENSE](LICENSE) for details.