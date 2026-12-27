"""只从虚构数据生成文档截图，无需访问个人项目或联网。"""
import sys,tempfile,time
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'src'))
import main
from main import QApplication,Window,Qt,QTimer,Library
app=QApplication([])
app.setStyle('Fusion')
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    main.DATA=folder/'data'
    lib=Library(main.DATA)
    names=['山间气象站','星际快递','像素画板','日落相册','小小植物园','深空信号','城市漫游','云端书架']
    for n,title in enumerate(names):
        d=folder/'projects'/title/'outputs'
        d.mkdir(parents=True)
        (d/'index.html').write_text('<title>'+title+'</title>',encoding='utf8')
    idx=main.inv.scan(main.DATA,[],lambda *a:None,folder/'projects',folder/'empty')
    assert len(idx['library'])==len(names) and not idx['recordCount']
    lib.finish(idx)
    for p in lib.map.values():
        n=names.index(Path(p['path']).name)
        lib.config['edits'][p['id']]=dict(title=names[n],status=['进行中','已完成','待开发'][n%3],fav=n==0,kind=['网页','游戏','应用'][n%3])
        if not n:
            lib.config['edits'][p['id']]['desc']='把山顶传感器的温度、湿度和风向放进一张每天更新的气象图。'
            p['threads']=[dict(id='00000000-0000-4000-8000-000000000001',role='主会话',title='给气象图添加风向标',archived=False,date=int(time.time()))]
    main.Bridge.rescan=lambda self:None
    w=Window(lib)
    w.setAttribute(Qt.WA_DontShowOnScreen,True)
    w.resize(1440,900)
    w.show()
    def save():
        dest=here.parent/'docs'
        dest.mkdir(exist_ok=True)
        w.grab().scaledToWidth(1440,Qt.SmoothTransformation).save(str(dest/'demo.png'))
        w.close()
    QTimer.singleShot(2400,save)
    app.exec()
