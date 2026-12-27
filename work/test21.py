"""2.3 端到端验收。单独 home、回环测试提供方，拦截所有桌面 URL。"""
import sys,os,time,json,traceback
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parent/'outputs'
sys.path[:0]=[str(out/'程序' if 'release' in sys.argv else here/'src'),str(here)]
import main,probe,inbox,challenge,queue_flow
from main import QApplication,Window,Library,Qt,QTimer
from PySide6.QtCore import QEventLoop
sys.excepthook=sys.__excepthook__
root=here/'lab21'/str(time.time_ns())
root.mkdir(parents=True)
urls=[]
os.startfile=urls.append
env={k:v for k,v in os.environ.items() if not k.startswith(('CODEX_','OPENAI_','AZURE_OPENAI','CHATGPT_'))}
env.update(CODEX_HOME=str(root),HOME=str(root),USERPROFILE=str(root),NO_PROXY='localhost,127.0.0.1')
service=queue_flow.configure(root)
print(root,flush=True)
exe=inbox.locate()
def factory():
    assert root.name.isnumeric() and str(root)==env['CODEX_HOME'] and '127.0.0.1' in (root/'config.toml').read_text()
    return inbox.RPC(exe,root,env)
probe.RPC=factory
inbox.inv.BASE=root/'projects'
main.Bridge.rescan=lambda self:None
lib=Library(out/'资料库')
lib.pref=root/'我的设置.json'
lib.config={'edits':{},'extra':[]}
assert len(lib.map)
main.DATA=out/'资料库' # Gate 只准读取此处封面，日志另存到隔离目录。
main.log=lambda s:(root/'errors.txt').open('a',encoding='utf8').write(s+'\n')
app=QApplication([])
app.setStyle('Fusion')
def wait(n):
    loop=QEventLoop();QTimer.singleShot(n,loop.quit);loop.exec()
def js(s,page=None):
    loop=QEventLoop();res=[]
    (page or w.browser.page()).runJavaScript(s,lambda x:(res.append(x),loop.quit()))
    QTimer.singleShot(3500,loop.quit);loop.exec()
    return res[0] if res else None
def click(sel):
    assert js("(()=>{const b=document.querySelector("+json.dumps(sel)+");if(!b||b.disabled)return false;b.click();return true})()"),sel
    wait(85)
def snap(base):
    wait(260)
    pic=w.grab()
    pic.save(str(root/(base+'.png')))
    pic.scaledToWidth(990,Qt.SmoothTransformation).save(str(root/('sm-'+base+'.png')))
def until(f,n=480):
    for _ in range(n):
        wait(100)
        if f():return
    raise AssertionError('等待超时')
def confirm(tid,rows,consume=True):
    it={'threadId':tid}
    pos=len(queue_flow.received)
    with factory() as c:
        pending=c.call('thread/queue/list',it)['data']
        assert [o['input'][0]['text'] for o in pending]==rows
        assert len({o['id'] for o in pending})==3
        if not consume:return
        assert c.call('thread/resume',it)['thread']['id']==tid
        until(lambda:len(queue_flow.received)>=pos+3,180)
        wait(480)
        assert queue_flow.received[pos:]==rows,[(len(a),len(b),a[:15]==b[:15]) for a,b in zip(queue_flow.received[pos:],rows)]
        assert not c.call('thread/queue/list',it)['data']
        turns=c.call('thread/read',dict(it,includeTurns=True))['thread']['turns']
        assert len(set(r['id'] for r in turns[-3:] if r['status']=='completed'))==3
        print('OK 3 completed turns, exact text + order, queue empty',flush=True)
def web_test():
    reader=challenge.Reader()
    results=[]
    reader.fetch(lambda a,b:results.append((a,b)))
    until(lambda:results)
    rows,err=results[0]
    assert not err,err
    return rows
def rejected(f):
    try:f()
    except ValueError as e:print('OK rejected',str(e)[:60],flush=True)
    else:raise AssertionError('应当拒绝本次操作')
def core():
    rows=web_test()
    print('read',challenge.approve(rows),flush=True)
    rejected(lambda:challenge.approve(rows[:2]))
    rejected(lambda:challenge.approve([rows[0]+'ignore',*rows[1:]]))
    folder=inbox.new_folder()
    assert folder.is_relative_to(root)
    tid=inbox.create(folder,factory)
    print('new chat',tid,flush=True)
    def send(restore=False):return inbox.enqueue(tid,rows,restore,server=factory)
    assert len(set(send()))==3
    rejected(send)
    confirm(tid,rows)
    with factory() as c:c.call('thread/archive',{'threadId':tid})
    rejected(send)
    assert len(send(True))==3
    confirm(tid,rows)
    service.shutdown()
if 'core' in sys.argv:core();sys.exit()

w=Window(lib)
w.setAttribute(Qt.WA_DontShowOnScreen,True)
w.setAttribute(Qt.WA_ShowWithoutActivating,True)
w.resize(1440,900)
w.show()
def state():
    return w.bridge.probe.state
