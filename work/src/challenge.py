"""读取 Dubias 三张题卡。成功后把原页面交给答题窗口，网页没有本机操作桥接。"""
import hashlib
import re,json
import time
from pathlib import Path
from functools import lru_cache
from PySide6.QtCore import QObject,QTimer,QUrl
from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineSettings,QWebEngineUrlRequestInterceptor

SITE='https://lm.ikale.io/'
@lru_cache(maxsize=1)
def signatures():
    raw=Path(__file__).with_name('challenges.dat').read_bytes()
    return frozenset(raw[i:i+32] for i in range(0,len(raw),32))

def question_size(text):
    if not isinstance(text,str) or not 80<len(text)<=2500:return None
    slots=re.findall(r'(?<![0-9])(?:29[2-9]|3[01][0-9]|32[0-9]|33[0-2])(?![0-9])',text)
    if len(slots)!=1:return None
    key=hashlib.sha256(text.replace(slots[0],'#').encode('utf8')).digest()
    return int(slots[0]) if key in signatures() else None

def approve(texts):
    if type(texts)!=list or len(texts)!=3:raise ValueError('网页未提供完整三题')
    counts=[question_size(t) for t in texts]
    if None in counts or len(set(counts))!=3:raise ValueError('题型或题面有变化，已阻止自动发送。请核对网站。')
    return counts

class PublicOnly(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self,r):
        url=r.requestUrl()
        if (url.scheme()=='https' and url.host()=='lm.ikale.io' and url.port(443)==443
            and not url.userInfo() and not url.hasQuery() and bytes(r.requestMethod())==b'GET'
            and (url.path()=='/' or url.path().startswith(('/assets/','/data/')))):return
        r.block(True)

class ReaderPage(QWebEnginePage):
    pinned=False
    def acceptNavigationRequest(self,url,kind,main):
        if self.pinned and main:return False
        return super().acceptNavigationRequest(url,kind,main)
    def createWindow(self,*a):return None
    def javaScriptConsoleMessage(self,*a):pass
    def javaScriptConfirm(self,*a):return False
    def javaScriptAlert(self,*a):pass
    def javaScriptPrompt(self,*a):return False,''

CARDS="""(()=>{
 const rows=[...document.querySelectorAll('article[id^="sample-panel-"]')];
 if(rows.length!==3)return [];
 return [0,1,2].map(i=>{
   const card=document.getElementById('sample-panel-'+i);
   const p=card?.querySelector('p.whitespace-pre-wrap');
   return p?.textContent?.slice(0,2501)||''
 })
})()"""

class Reader(QObject):
    def __init__(self,parent=None,storage=None):
        super().__init__(parent)
        if storage:
            # 使用独立的站点存储，保留网站自己记录的使用须知确认和主题。
            self.profile=QWebEngineProfile('Dubias',self)
            self.profile.setPersistentStoragePath(str(storage))
            self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
            self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
        else:self.profile=QWebEngineProfile(self)
        self.guard=PublicOnly(self)
        self.profile.setUrlRequestInterceptor(self.guard)
        self.profile.downloadRequested.connect(lambda item:item.cancel())
        self.profile.setHttpCacheMaximumSize(36*1024*1024)
        self.timer=QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.tick)
        self.page=None
        self.callback=None
    def fetch(self,callback):
        self.stop()
        self.callback=callback
        self.deadline=time.monotonic()+35
        self.waiting=False
        self.page=page=ReaderPage(self.profile,self)
        for opt in ('JavascriptCanOpenWindows','LocalContentCanAccessFileUrls','JavascriptCanAccessClipboard','JavascriptCanPaste','PluginsEnabled','WebGLEnabled','FullScreenSupportEnabled'):
            page.settings().setAttribute(getattr(QWebEngineSettings.WebAttribute,opt),False)
        page.loadFinished.connect(lambda ok:self.loaded(page,ok))
        self.ready=False
        page.load(QUrl(SITE))
        self.timer.start()
    def loaded(self,page,ok):
        if self.page!=page:return
        if not ok:self.finish([],'无法加载 lm.ikale.io，未发送任何题目')
        else:self.ready=True
    def tick(self):
        if time.monotonic()>self.deadline:
            self.finish([],'在 35 秒内未读取到三张题卡，请检查网络或网站状态')
            return
        if self.ready and not self.waiting and self.page:
            p=self.page
            self.waiting=True
            p.runJavaScript('JSON.stringify('+CARDS+')',1,lambda rows:self.collect(p,rows))
    def collect(self,page,rows):
        if page!=self.page:return
        self.waiting=False
        if not rows:return
        try:rows=json.loads(rows)
        except (TypeError,ValueError):return
        if not rows or not all(rows):return
        try:approve(rows)
        except (ValueError,OSError) as e:self.finish([],str(e))
        else:self.finish(rows,'')
    def finish(self,rows,error):
        cb=self.callback
        self.timer.stop()
        self.callback=None
        if error:self.stop()
        else:self.page.pinned=True
        if cb:cb(rows,error)
    def take_page(self):
        if not self.page or not self.page.pinned:raise ValueError('没有可用的原题页')
        page,self.page=self.page,None
        return page
    def stop(self):
        self.timer.stop()
        self.callback=None
        page,self.page=self.page,None
        if page:
            page.triggerAction(QWebEnginePage.WebAction.Stop)
            page.deleteLater()
