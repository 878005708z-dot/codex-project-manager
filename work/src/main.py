"""Codex 项目管理器的 Windows 窗口。静态界面与本机操作之间仅有白名单消息。"""
import os,sys,traceback,ctypes,json,time,threading
from pathlib import Path
APP=Path(__file__).resolve().parent
sys.path.insert(0,str(APP))
DATA=APP.parent/'资料库'
DATA.mkdir(exist_ok=True,parents=True)
def log(e):
    with (DATA/'运行问题.log').open('a',encoding='utf8') as f:f.write(time.ctime()+' '+str(e)+'\n')
def error(*exc):log(''.join(traceback.format_exception(*exc)))
sys.excepthook=error
try:
    from PySide6.QtCore import QObject,Signal,Slot,Qt,QUrl,QTimer,QSize
    from PySide6.QtGui import QIcon,QColor,QDesktopServices
    from PySide6.QtWidgets import QApplication,QMainWindow,QFileDialog
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineSettings,QWebEngineUrlRequestInterceptor
    from PySide6.QtWebEngineWidgets import QWebEngineView
    import inventory as inv
    from library import Library
    import ctypes.wintypes as wt
except Exception as e:
    log(traceback.format_exc())
    ctypes.windll.user32.MessageBoxW(None,'组件载入失败。请完整解压程序文件夹。\n'+str(e),'Codex 项目管理器',16)
    raise
TITLE='Codex 项目管理器'
ENTRY=APP/'界面'/'index.html'
def packed(data):
    return json.dumps(data,separators=(',',':'),ensure_ascii=False)
class Gate(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self,info):
        u=info.requestUrl()
        if u.scheme() in ('data','qrc','blob','about'):return
        if u.isLocalFile():
            path=Path(u.toLocalFile())
            if path.parent in (ENTRY.parent,DATA/'封面') and path.suffix.lower() in ('.js','.html','.css','.svg','.png','.jpg','.woff2'):return
        info.block(True)

class Page(QWebEnginePage):
    def acceptNavigationRequest(self,url,typ,main):
        return url.toLocalFile()==str(ENTRY).replace('\\','/') or url==QUrl.fromLocalFile(str(ENTRY))
    def javaScriptConsoleMessage(self,level,msg,number,sid):
        if level==QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:log(f'JS {number}: '+msg[:400])
    def createWindow(self,typ):return None

class Bridge(QObject):
    progress=None
    scanError=''
    ended=Signal(object)
    failed=Signal(str)
    def __init__(self,win,lib):
        super().__init__(win)
        self.win=win
        self.lib=lib
        self.probe=None
        self.busy=False
        self.ended.connect(self.done)
        self.failed.connect(self.fail)
    @Slot(str)
    def control(self,action):
        w=self.win
        if action=='min':w.showMinimized()
        elif action=='max':
            if w.isMaximized():w.showNormal()
            else:w.showMaximized()
        elif action=='drag':w.windowHandle().startSystemMove()
        elif action=='exit':w.close()
        elif action.startswith('resize'):
            if not w.isMaximized():
                edges={'n':Qt.TopEdge,'s':Qt.BottomEdge,'e':Qt.RightEdge,'w':Qt.LeftEdge}
                v=Qt.Edge(0)
                for side in action[6:]:v|=edges.get(side,Qt.Edge(0))
                w.windowHandle().startSystemResize(v)
    @Slot(str,str,result=str)
    def call(self,action,raw):
        try:
            v=json.loads(raw)
            ans=self.handle(action,v)
            return packed(dict(ok=True,data=ans))
        except Exception as ex:
            if not isinstance(ex,(ValueError,OSError)):log(traceback.format_exc())
            return packed(dict(ok=False,error=str(ex)[:260]))
    def handle(self,action,v):
        lib=self.lib
        k=v.get('id')
        if action=='ready':
            self.rescan()
            return lib.snapshot() if lib.map else None
        if action=='scan':self.rescan();return True
        if action=='status':
            if self.busy:return dict(progress=self.progress or dict(title='读取项目',i=0,total=1))
            if self.scanError:return dict(fail=self.scanError)
            return dict(data=lib.snapshot())
        if action=='save':return lib.update(k,v)
        if action=='organize':
            from organize import organize
            return organize(lib,v)
        if action=='layout' and v.get('value') in ('list','grid','desk'):
            lib.config['layout']=v['value']
            lib.persist()
            return True
        if action=='probeStart':
            if self.probe is None:
                from probe import Probe
                self.probe=Probe(self,lib)
            return self.probe.start(v)
        if action=='probeStatus':return self.probe.state if self.probe else {'phase':'idle'}
        if action=='probeCancel':return bool(self.probe and self.probe.cancel())
        if action=='probeOpen' and self.probe:return self.probe.open_target()
        if action=='probeSheet' and self.probe:return self.probe.show_answers(v.get('sheet'))
        if action=='fingerprint' and type(v.get('value')) is bool:
            if self.probe and self.probe.busy:raise ValueError('请等待本次三题处理完毕')
            old=lib.config.get('fingerprint',True)
            lib.config['fingerprint']=v['value']
            try:lib.persist()
            except OSError:
                lib.config['fingerprint']=old
                raise
            return v['value']
        if action=='codex':
            from codex_link import dispatch
            return dispatch(lib,v)
        if action=='launch':return lib.run(k)
        if action=='export':return lib.export(k)
        if action=='open':return lib.open_item(k,v.get('file',''),v.get('reveal',False))
        if action in ('chooseFile','choosePic'):
            art=action=='choosePic'
            path,_=QFileDialog.getOpenFileName(self.win,'选择封面图片' if art else '手动指定入口',lib.get(k)['path'],
                '图片 (*.jpg *.jpeg *.png *.webp *.bmp *.gif)' if art else '启动入口 (*.exe *.cmd *.bat *.lnk *.html *.htm *.py *.pyw *.ps1 *.jar package.json)')
            return lib.custom(k,Path(path),art) if path else None
        if action=='folder':
            path=QFileDialog.getExistingDirectory(self.win,'选择单个项目文件夹',str(inv.BASE))
            if not path:return None
            if not inv.valid_project(Path(path)) or inv.is_link(Path(path)):raise ValueError('请选择具体的本地项目文件夹')
            if inv.identity(path) in lib.map:return {'exists':inv.identity(path)}
            lib.config['extra'].append(path);lib.persist();self.rescan()
            return dict(added=path)
        if action=='removeExtra':
            if v['path'] in lib.config['extra']:
                lib.config['extra'].remove(v['path'])
                lib.persist()
                self.rescan()
            return True
        if action=='location':
            path={'data':lib.data,'docs':lib.data/'交接文档','manual':APP.parent/'使用说明.md'}.get(v.get('what'))
            if path:
                if not path.suffix:path.mkdir(exist_ok=True)
                os.startfile(str(path))
            return True
        if action=='clipboard':
            QApplication.clipboard().setText(str(v.get('text',''))[:90000]);return True
        raise ValueError('当前操作不可用')
    def rescan(self):
        if self.busy:return
        self.busy=True
        self.progress=None
        self.scanError=''
        extra=list(self.lib.config['extra'])
        def progress(title,a,b):
            self.progress=dict(title=title,i=a,total=b)
        def job():
            try:
                progress('正在查找项目',0,1)
                idx=inv.scan(self.lib.data,extra,progress)
                self.ended.emit(idx)
            except Exception as exc:
                log(traceback.format_exc());self.failed.emit(str(exc))
        threading.Thread(target=job,daemon=True).start()
    @Slot(object)
    def done(self,idx):
        self.busy=False
        try:
            self.lib.finish(idx)
            self.progress=None
        except Exception as exc:self.fail(str(exc))
    @Slot(str)
    def fail(self,msg):
        self.busy=False
        self.scanError=msg[:180]