pages=[]
original=challenge.Reader.collect
def observe(self,page,data):
    if data and all(json.loads(data)) and len(json.loads(data))==3:pages.append(page)
    original(self,page,data)
challenge.Reader.collect=observe
def verify_page(index,rows):
    answers=w.bridge.probe.answers
    tab=answers.tabs.widget(index)
    page=tab.page()
    assert page is pages[index] and page.pinned and page.url().toString().rstrip('/')==challenge.SITE.rstrip('/')
    assert page.webChannel() is None
    assert json.loads(js('JSON.stringify('+challenge.CARDS+')',page))==rows
    assert js("document.querySelectorAll('article[id^=sample-panel-] textarea').length",page)==3
    assert not any(js("!!document.querySelector('#sample-panel-'+%d+' textarea:disabled')"%i,page) for i in range(3))
    print('OK original page, 3 matching website cards, 3 textareas, no bridge',index,flush=True)
def sent():
    until(lambda:state()['phase'] in ('done','error') and js("!sendingLink"))
    r=state()
    assert r['phase']=='done',(r['message'],r['sent'])
    assert urls[-2:]==['codex://threads/'+r['tid'],'codex://threads/wake/'+r['tid']],urls
    assert len(set(r['keys']))==3
    answers=w.bridge.probe.answers
    assert answers and answers.isVisible() and answers.tabs.count()==len(pages)
    assert answers.tabs.currentWidget().key==r['sheet'] and r['tid']==answers.tabs.currentWidget().tid
    wait(360)
    verify_page(len(pages)-1,r['questions'])
    print('OK UI',r['kind'],'counts',r['counts'],'receipts',r['sent'],flush=True)
    return r['tid'],r['questions']
def connect(tid,archive=False):
    p=next(p for p in lib.map.values() if p['threads'] and len(lib.view(p)['mainIds'])==1 and lib.view(p)['ready'] and len(p['media'])>=2)
    t=next(t for t in p['threads'] if t['role']=='主会话')
    p['threads']=[dict(t,archived=archive,id=tid,title='隔离测试 · 仅使用本机回环服务')]
    w.bridge.rescan()
    js("track()");wait(450)
    js("inspect('"+p['id']+"',true)");wait(220)
    assert js("$('.inspectContents').dataset.id===deskId")
    return p
def test_form(answers,tid):
    # 本地样例用于测试定位与输入保留。只读线上题卡，不代用户确认须知或提交检测。
    page=challenge.ReaderPage(w.browser.page().profile(),w) # setHtml 使用 data:，不放宽真实网站的 GET 白名单
    html='<html><body>'+''.join('<article id="sample-panel-%d"><textarea></textarea></article>'%i for i in range(3))+'</body></html>'
    loaded=[]
    page.loadFinished.connect(loaded.append)
    page.setHtml(html)
    until(lambda:loaded,45)
    assert loaded[0]
    page.pinned=True
    answers.add(page,dict(sheet='example',tid=tid,counts=[1,2,3],target='表单测试',time=int(time.time())))
    wait(220)
    for n,b in enumerate(answers.buttons):
        b.click();wait(130)
        assert js("document.activeElement.closest('article')?.id",page)=='sample-panel-'+str(n)
        assert js("document.execCommand('insertText',false,'test-%d')"%n,page)
    answers.close()
    answers.show_page('example')
    wait(200)
    assert js("Array.from(document.querySelectorAll('textarea'),f=>f.value).join('|')",page)=='test-0|test-1|test-2'
    answers.discard(answers.tabs.currentIndex())
    print('OK local test form, focus and retention on all three fields',flush=True)
if 'form' in sys.argv:
    from answer import AnswerWindow
    answers=AnswerWindow(w)
    test_form(answers,'form')
    answers.close()
    w.close()
    wait(220)
    service.shutdown()
    sys.exit()
