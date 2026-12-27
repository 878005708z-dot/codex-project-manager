from pathlib import Path
import sys,subprocess,shutil,os,zipfile,pefile
here=Path(__file__).resolve().parent
root=here.parent
out=root/'outputs'
code=out/'程序'
src=here/'src'
rt=code/'runtime'
py=Path(sys.prefix)
site=py/'Lib'/'site-packages'
qt=site/'PySide6'
git=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Git/mingw64'
def copy(p,t):
    t.parent.mkdir(parents=True,exist_ok=True)
    if t.exists() and (t.stat().st_size,t.stat().st_mtime_ns)==(p.stat().st_size,p.stat().st_mtime_ns):return
    shutil.copy2(p,t)
def files():
    for p in src.rglob('*'):
        if p.is_file() and p.suffix.lower() in ('.py','.html','.css','.js','.svg','.ico','.dat'):
            copy(p,code/p.relative_to(src))
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    out.mkdir(parents=True,exist_ok=True)
    exe=out/'Codex 项目管理器.exe'
    if not exe.exists() or exe.stat().st_mtime<(here/'Launcher.cs').stat().st_mtime:
        subprocess.run([str(csc),'/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001','/win32icon:'+str(src/'icon.ico'),'/out:'+str(exe),'/reference:System.Windows.Forms.dll',str(here/'Launcher.cs')],check=True)
def runtime():
    rt.mkdir(exist_ok=True,parents=True)
    for name in ['pythonw.exe','python.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll']:copy(py/name,rt/name)
    for p in (py/'DLLs').glob('*'):
        if p.suffix.lower() in ('.dll','.pyd') and 'test' not in p.name and not p.name.startswith(('_tk','tcl','tk')):copy(p,rt/p.name)
    (rt/'python312._pth').write_text('python312.zip\n.\nLib\n',encoding='ascii')
    with zipfile.ZipFile(rt/'python312.zip','w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in (py/'Lib').rglob('*.py'):
            parts=p.relative_to(py/'Lib').parts
            if any(x in ('site-packages','tkinter','turtledemo','idlelib','test','tests','unittest','venv','ensurepip','distutils','lib2to3') for x in parts):continue
            z.write(p,p.relative_to(py/'Lib').as_posix())
    for name in ['shiboken6','PIL']:
        for p in (site/name).iterdir():
            if p.suffix.lower() in ('.dll','.py','.pyd'):copy(p,rt/'Lib'/name/p.name)
    copied=set()
    def dll(p):
        if p.name.lower() in copied:return
        copied.add(p.name.lower())
        copy(p,rt/'Lib/PySide6'/p.relative_to(qt))
        with pefile.PE(str(p),fast_load=True) as pe:
            pe.parse_data_directories(directories=[1,13])
            for row in getattr(pe,'DIRECTORY_ENTRY_IMPORT',[])+getattr(pe,'DIRECTORY_ENTRY_DELAY_IMPORT',[]):
                k=row.dll.decode('ascii')
                x=qt/k
                if x.is_file():dll(x)
    for n in ('QtCore','QtGui','QtWidgets','QtNetwork','QtWebChannel','QtWebEngineCore','QtWebEngineWidgets','QtPrintSupport','QtPositioning','QtQuick','QtQml','QtOpenGL','QtOpenGLWidgets','QtSvg'):
        if (qt/(n+'.pyd')).exists():dll(qt/(n+'.pyd'))
    for n in ['QtWebEngineProcess.exe','plugins/platforms/qwindows.dll','plugins/imageformats/qico.dll','plugins/imageformats/qjpeg.dll','plugins/imageformats/qsvg.dll','plugins/styles/qmodernwindowsstyle.dll','plugins/tls/qschannelbackend.dll','opengl32sw.dll']:
        if (qt/n).exists():dll(qt/n)
    for f in [qt/'__init__.py',qt/'_config.py',qt/'_git_pyside_version.py',*list((qt/'resources').iterdir()),*list((qt/'translations').glob('qt*_zh_CN.qm')),*list((qt/'translations/qtwebengine_locales').glob('*.pak'))]:
        if not f.exists() or '.debug.' in f.name:continue
        if f.suffix=='.pak' and f.parent.name=='qtwebengine_locales' and f.stem not in ('en-US','zh-CN'):continue
        copy(f,rt/'Lib/PySide6'/f.relative_to(qt))
    for f in (qt/'support').rglob('*.py'):
        copy(f,rt/'Lib/PySide6'/f.relative_to(qt))
    copy(git/'bin/libzstd.dll',rt/'libzstd.dll')
    licenses=rt/'licenses'
    copy(git/'share/licenses/zstd/LICENSE',licenses/'Zstandard.txt')
    copy(py/'LICENSE.txt',licenses/'Python.txt')
    for name in ('COPYING','COPYING.LESSER'):
        text=next(site.glob('python_bidi-*.dist-info/licenses/'+name),None)
        if text:copy(text,licenses/(name+'.txt'))
    for n in ('pillow','pyside6','shiboken6'):
        for d in site.glob(n+'*.dist-info'):
            for p in (d/'licenses').rglob('*'):
                if p.is_file():copy(p,licenses/d.name/p.relative_to(d/'licenses'))
    print('runtime',len(copied),'qt binaries,',sum(p.stat().st_size for p in rt.rglob('*') if p.is_file())//1048576,'MiB')
def zip_release():
    name='Codex 项目管理器'
    with zipfile.ZipFile(out/(name+' - Windows x64.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in [out/(name+'.exe'),out/'使用说明.md',*code.rglob('*')]:
            if p.is_file() and '__pycache__' not in p.parts:
                z.write(p,name+'/'+p.relative_to(out).as_posix())
    zip_source()
def zip_source():
    name='Codex 项目管理器'
    setup=[here/'installer'/file for file in ('package.py','windows_msi.py','Setup.cs','Setup.manifest','CheckSetup.cs')]
    with zipfile.ZipFile(out/(name+' - 源码.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in [here/'Launcher.cs',here/'build.py',here/'verify.py',here/'iteration.py',here/'publish_previews.py',
                  here/'build_questions.py',here/'test21.py',here/'queue_flow.py',here/'rpcprobe.py',here/'BUILD.md',*setup,*src.rglob('*')]:
            if p.is_file() and '__pycache__' not in p.parts:z.write(p,'work/'+p.relative_to(here).as_posix())
        z.write(out/'使用说明.md','outputs/使用说明.md')
if __name__=='__main__':
    files()
    if 'runtime' in sys.argv:runtime()
    if 'zip' in sys.argv:zip_release()
