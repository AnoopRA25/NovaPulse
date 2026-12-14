using System;
using System.IO;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;

class NovaPulse:Form {
    WebView2 browser=new WebView2();
    NotifyIcon tray=new NotifyIcon();
    Form overlay=new Form();
    Label numbers=new Label();
    Process server;
    string url;
    void RestoreApp(){Show();WindowState=FormWindowState.Normal;Activate();}
    void Shortcut(Environment.SpecialFolder location){
        string path=Path.Combine(Environment.GetFolderPath(location),"NovaPulse Ultimate.lnk");
        try{
            if(File.Exists(path)){
                if(MessageBox.Show("Remove this shortcut?\n"+path,"NovaPulse",MessageBoxButtons.YesNo)==DialogResult.Yes)File.Delete(path);
                return;
            }
            if(MessageBox.Show("Create this shortcut?\n"+path,"NovaPulse",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
            dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            dynamic link=shell.CreateShortcut(path);
            link.TargetPath=Application.ExecutablePath;
            link.WorkingDirectory=AppDomain.CurrentDomain.BaseDirectory;
            link.IconLocation=Application.ExecutablePath+",0";
            link.Save();
        }catch(Exception ex){MessageBox.Show(ex.Message);}
    }
    [STAThread] static void Main(){
        Directory.SetCurrentDirectory(AppDomain.CurrentDomain.BaseDirectory);
        bool first;
        using(var instance=new System.Threading.Mutex(true,"Local\\NovaPulseUltimate",out first)){
        if(!first){MessageBox.Show("NovaPulse is already running. Double-click its notification area icon.");return;}
        Application.EnableVisualStyles();
        Application.Run(new NovaPulse());}
    }
    NovaPulse(){
        Text="NovaPulse  •  Ultimate";Icon=new Icon("NovaPulse.ico");
        Width=1340;Height=880;MinimumSize=new Size(760,550);
        StartPosition=FormStartPosition.CenterScreen;
        BackColor=Color.FromArgb(10,13,28);
        browser.DefaultBackgroundColor=BackColor;browser.Dock=DockStyle.Fill;Controls.Add(browser);
        overlay.Text="NovaPulse • Live";overlay.Icon=Icon;overlay.TopMost=true;
        overlay.StartPosition=FormStartPosition.Manual;overlay.Location=new Point(30,30);
        overlay.ClientSize=new Size(365,48);overlay.FormBorderStyle=FormBorderStyle.FixedToolWindow;
        overlay.BackColor=BackColor;overlay.Opacity=.93;
        numbers.Dock=DockStyle.Fill;numbers.ForeColor=Color.Aquamarine;
        numbers.Font=new Font("Segoe UI",11,FontStyle.Bold);numbers.TextAlign=ContentAlignment.MiddleCenter;
        overlay.Controls.Add(numbers);overlay.FormClosing+=(o,e)=>{if(e.CloseReason==CloseReason.UserClosing){e.Cancel=true;overlay.Hide();}};
        tray.Icon=Icon;tray.Text=Text;tray.Visible=true;tray.DoubleClick+=(o,e)=>RestoreApp();
        var menu=new ContextMenuStrip();
        menu.Items.Add("Open NovaPulse",null,(o,e)=>RestoreApp());
        menu.Items.Add("Toggle mini monitor",null,(o,e)=>overlay.Visible=!overlay.Visible);
        menu.Items.Add("Desktop shortcut...",null,(o,e)=>Shortcut(Environment.SpecialFolder.DesktopDirectory));
        menu.Items.Add("Start at sign-in...",null,(o,e)=>Shortcut(Environment.SpecialFolder.Startup));
        menu.Items.Add("Exit",null,(o,e)=>Close());tray.ContextMenuStrip=menu;
        Resize+=(o,e)=>{if(WindowState==FormWindowState.Minimized)Hide();};
        Shown+=async delegate{
            try{
                var info=new ProcessStartInfo(Path.GetFullPath(@"runtime\python.exe"),"-u dashboard.py --desktop");
                info.UseShellExecute=false;info.CreateNoWindow=true;info.RedirectStandardInput=true;info.RedirectStandardOutput=true;
                server=Process.Start(info);
                string line;
                while((line=await server.StandardOutput.ReadLineAsync())!=null)
                    if(line.StartsWith("READY http://127.0.0.1:")){url=line.Substring(6);break;}
                if(url==null)throw new Exception("The local monitor failed to start.");
                var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"NovaPulse","WebView"));
                await browser.EnsureCoreWebView2Async(env);
                var core=browser.CoreWebView2;
                core.Settings.IsStatusBarEnabled=false;
                core.Settings.IsGeneralAutofillEnabled=false;
                core.Settings.IsPasswordAutosaveEnabled=false;
                core.NavigationStarting+=(o,e)=>{if(!e.Uri.StartsWith(url))e.Cancel=true;};
                core.NewWindowRequested+=(o,e)=>e.Handled=true;
                core.WebMessageReceived+=(o,e)=>{
                    if(e.Source!=url)return;
                    var msg=e.TryGetWebMessageAsString();
                    if(msg=="toggle")overlay.Visible=!overlay.Visible;
                    if(msg=="break")tray.ShowBalloonTip(5000,"NovaPulse","Time for a screen break. Look away and stretch.",ToolTipIcon.Info);
                    if(msg.StartsWith("note "))tray.ShowBalloonTip(5000,"NovaPulse",msg.Substring(5),ToolTipIcon.Info);
                    if(msg.StartsWith("live "))numbers.Text=msg.Substring(5);
                };
                core.Navigate(url);
            }catch(Exception e){MessageBox.Show(e.Message+"\nTry Start.cmd for browser mode. Check Microsoft Edge WebView2 Runtime.","NovaPulse");Close();}
        };
        FormClosed+=(o,e)=>{
            tray.Dispose();overlay.Dispose();
            if(server!=null&&!server.HasExited){server.StandardInput.Close();server.WaitForExit(5000);}
        };
    }
}