class Window(QMainWindow):
    def __init__(self,lib):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.setWindowIcon(QIcon(str(APP/'icon.ico')))
        self.setWindowFlags(Qt.Window|Qt.FramelessWindowHint|Qt.WindowMinMaxButtonsHint|Qt.WindowSystemMenuHint)
        self.setMinimumSize(900,620)
        self.setStyleSheet('QMainWindow{background:#0d1016}')
        self.lib=lib
        view=self.browser=QWebEngineView(self)
        view.setContextMenuPolicy(Qt.NoContextMenu)
        view.setAcceptDrops(False)
        self.setCentralWidget(view)
        profile=QWebEngineProfile.defaultProfile()
        self.gate=Gate(self)
        profile.setUrlRequestInterceptor(self.gate)
        page=Page(profile,view)
        page.setBackgroundColor(QColor('#0d1016'))
        view.setPage(page)
        for attr,yes in [('LocalContentCanAccessRemoteUrls',False),('LocalContentCanAccessFileUrls',True),('JavascriptCanOpenWindows',False),('PluginsEnabled',False),('LocalStorageEnabled',False),('WebGLEnabled',False),('ShowScrollBars',True)]:
            page.settings().setAttribute(getattr(QWebEngineSettings.WebAttribute,attr),yes)
        self.channel=QWebChannel(page)
        self.bridge=Bridge(self,lib)
        self.channel.registerObject('host',self.bridge)
        page.setWebChannel(self.channel)
        page.renderProcessTerminated.connect(lambda why,n:log('界面进程中断 '+str(why)+' '+str(n)))
        view.load(QUrl.fromLocalFile(str(ENTRY)))
        geo=QApplication.primaryScreen().availableGeometry()
        self.setMinimumSize(min(900,geo.width()),min(620,geo.height()))
        self.resize(min(1550,int(geo.width()*.92)),min(960,int(geo.height()*.92)))
        self.move(geo.center()-self.rect().center())
        try:
            value=ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wt.HWND(int(self.winId())),33,ctypes.byref(value),4)
        except Exception:pass
    def closeEvent(self,event):
        if self.bridge.probe:
            if self.bridge.probe.state['phase']=='sending':
                event.ignore()
                return
            self.bridge.probe.cancel()
        for s in self.lib.sites.values():
            s.shutdown()
            s.server_close()
        self.lib.sites.clear()
        event.accept()

def main():
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype=wt.HANDLE
    mutex=kernel.CreateMutexW(None,True,'Local\\CodexShelf_'+inv.identity(DATA))
    if mutex and ctypes.get_last_error()==183:
        u=ctypes.windll.user32
        u.FindWindowW.restype=wt.HWND
        hwnd=u.FindWindowW(None,TITLE)
        if hwnd:
            if u.IsIconic(wt.HWND(hwnd)):u.ShowWindow(wt.HWND(hwnd),9)
            elif not u.IsWindowVisible(wt.HWND(hwnd)):u.ShowWindow(wt.HWND(hwnd),5)
            u.SetForegroundWindow(wt.HWND(hwnd))
        return 0
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Codex.Shelf.Library.1')
    app=QApplication(sys.argv)
    app.setApplicationName('CodexShelf')
    app.setOrganizationName('CodexShelf')
    app.setStyle('Fusion')
    window=Window(Library(DATA))
    window.show()
    if app.primaryScreen().availableGeometry().height()<800:window.showMaximized()
    return app.exec()

if __name__=='__main__':sys.exit(main())
