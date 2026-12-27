import sys,json,time
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parent/'outputs'
sys.path.insert(0,str(out/'程序'))
import main
from main import QApplication,Window,Library,QTimer,Qt
from PySide6.QtCore import QEventLoop
sys.excepthook=sys.__excepthook__
def pause(ms):
    loop=QEventLoop();QTimer.singleShot(ms,loop.quit);loop.exec()
def js(s):
    l=QEventLoop()
    r=[]
    w.browser.page().runJavaScript(s,lambda x:(r.append(x),l.quit()))
    QTimer.singleShot(2400,l.quit);l.exec()
    return r[0] if r else None
def snap(n):
    pause(700)
    picture=w.grab()
    dest=here/'release-2'
    dest.mkdir(exist_ok=True)
    assert picture.save(str(dest/n))
    picture.scaledToWidth(990,Qt.SmoothTransformation).save(str(dest/('sm-'+n)))
    print(n,picture.size(),js("JSON.stringify([document.querySelector('h1').textContent,all.length,document.querySelectorAll('.cards img').length,document.querySelectorAll('.rank').length])"))
app=QApplication([])
app.setStyle('Fusion')
lib=Library(out/'资料库')
main.Bridge.rescan=lambda self:None
w=Window(lib)
w.setAttribute(Qt.WA_DontShowOnScreen,True)
w.setAttribute(Qt.WA_ShowWithoutActivating,True)
w.resize(1440,900);w.show()
for _ in range(50):
    pause(100)
    if js("!!D"):break
js("layout='desk';render(true)")
pause(250)
js("inspect(all.find(p=>p.ready&&p.media.length>=2).id,true)")
snap('首页.png')
js("document.querySelector('#probeInfo').click()")
snap('指纹三题.png')
js("closeModal()")
w.resize(900,620)
snap('紧凑三栏.png')
w.resize(1440,900)
pause(300)
js("openProject(deskId)")
snap('项目详情.png')
js("detailTab='threads';render(true)")
snap('关联对话.png')
js("navTo('library');layout='grid';render(true)")
snap('封面视图.png')
js("navTo('stats')")
snap('用量统计.png')
js("navTo('library');openProject(all.find(p=>p.media.some(m=>m.source==='文件速览')).id);photo=1;render()")
snap('文件速览.png')
js("navTo('groups')")
snap('项目合集.png')
js("openGroup(D.groups.find(g=>g.auto).id)")
snap('合集详情.png')
js("showCompare(coverSort(activeGroup()).map(p=>p.id))")
snap('并排对比.png')
js("splitView=true;splitPosition=380;renderComparison()")
snap('滑动对比.png')
js("zoomPair=true;pictureAt=[1,1];renderComparison()")
snap('放大对比.png')
js("closeModal();navTo('library');picking=true;render(true);pickOne(visibleIds[0]);pickOne(visibleIds[1])")
snap('批量整理.png')
w.close()
