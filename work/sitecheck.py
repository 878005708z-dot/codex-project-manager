import sys,time
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineUrlRequestInterceptor,QWebEngineSettings
from PySide6.QtCore import QTimer,QUrl
class Net(QWebEngineUrlRequestInterceptor):
 def interceptRequest(self,r):
    u=r.requestUrl()
    if u.scheme()=='https' and u.host()=='lm.ikale.io' and (u.path()=='/' or u.path().startswith(('/assets/','/data/'))) and bytes(r.requestMethod())==b'GET':return
    r.block(True)
app=QApplication([])
prof=QWebEngineProfile()
f=Net(prof);prof.setUrlRequestInterceptor(f)
page=QWebEnginePage(prof)
page.settings().setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages,False)
page.loadFinished.connect(lambda ok:print('loadFinished',ok,flush=True))
page.load(QUrl('https://lm.ikale.io/'))
def peek():
 page.runJavaScript("""JSON.stringify([document.title,document.body?.innerText?.slice(0,230), [...document.querySelectorAll('article[id^="sample-panel-"]')].map(e=>[e.id,e.innerText.slice(0,60),[...e.querySelectorAll('*')].filter(el=>el.textContent.includes('355')).slice(-4).map(x=>[x.tagName,x.className,x.textContent.length,x.textContent.slice(-32)])])])""",lambda v:print(str(v)[:1150],flush=True))
for t in (6200,19000):QTimer.singleShot(t,peek)
QTimer.singleShot(20400,app.quit)
app.exec()
del page,prof
