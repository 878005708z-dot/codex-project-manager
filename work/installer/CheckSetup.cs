using System;
using System.Windows.Forms;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
class CheckSetup
{
    [DllImport("msi.dll",CharSet=CharSet.Unicode)] static extern int MsiQueryProductState(string code);
    static void Snap(Form f,string path){
        f.Refresh();
        Application.DoEvents();
        using(Bitmap bmp=new Bitmap(f.Width,f.Height)){
            f.DrawToBitmap(bmp,new Rectangle(0,0,f.Width,f.Height));
            bmp.Save(path,System.Drawing.Imaging.ImageFormat.Png);
        }
    }
    [STAThread] static int Main(string[] args) {
        string exe=Path.GetFullPath(args[0]),root=Path.GetFullPath(args[1]);
        try{
            if(!Directory.Exists(root) || MsiQueryProductState("{743839CC-EDB8-4620-95F0-61B3817A8B8F}")!=-1)
                throw new Exception("Please use a clean installation environment.");
            string[] dirs={Path.Combine(root,"安装 目录"),Path.Combine(root,"测试桌面"),Path.Combine(root,"开始菜单")};
            foreach(string d in dirs){if(Directory.Exists(d))throw new Exception("not empty");Directory.CreateDirectory(d);}
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            var t=Assembly.LoadFrom(exe).GetType("SetupWindow");
            using(Form f=(Form)Activator.CreateInstance(t,new object[]{dirs[0],dirs[1],dirs[2]})){
                f.StartPosition=FormStartPosition.Manual;
                f.Location=new Point(-30000,-30000);
                f.ShowInTaskbar=false;f.Opacity=0;
                f.Show();
                Snap(f,Path.Combine(root,"setup.png"));
                if(args.Length>2)return 0;
                var flags=BindingFlags.NonPublic|BindingFlags.Instance;
                int code=(int)t.GetMethod("Install",flags).Invoke(f,new object[]{true});
                Console.WriteLine("MSI exit: "+code);
                Application.DoEvents();
                t.GetMethod("Ready",flags).Invoke(f,new object[]{true});
                Snap(f,Path.Combine(root,"done.png"));
                f.Close();
            }
            return 0;
        } catch(Exception e){Console.WriteLine(e.ToString());return 1;}
    }
}
