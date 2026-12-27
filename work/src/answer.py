"""Dubias 手动答题窗口。每个标签持有取题时的 QWebEnginePage，不根据地址重新加载。"""
import os,time
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QShortcut,QKeySequence,QDesktopServices
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QTabWidget,QLabel,QPushButton,QMenu
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage

# 阻止常见的意外换题动作。保留网页自身的使用须知、阅读确认、粘贴和检测。
KEEP_SET=r"""
(()=>{
 if(window.__codexOriginalSet)return;
 window.__codexOriginalSet=true;
 const protect=e=>{
   if(e.type==='keydown'){
     if(e.key!=='F5' && !(e.ctrlKey && e.key.toLowerCase()==='r'))return;
   }else{
     const b=e.target.closest('button,a');
     if(!b||b.closest('[role="dialog"],[aria-modal="true"]'))return;
     if(!['换一组提示词','換一組提示詞','New prompts','重新检测','重新檢測','Start over','API'].includes(b.innerText.trim()) &&
         !(b.tagName==='A' && b.hash && !b.hash.includes('disclaimer')))return;
   }
   e.preventDefault();e.stopImmediatePropagation();
   const msg=document.createElement('div');
   msg.textContent='本页保留当前三题。需要新题时，请从项目管理器发起下一轮。';
   msg.style.cssText='position:fixed;z-index:2147483647;bottom:26px;left:50%;transform:translateX(-50%);background:#302640;color:#eee7ff;border:1px solid #73608e;padding:12px 19px;border-radius:12px;pointer-events:none;font-size:14px';
   document.body.append(msg);setTimeout(()=>msg.remove(),2500);
 };
 window.addEventListener('click',protect,true);
 window.addEventListener('keydown',protect,true);
})()
"""
# 窄屏时，原站会把三张卡片收进分段按钮。先切到目标卡，再定位回复框。
JUMP="""(i=>{
 if(document.querySelector('[role="dialog"],[aria-modal="true"],dialog[open]'))return;
 const find=()=>document.querySelector('#sample-panel-'+i+' textarea');
 if(!find())document.getElementById('sample-trigger-'+i)?.click();
 let n=0;
 const focus=()=>{
  const field=find();
  if(!field){if(++n<12)setTimeout(focus,50);return}
  field.scrollIntoView({block:'center',behavior:'smooth'});
  field.focus({preventScroll:true});
 };
 focus()
})(%d)"""

STYLE="""
QMainWindow,QWidget#base{background:#12111c;color:#eeeaf8}
#bar{background:#191724;border-bottom:1px solid #332e43}
#bar QLabel{color:#dbd5ee;font:13px "Microsoft YaHei UI"}
#bar QLabel#site{font:bold 15px "Segoe UI";color:#dcc3ff}
#bar QLabel#guide{color:#b4aeca}
#bar QPushButton{border:1px solid #474059;border-radius:7px;background:#262235;
 color:#e7dafa;padding:7px 12px;font:13px "Microsoft YaHei UI"}
#bar QPushButton:hover{background:#3b3052;border-color:#9d7ad4}
#bar QPushButton:pressed{background:#4b386c}
#bar QPushButton#chat{border:1px solid #c7a6ff;background:#c7a6ff;color:#251539;font-weight:600}
#bar QPushButton#chat:hover{background:#dec8ff}
QTabWidget::pane{border:0}
QTabBar::tab{padding:8px 16px;background:#12111c;color:#b4aeca;font:13px "Microsoft YaHei UI";
 border-top:2px solid transparent;min-width:140px}
QTabBar::tab:selected{color:#fff;background:#282439;border-top-color:#c7a6ff}
QTabBar::tab:hover{background:#302a41}
"""

def link(req):
    u=req.requestedUrl()
    if req.isUserInitiated() and u.toString()=='https://lm.ikale.io/#/disclaimer':
        QDesktopServices.openUrl(QUrl('https://lm.ikale.io/#/disclaimer'))

class AnswerView(QWebEngineView):
    def __init__(self,page,state,parent):
        super().__init__(parent)
        self.key=state['sheet']
        self.tid=state['tid']
        self.counts=state['counts']
        self.label=state['target']
        self.setAcceptDrops(False)
        page.setParent(self)
        self.setPage(page)
        page.newWindowRequested.connect(link)
        for name in ('Reload','ReloadAndBypassCache','Back','Forward'):
            page.action(getattr(QWebEnginePage.WebAction,name)).setEnabled(False)
        page.runJavaScript(KEEP_SET,1)
    def contextMenuEvent(self,event):
        menu=QMenu(self)
        for name,title in [('Undo','撤销'),('Cut','剪切'),('Copy','复制'),('Paste','粘贴'),('SelectAll','全选')]:
            action=self.page().action(getattr(QWebEnginePage.WebAction,name))
            option=menu.addAction(title)
            option.setEnabled(action.isEnabled())
            option.triggered.connect(action.trigger)
        menu.exec(event.globalPos())
        menu.deleteLater()