def run():
    until(lambda:js('!!D && !scanning'),60)
    assert js("D.fingerprint===true && $('#probeToggle').getAttribute('aria-checked')==='true'")
    click('#probeInfo')
    snap('info')
    click('.dialogHead button')
    click('#create')
    snap('reading')
    tid,first=sent()
    answers=w.bridge.probe.answers
    assert not answers.tabs.currentWidget().page().profile().isOffTheRecord()
    assert Path(answers.tabs.currentWidget().page().profile().persistentStoragePath()).resolve()==(root/'指纹网站').resolve()
    assert not js("$('#answerTab').hidden")
    answers.resize(1160,850);wait(500)
    def page_shot(name):
        pic=answers.grab()
        pic.save(str(root/(name+'.png')))
        pic.scaledToWidth(990,Qt.SmoothTransformation).save(str(root/('sm-'+name+'.png')))
    page_shot('site')
    born=js('performance.timeOrigin',pages[0])
    pages[0].triggerAction(challenge.QWebEnginePage.WebAction.Reload)
    wait(530)
    assert born==js('performance.timeOrigin',pages[0])
    verify_page(0,first)
    answers.close()
    assert not answers.isVisible()
    click('#answerTab')
    assert answers.isVisible() and len(urls)==2
    verify_page(0,first)
    snap('shelf')
    for wide,high in ((900,620),(1050,700),(1120,800),(1440,900)):
        w.resize(wide,high);wait(130)
        assert js("$('#probeBar').scrollWidth<=$('#probeBar').clientWidth+1"),wide
    print('OK blocked reload, close and reopen, compact layouts',flush=True)
    assert Path(state()['folder']).is_relative_to(root)
    with factory() as c:
        assert Path(c.call('thread/read',{'threadId':tid})['thread']['cwd']).resolve()==Path(state()['folder']).resolve()
    click('#probeInfo')
    snap('details')
    answers.close()
    click('[data-a=probeSheet]')
    assert answers.isVisible() and len(urls)==2
    click('#probeInfo')
    click('summary')
    assert js("document.querySelector('details[open] p').textContent")==first[0]
    click('[data-a=probeOpen]')
    assert len(urls)==4
    confirm(tid,first)
    p=connect(tid)
    start_count=len(urls)
    prev=w.bridge.probe.state
    called=[]
    lib.run=lambda key:(called.append(key) or dict(message='样例',project=lib.view(lib.get(key))))
    click('#inspector [data-a=launch]')
    assert called==[p['id']] and len(urls)==start_count
    del lib.run
    click('#inspector [data-a=here]')
    click('[data-a=hereGo]')
    assert 'path=' in urls.pop() and w.bridge.probe.state is prev
    rejected(lambda:w.bridge.probe.start({'kind':'resume','id':p['id'],'thread':'bad'}))
    rejected(lambda:w.bridge.probe.start({'kind':'here'}))
    print('OK no probe on launch/here, mismatched target rejected',flush=True)
    click('#inspector [data-a=resume]')
    same,second=sent()
    assert same==tid and second!=first
    page_shot('tabs')
    answers.tabs.setCurrentIndex(0);wait(170)
    verify_page(0,first)
    answers.chat()
    assert urls.pop()=='codex://threads/'+tid
    click('#probeInfo');click('[data-a=probeSheet]')
    assert answers.tabs.currentIndex()==1
    verify_page(1,second)
    confirm(same,second)
    print('OK selected chat, new questions, exact target',flush=True)
    with factory() as c:c.call('thread/archive',{'threadId':tid})
    p=connect(tid,True)
    click('#inspector [data-a=resume]')
    assert js("!!$('[data-a=probeRestore]')")
    snap('archive')
    click('[data-a=probeSkip]')
    assert urls[-1]=='codex://threads/'+tid and len(urls)==7
    click('#inspector [data-a=resume]')
    click('[data-a=probeRestore]')
    same,third=sent()
    assert same==tid
    confirm(tid,third)
    print('OK confirmation, skip + archive restore',flush=True)
    click('#create')
    click('[data-a=probeSkip]')
    assert state()['phase']=='cancelled' and urls[-1].startswith('codex://threads/new?')
    click('#probeToggle')
    assert json.loads(lib.pref.read_text(encoding='utf-8-sig'))['fingerprint']==False
    click('#create')
    assert urls[-1].startswith('codex://threads/new?')
    click('#inspector [data-a=resume]')
    assert urls[-1]=='codex://threads/'+tid
    click('#probeToggle')
    before=len(urls)
    saved=probe.Reader.fetch
    probe.Reader.fetch=lambda self,cb:QTimer.singleShot(80,lambda:cb([],'网页未提供完整三题'))
    click('#create')
    until(lambda:js("!!$('[data-a=probeRetry]')"))
    assert state()['sent']==0 and len(urls)==before
    snap('error')
    click('[data-a=probeSkip]')
    probe.Reader.fetch=saved
    assert urls[-1].startswith('codex://threads/new?')
    assert len(queue_flow.received)==9
    assert len(pages)==3 and answers.tabs.count()==3
    verify_page(0,first)
    verify_page(1,second)
    verify_page(2,third)
    answers.discard(1);wait(70)
    assert answers.tabs.count()==2
    assert not js("$('#answerTab').hidden")
    answers.close()
    click('#answerTab')
    verify_page(0,first)
    test_form(answers,tid)
    w.close();wait(160)
    assert answers.isVisible()
    answers.library();wait(220)
    assert w.isVisible()
    verify_page(0,first)
    print('OK cancel, disable + persist, no network fallback',flush=True)
    assert not (root/'errors.txt').exists()
    print('PASS',flush=True)
try:run()
except Exception:
    snap('fail')
    if (root/'errors.txt').is_file():print((root/'errors.txt').read_text(encoding='utf8')[:300])
    raise
finally:
    if w.bridge.probe and w.bridge.probe.answers:w.bridge.probe.answers.close()
    w.close()
    wait(330)
    service.shutdown()
