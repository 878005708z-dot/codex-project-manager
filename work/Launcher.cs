using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("Codex 项目管理器")]
[assembly: AssemblyDescription("Codex 项目管理器")]
[assembly: AssemblyProduct("Codex 项目管理器")]
[assembly: AssemblyVersion("2.3.0.0")]
internal static class Launcher
{
    [STAThread]
    static void Main()
    {
        try
        {
            var root = AppDomain.CurrentDomain.BaseDirectory;
            var app = Path.Combine(root,"程序");
            var python = Path.Combine(app,"runtime","pythonw.exe");
            var file = Path.Combine(app,"main.py");
            if(!File.Exists(file) || !File.Exists(python))
                throw new IOException("请先完整解压压缩包，并让项目管理器与「程序」文件夹放在一起。");
            var start = new ProcessStartInfo(python, "-I -B \"" + file + "\"");
            start.WorkingDirectory = app;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            Process.Start(start);
        }
        catch(Exception e)
        {
            MessageBox.Show(e.Message,"Codex 项目管理器",MessageBoxButtons.OK,MessageBoxIcon.Error);
        }
    }
}