class AnswerWindow(QMainWindow):
    def __init__(self,launcher):
        super().__init__()
        self.launcher=launcher
        if launcher:
            self.setWindowIcon(launcher.windowIcon())
            if launcher.testAttribute(Qt.WA_DontShowOnScreen):
                self.setAttribute(Qt.WA_DontShowOnScreen,True)
                self.setAttribute(Qt.WA_ShowWithoutActivating,True)
        self.setWindowTitle('Dubias · 指纹三题')
        self.setStyleSheet(STYLE)
        base=QWidget()
        base.setObjectName('base')
        self.setCentralWidget(base)
        layout=QVBoxLayout(base)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        bar=QWidget()
        bar.setObjectName('bar')
        row=QHBoxLayout(bar)
        row.setContentsMargins(16,10,16,10)
        row.setSpacing(8)
        self.site=QLabel('lm.ikale.io')
        self.site.setObjectName('site')
        row.addWidget(self.site)
        self.guide=QLabel('原题已保留  ·  点击题号定位粘贴框')
        self.guide.setObjectName('guide')
        row.addWidget(self.guide)
        row.addStretch()
        self.buttons=[]
        for n in range(3):
            btn=QPushButton()
            btn.setToolTip('定位到第 '+str(n+1)+' 题的回复框，按 Ctrl+V 粘贴')
            btn.clicked.connect(lambda checked=False,i=n:self.jump(i))
            row.addWidget(btn)
            self.buttons.append(btn)
        home=QPushButton('项目库')
        home.clicked.connect(self.library)
        row.addWidget(home)
        chat=QPushButton('回到 Codex')
        chat.setObjectName('chat')
        chat.setToolTip('打开这组题对应的对话，不重复发题')
        chat.clicked.connect(self.chat)
        row.addWidget(chat)
        layout.addWidget(bar)
        self.tabs=QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.ElideRight)
        self.tabs.currentChanged.connect(self.tab_changed)
        self.tabs.tabCloseRequested.connect(self.discard)
        layout.addWidget(self.tabs,1)
        for key in ['F5','Ctrl+R','Ctrl+Shift+R','Ctrl+F5']:
            QShortcut(QKeySequence(key),self).activated.connect(lambda:None)
        geo=(launcher.screen() if launcher else QApplication.primaryScreen()).availableGeometry()
        self.setMinimumSize(min(690,geo.width()),min(490,geo.height()))
        self.resize(min(1400,int(geo.width()*.93)),min(960,int(geo.height()*.92)))
        self.move(geo.center()-self.rect().center())
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.guide.setVisible(self.width()>=970)
    def add(self,page,state):
        view=AnswerView(page,state,self.tabs)
        title=time.strftime('%H:%M:%S',time.localtime(state['time']))+'   '+view.label.replace('\n',' ')
        index=self.tabs.addTab(view,((title[:28]+'…') if len(title)>29 else title).replace('&','&&'))
        self.tabs.setTabToolTip(index,title.replace('<','＜')+'  ·  对话 '+view.tid[-6:])
        self.tabs.setTabsClosable(self.tabs.count()>1)
        self.show_page(view.key)
    def show_page(self,key=None):
        if key:
            pos=next((i for i in range(self.tabs.count()) if self.tabs.widget(i).key==key),None)
            if pos is None:raise ValueError('这组原题页已关闭，未重新取题')
            self.tabs.setCurrentIndex(pos)
        if self.isMinimized():self.showNormal()
        else:self.show()
        self.raise_()
        if not self.testAttribute(Qt.WA_DontShowOnScreen):self.activateWindow()
        return True
    def tab_changed(self,index):
        if index<0:return
        view=self.tabs.widget(index)
        self.setWindowTitle('Dubias · 指纹三题  —  '+view.label[:48])
        for i,btn in enumerate(self.buttons):
            btn.setText('第 '+str(i+1)+' 题 · '+str(view.counts[i]))
    def discard(self,index):
        if self.tabs.count()<=1:return
        view=self.tabs.widget(index)
        self.tabs.removeTab(index)
        view.deleteLater()
        self.tabs.setTabsClosable(self.tabs.count()>1)
    def jump(self,i):
        view=self.tabs.currentWidget()
        view.setFocus()
        view.page().runJavaScript(JUMP%i,1)
    def library(self):
        if not self.launcher:return
        if self.launcher.isMinimized():self.launcher.showNormal()
        else:self.launcher.show()
        self.launcher.raise_()
        self.launcher.activateWindow()
    def chat(self):
        try:os.startfile('codex://threads/'+self.tabs.currentWidget().tid)
        except OSError:self.statusBar().showMessage('无法唤起 Codex，请检查桌面端。',4000)
