import sys,os,time,json
from pathlib import Path
here=Path(__file__).resolve().parent
src=here/'src'
sys.path.insert(0,str(src))
import main
from main import QApplication,QTimer,Window,Library
from PySide6.QtCore import QEventLoop
from PySide6.QtTest import QTest
from PySide6.QtGui import QImage,QPainter,QPixmap
from PySide6.QtSvg import QSvgRenderer
app=QApplication([])
app.setStyle('Fusion')
def icon():
    im=QImage(256,256,QImage.Format_ARGB32)
    im.fill(0)
    painter=QPainter(im)
    painter.setRenderHint(QPainter.Antialiasing,True)
    painter.setBrush(main.QColor('#101922'))
    painter.setPen(main.Qt.NoPen)
    painter.drawRoundedRect(0,0,256,256,54,54)
    painter.translate(21,21)
    painter.scale(214/64,214/64)
    QSvgRenderer(str(src/'界面/mark.svg')).render(painter)
    painter.end()
    im.save(str(src/'mark.png'))
    from PIL import Image
    Image.open(src/'mark.png').save(src/'icon.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
icon()
main.DATA=here/'cache'
lib=Library(main.DATA)
lib.index=json.loads((main.DATA/'index.json').read_text(encoding='utf8'))
lib.map={x['id']:x for x in lib.index['library']}
main.Bridge.rescan=lambda self: None
w=Window(lib)
w.resize(1440,900)
w.move(0,0)
w.show()
page=w.browser.page()
def js(s):
    out=[]
    loop=QEventLoop()
    page.runJavaScript(s,lambda x:(out.append(x),loop.quit()))
    QTimer.singleShot(5000,loop.quit)
    loop.exec()
    return out[0] if out else None
def snap(n,delay=340):
    QTest.qWait(delay)
    w.grab().save(str(here/(n+'.png')))
    print(n,js('document.body.innerText.slice(0,220)'),flush=True)
for k in range(30):
    QTest.qWait(150)
    if js("!!document.querySelector('.cards')"):break
print('scale',app.primaryScreen().devicePixelRatio(),app.primaryScreen().availableGeometry(),flush=True)
snap('desktop',900)
if js("!!document.querySelector('.hero')"):
    js("document.querySelector('.hero').click()")
    snap('detail',500)
    js("navTo('stats')")
    snap('stats',350)
    js("navTo('library')")
    w.resize(960,655)
    snap('compact',600)
    print('bounds',js("JSON.stringify([...document.querySelectorAll('#filters,.tabs,.hero,.heroCopy,#nav,.cards')].map(e=>[e.className,e.scrollWidth,e.clientWidth,e.scrollHeight,e.clientHeight]))"))
w.close()
