using System;
using System.IO;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;
[assembly: AssemblyTitle("Codex 项目管理器安装程序")]
[assembly: AssemblyDescription("Codex 项目与对话项目管理器 · 当前账户安装")]
[assembly: AssemblyProduct("Codex 项目管理器")]
[assembly: AssemblyVersion("2.3.0.0")]
[assembly: AssemblyFileVersion("2.3.0.0")]

public sealed class SetupWindow : Form
{
    const string AppName="Codex 项目管理器";
    const string Product="{743839CC-EDB8-4620-95F0-61B3817A8B8F}";
    readonly string dir,desk,menu;
    readonly float scale;
    readonly Icon brand;
    readonly Label title, note, status, pathLabel;
    readonly Button main, cancel;
    readonly CheckBox shortcut;
    readonly ProgressBar progress;
    readonly Color accent=Color.FromArgb(205,173,255);
    readonly Color soft=Color.FromArgb(195,188,213);
    readonly Color bg=Color.FromArgb(23,21,33);
    bool busy, installed;
    [DllImport("msi.dll",CharSet=CharSet.Unicode)]
    static extern int MsiQueryProductState(string code);
    [DllImport("dwmapi.dll")]
    static extern int DwmSetWindowAttribute(IntPtr hwnd,int key,ref int value,int size);
    int Px(int val) {return (int)Math.Round(val*scale);}
    Rectangle Box(int x,int y,int w,int h) {return new Rectangle(Px(x),Px(y),Px(w),Px(h));}
    Font Face(int size,bool bold) {return new Font("Microsoft YaHei UI",Px(size),bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel);}
    Label TextAt(string words,int x,int y,int w,int h,int size,Color fg,bool bold=false) {
        var l=new Label{Text=words,Bounds=Box(x,y,w,h),Font=Face(size,bold),ForeColor=fg,
                        BackColor=Color.Transparent,TextAlign=ContentAlignment.MiddleLeft,UseMnemonic=false};
        Controls.Add(l);return l;
    }
    Button AddButton(string text,int x,int width,bool primary){
        var b=new Button{Text=text,Bounds=Box(x,367,width,42),FlatStyle=FlatStyle.Flat,
                         Font=Face(14,true),BackColor=primary?accent:Color.FromArgb(46,42,61),
                         ForeColor=primary?Color.FromArgb(38,22,60):Color.White,Cursor=Cursors.Hand};
        b.FlatAppearance.BorderSize=0;
        b.FlatAppearance.MouseOverBackColor=primary?Color.FromArgb(223,201,255):Color.FromArgb(65,56,83);
        Controls.Add(b);return b;
    }
    public SetupWindow(string directory,string desktop,string startMenu)
    {
        dir=directory;desk=desktop;menu=startMenu;
        AutoScaleMode=AutoScaleMode.None;
        using(var g=Graphics.FromHwnd(IntPtr.Zero)) scale=Math.Min(g.DpiX/96f,
            Math.Min((Screen.PrimaryScreen.WorkingArea.Height-64)/436f,(Screen.PrimaryScreen.WorkingArea.Width-35)/614f));
        Text="安装 "+AppName;
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Logo.ico"))
            brand=new Icon(stream,64,64);
        Icon=brand;
        MaximizeBox=false;FormBorderStyle=FormBorderStyle.FixedSingle;StartPosition=FormStartPosition.CenterScreen;
        ClientSize=new Size(Px(614),Px(436));BackColor=bg;DoubleBuffered=true;
        title=TextAt(AppName,112,24,458,39,27,Color.White,true);
        TextAt("版本 2.3.0     /     Windows x64     /     约 349 MB",113,67,465,26,13,soft);
        TextAt("安装位置",32,129,113,25,14,Color.White,true);
        TextAt("仅当前用户",111,129,260,25,13,soft);
        pathLabel=TextAt(dir,32,157,550,25,13,soft);
        pathLabel.AutoEllipsis=true;
        bool keep=File.Exists(Path.Combine(desk,AppName+".lnk"));
        shortcut=new CheckBox{Text=keep?"已存在同名桌面快捷方式，将保留原入口":"创建桌面快捷方式",
            Bounds=Box(34,194,540,31),Checked=!keep,Enabled=!keep,Font=Face(14,false),ForeColor=Color.White,
            BackColor=bg,FlatStyle=FlatStyle.Standard};
        Controls.Add(shortcut);
        TextAt("初次使用",49,244,260,25,14,accent,true);
        note=TextAt("打开对话需要本机的 Codex 桌面版。默认开启「指纹三题」，回到对话或新建项目时会联网发送三条测试消息并消耗 Tokens。可在左侧关闭。",49,268,515,53,13,soft);
        status=TextAt("程序和运行库均已包含",32,367,305,42,13,soft);
        progress=new ProgressBar{Bounds=Box(33,399,296,5),Style=ProgressBarStyle.Marquee,MarqueeAnimationSpeed=26,Visible=false};
        Controls.Add(progress);
        cancel=AddButton("取消",342,90,false);
        main=AddButton("开始安装",444,138,true);
        main.Name="Install";
        cancel.Click+=(s,e)=>Close();
        main.Click+=Proceed;
        CancelButton=cancel;AcceptButton=main;
        FormClosing+=(s,e)=>{if(busy)e.Cancel=true;};
        if(MsiQueryProductState(Product)==5 && File.Exists(Launcher))Ready(false);
    }
    protected override void OnHandleCreated(EventArgs args) {
        base.OnHandleCreated(args);
        try{int yes=1;DwmSetWindowAttribute(Handle,20,ref yes,4);}catch(EntryPointNotFoundException){}
    }
    protected override void OnPaintBackground(PaintEventArgs e) {
        base.OnPaintBackground(e);
        var g=e.Graphics;
        using(var brush=new LinearGradientBrush(Box(0,0,614,110),Color.FromArgb(49,39,72),Color.FromArgb(28,25,43),0f))
            g.FillRectangle(brush,Box(0,0,614,110));
        if(brand!=null)g.DrawIcon(brand,Box(30,23,64,64));
        using(var brush=new SolidBrush(Color.FromArgb(35,31,50)))g.FillRectangle(brush,Box(32,232,550,100));
        using(var pen=new Pen(Color.FromArgb(55,50,72)))g.DrawLine(pen,Px(32),Px(347),Px(582),Px(347));
    }
    string Launcher {get{return Path.Combine(dir,AppName+".exe");}}
    void Ready(bool fresh) {
        installed=true;
        title.Text=fresh?"安装完成":AppName+" 已安装";
        shortcut.Checked=File.Exists(Path.Combine(desk,AppName+".lnk"));
        shortcut.Visible=false;
        TextAt("可从 Windows 开始菜单打开。卸载时会保留个人资料库。",32,193,548,32,13,soft);
        status.Text="请使用自己的 Codex 账户";
        main.Text="打开项目管理器";cancel.Text="完成";
    }
    void Report(string text){BeginInvoke((Action)(()=>status.Text=text));}
    int Install(bool makeLink){
        string temp=Path.Combine(Path.GetTempPath(),"CodexLibrary-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        string msi=Path.Combine(temp,"CodexLibrary.msi");
        string log=Path.Combine(temp,"install.log");
        try{
            using(var resource=Assembly.GetExecutingAssembly().GetManifestResourceStream("CodexLibrary.msi"))
            using(var f=new FileStream(msi,FileMode.CreateNew,FileAccess.Write,FileShare.None))resource.CopyTo(f);
            Report("正在安装项目管理器和运行库…");
            string options=makeLink?"Core,DesktopLink":"Core";
            string args="/i \""+msi+"\" /qn /norestart /L*v \""+log+"\" ADDLOCAL="+options+
                       " INSTALLDIR=\""+dir+"\" STARTDIR=\""+menu+"\" DESKDIR=\""+desk+"\"";
            if(MsiQueryProductState(Product)==5)args+=" REINSTALL=ALL REINSTALLMODE=vomus";
            var p=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"msiexec.exe"),args);
            p.CreateNoWindow=true;p.UseShellExecute=false;p.WorkingDirectory=temp;
            using(var job=Process.Start(p)){
                job.WaitForExit();
                int rc=job.ExitCode;
                if(rc!=0 && rc!=3010){
                    string msg=rc==1618?"另一个程序正在安装，请稍后重试。":rc==1638?"当前电脑已安装其他版本。":"Windows 安装未完成，错误代码 "+rc+"。";
                    throw new IOException(msg+"\n安装日志位于 "+log);
                }
                if(!File.Exists(Launcher))throw new IOException("未找到程序入口，请查看安装日志。\n"+log);
                try{File.Delete(log);}catch(IOException){}
                return rc;
            }
        } finally {
            try{File.Delete(msi);Directory.Delete(temp,false);}catch(IOException){}catch(UnauthorizedAccessException){}
        }
    }
    async void Proceed(object sender,EventArgs args){
        if(busy)return;
        if(installed){
            try{Process.Start(new ProcessStartInfo(Launcher){WorkingDirectory=dir,UseShellExecute=false});Close();}
            catch(Exception ex){MessageBox.Show(this,ex.Message,"无法启动",MessageBoxButtons.OK,MessageBoxIcon.Warning);}
            return;
        }
        bool makeLink=shortcut.Checked && !File.Exists(Path.Combine(desk,AppName+".lnk"));
        bool option=shortcut.Enabled;
        try{
            busy=true;main.Enabled=cancel.Enabled=shortcut.Enabled=false;progress.Visible=true;
            status.Text="正在准备安装文件…";main.Text="安装中…";
            var rc=await Task.Run(()=>Install(makeLink));
            Ready(true);
            if(rc==3010)status.Text="请重新启动 Windows 以完成更新";
        }
        catch(Exception ex){
            status.Text="安装未完成";main.Text="重试";shortcut.Enabled=option;
            MessageBox.Show(this,ex.Message,AppName,MessageBoxButtons.OK,MessageBoxIcon.Warning);
        }
        finally{busy=false;progress.Visible=false;main.Enabled=cancel.Enabled=true;}
    }
    [STAThread]
    public static void Main(){
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        string path=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","CodexLibrary");
        Application.Run(new SetupWindow(path,Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
            Environment.GetFolderPath(Environment.SpecialFolder.Programs)));
    }
}
