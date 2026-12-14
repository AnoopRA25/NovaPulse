NOVAPULSE ULTIMATE   /   Windows 10 and 11, x64

Extract ALL files to a writable folder. Keep the DLLs and runtime together.
If upgrading, close V5 and optionally run Import-V5.cmd BEFORE creating a
library. Paste the path of your own extracted V5 folder containing games.json.
The import copies existing games and logs. Old sessions cannot regain FPS.

Open NovaPulse.exe. The desktop shell requires .NET Framework 4.7.2 or
later and Microsoft Edge WebView2 Runtime. This is an unsigned build.
If the desktop shell fails, Start.cmd opens browser mode. Keep its console
open. No Python installation is needed. Run one instance at a time.

Double-click the notification area icon to restore the minimized window.
Right-click it to toggle the mini monitor, add/remove a desktop shortcut
or opt into launch at sign-in. The mini monitor is an always-on-top window
for windowed or borderless games. It can be hidden by exclusive fullscreen.
Remove shortcuts before moving the folder. The app stores its data locally.

RECORD A GAME
1. Start your game and reach gameplay. Open Gaming Center.
2. Add a title or find Steam games. Click + Art to choose a local image.
3. Select the game title AND its running process for best results. Refresh
   processes if needed. Auto selects the first eligible foreground process
   and swap chain producing 12 frames. It can select the wrong program.
4. Start recording and return to your game. Check the process name and PID.
   Stop and restart if the game switches renderer or the wrong PID is shown.
5. Stop & save. Expand Peak RAM in the report to see the largest working sets.
   Keep the folder writable. Recent sessions lists the last 50 recordings.
   Save CSV exports samples. Session summaries and covers remain in this folder.

PresentMon 2.6.1 is included. No external CSV or overlay hook is needed.
Windows trace permissions, game restrictions or incompatible rendering can
prevent capture. Check Performance Log Users permissions with your system
administrator. No automatic elevation or permission changes are made.
A dash means insufficient data. Live FPS uses up to 120 recent present
intervals. Averages use all recorded intervals. 1% and 0.1% lows use the
mean of the slowest frame times, inverted, after 100 and 1000 frames.
Frames over 50 ms are flagged, including loads and menus. Presented FPS
can differ from displayed FPS. GPU load is the busiest engine across the
system. The recording profile sets the sampling interval. Preferences
offers Windows power plans reported by your PC. Changes require confirmation
and persist. Desktop pause freezes the dashboard, not the recorder.

THERMALS AND INSIGHTS
Run a compatible LibreHardwareMonitor WMI provider for optional temperatures,
fan RPM and power. A system NVIDIA utility can supply GPU temperature.
Hardware support varies. The dashboard and Nova insights show local threshold
reminders, not automatic throttling control or battery charging limits.
Battery health is calculated from firmware data. One estimate is saved on
days when the app runs and both capacities are available. Task Manager+
shows working sets and CPU share. Close window asks a visible program to
close after confirmation. It does not force-terminate processes.

STORAGE AND APPLICATIONS
Storage scans standard profile folders and local Temp. Cleanup shows up to
100 old temporary files. Reveal in Explorer to review before recycling.
Cancel permanent deletion prompts. Apps lists desktop uninstall entries.
Windows Settings handles startup apps and uninstall operations.

COMPONENTS
Embedded Python 3.13.12, psutil 7.2.2, Microsoft WebView2 SDK 1.0.2903.40
and Intel PresentMon 2.6.1. Licenses are included here and under runtime.
Desktop source is NovaPulse.cs. Python and UI source are included.
