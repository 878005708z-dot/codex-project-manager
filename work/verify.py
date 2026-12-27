"""Windows 实机验收。默认只运行本脚本创建的本地样例。"""
from pathlib import Path
import os,sys,time,json,subprocess,sqlite3,collections,shutil,traceback
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
code=ROOT/'outputs'/'程序'
sys.path.insert(0,str(code))
from PySide6.QtCore import QEventLoop,QTimer
import main
sys.excepthook=sys.__excepthook__
from main import QApplication,Window
from library import Library,launch_file
import history as hist,inventory as inv
def check(label,ok):
    if not ok:raise AssertionError(label)
    print('OK',label,flush=True)
def wait(n):
    loop=QEventLoop()
    QTimer.singleShot(n,loop.quit)
    loop.exec()
def js(s):
    loop=QEventLoop()
    val=[]
    w.browser.page().runJavaScript(s,lambda x:(val.append(x),loop.quit()))
    QTimer.singleShot(4500,loop.quit)
    loop.exec()
    return val[0] if val else None
def until(cond,timeout=7):
    start=time.time()
    while time.time()-start<timeout:
        wait(100)
        if cond():return True
    return False
def click(sel):
    r=js('(()=>{let e=document.querySelector('+json.dumps(sel)+');if(e&&!e.disabled){e.click();return true}return false})()')
    if not r:raise AssertionError('cannot click '+sel)
    wait(180)
def snap(name):
    wait(580)
    w.grab().save(str(HERE/(name+'.png')))
def log_tests(index):
    rec=[t for p in index['library'] for t in p['threads']]+index['unassigned']
    check('会话 ID 去重',len(rec)==len(set(t['id'] for t in rec))==index['recordCount'])
    found=next((p for p in index['library'] if p['threads'] and p['threads'][0]['method']=='log' and p['threads'][0]['id'] in hist.logs()),None)
    if found:
        t=found['threads'][0]
        fp=hist.logs()[t['id']][0]
        if fp.suffix=='.jsonl':
            total=[]
            with fp.open('rb') as f:
                for b in f:
                    if b'"token_count"' not in b[:300]:continue
                    v=json.loads(b).get('payload',{})
                    if v.get('type')=='token_count' and v.get('info'):total.append(v['info']['total_token_usage'])
            x=total[-1]
            check('普通日志末次累计与面板一致',t['usage'][0]==x['total_tokens']==x['input_tokens']+x['output_tokens'])
            print('log',len(total),t['usage'])
    by={r['id']:r['tokens_used'] for r in hist.db_rows(hist.CODEX)[0]}
    verified=[t for t in rec if t['id'] in by and t['method']=='log' and t['id']!=os.environ.get('CODEX_THREAD_ID')]
    print('crosscheck',len(verified),'equal',sum(by[t['id']]==t['usage'][0] for t in verified))
    check('分段累计未重复相加',all(t['usage'][0]+t['deduct']==by[t['id']] for t in rec if t['parts']>1 and t['method'] in ('log','fork') and t['id'] in by))
    check('分支扣减与索引相符',all(t['deduct']>0 and t['usage'][0]+t['deduct']==by[t['id']] for t in rec if t['method']=='fork' and t['id'] in by))
    print('counts',len(index['library']),index['partCount'],index['recordCount'],len(index['unassigned']),collections.Counter(t['method'] for t in rec))
    print('totals',sum(p['usage'][0] or 0 for p in index['library']),sum(p['estimated'] for p in index['library']))
def prepare():
    run=HERE/'qa'/str(int(time.time()*1000))
    data=run/'library'
    data.mkdir(parents=True)
    proj=run/'样例 项目'/'outputs'
    proj.mkdir(parents=True)
    binary=proj/'星港试航.exe'
    src=run/'test.cs'
    src.write_text('using System;using System.IO;class T{static void Main(){File.WriteAllText("launched.ok",Environment.CurrentDirectory);}}',encoding='utf8')
    subprocess.run([str(Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'),'/nologo','/target:winexe','/out:'+str(binary),str(src)],check=True)
    (proj/'uninstall.exe').write_bytes(b'not executable')
    (proj/'start.cmd').write_text('@echo off\r\necho good>script.ok\r\n',encoding='ascii')
    (proj/'main.py').write_text("from pathlib import Path\nPath('python.ok').touch()\n",encoding='utf8')
    (proj/'package.json').write_text('{"name":"codex-fixture","scripts":{"start":"node demo.js"}}',encoding='utf8')
    (proj/'demo.js').write_text("require('fs').writeFileSync('npm.ok','yes')",encoding='utf8')
    (proj/'index.html').write_text('<!DOCTYPE html><html><title>Demo</title><script>throw Error("do not run")</script></html>',encoding='utf8')
    (proj/'README.md').write_text('# 项目验收\n\n本程序用于在隔离测试目录中核对启动和持久化行为。\n',encoding='utf8')
    shutil.copy2(code/'icon.ico',proj/'icon.ico')
    return run,data,proj
def go():
    global w
    run,data,proj=prepare()
    main.DATA=data
    cached=HERE/'cache'/'usage.json'
    if cached.exists():shutil.copy2(cached,data/'usage.json')
    lib=Library(data)
    lib.config['extra']=[str(proj.parent)]
    lib.persist()
    app=QApplication([])
    app.setStyle('Fusion')
    w=Window(lib);w.resize(1440,900)
    w.setAttribute(main.Qt.WA_DontShowOnScreen,True)
    w.setAttribute(main.Qt.WA_ShowWithoutActivating,True)
    w.show()
    print('启动受控测试',flush=True)
    ok=until(lambda: js("!!document.querySelector('.cards')"),45)
    if not ok:
        print('diagnostics',js("JSON.stringify({body:document.body.innerText.slice(0,450), D:!!D,mode:mode,host:!!host,scanning})"),'count',len(lib.map),'busy',w.bridge.busy)
        snap('failed')
    check('便携运行库打开窗口',ok)
    check('扫描未执行样例代码',not list(proj.glob('*.ok')))
    check('无扫描警告',not lib.index['warnings'])
    log_tests(lib.index)
    fixture=next(x for x in lib.map.values() if x['path']==str(proj.parent))
    key=fixture['id']
    check('排除卸载入口',not any('uninstall' in x['file'] for x in fixture['candidates']))
    print('fixture',fixture['autoTitle'],[x['mode'] for x in fixture['candidates']],flush=True)
    wait(700)
    print('home loaded',js("JSON.stringify([document.images.length,[...document.images].filter(e=>e.complete&&!e.naturalWidth).length])"))
    js("navTo('stats')")
    wait(1700)
    print('stats loaded',js("JSON.stringify([...document.querySelectorAll('.rank img')].slice(0,7).map(e=>[e.complete,e.naturalWidth,e.currentSrc.slice(-36)]))"))
    snap('check-stats')
    js("navTo('all');layout='grid';tab='其他';render(true)")
    snap('check-covers')
    print('svg loaded',js("JSON.stringify([...document.querySelectorAll('.cover img')].slice(0,7).map(e=>[e.complete,e.naturalWidth]))"))
    js("navTo('library');search.value='星港试航.exe';search.dispatchEvent(new Event('input'))")
    check('按文件名查找',js("document.querySelectorAll('.card').length")==1)
    click('.card')
    click('.detailTitle [data-a=fav]')
    click('.detailTitle [data-a=edit]')
    js("document.querySelector('[name=title]').value='中文验收项目';document.querySelector('[name=status]').value='已完成';document.querySelector('[name=note]').value='复测 OK';document.querySelector('[name=next]').value='补充文档'")
    click('[data-a=commit]')
    state=Library(data).config['edits'][key]
    check('重载后收藏、状态与备注保留',state['title']=='中文验收项目' and state['fav'] and state['status']=='已完成' and state['note']=='复测 OK')
    click('.launchPanel [data-a=entries]')
    i=next(i for i,x in enumerate(fixture['candidates']) if x['mode']=='exe')
    click('[data-a=use][data-v="'+str(i)+'"]')
    click('.topactions [data-a=launch]')
    check('界面点击启动 EXE 并核对实际工作目录',until(lambda:(proj/'launched.ok').is_file()) and Path((proj/'launched.ok').read_text(encoding='utf8'))==proj)
    click('.topactions [data-a=export]')
    file=next((data/'交接文档').glob('*.md'))
    hand=file.read_text(encoding='utf-8-sig')
    check('交接文档内容核对',all(x in hand for x in ('# 中文验收项目','已完成','复测 OK','补充文档','星港试航.exe',str(proj.parent),'缺少记录')))
    click('#modal [data-a=close]')
    click('#sync')
    check('重扫后指定入口、状态与启动次数保留',until(lambda:not w.bridge.busy and js("project(focus).launches===1 && project(focus).status==='已完成' && project(focus).choice.mode==='exe'"),24))
    for mode,marker in ([] if 'gui' in sys.argv else [('cmd','script.ok'),('py','python.ok'),('start','npm.ok')]):
        x=next((x for x in fixture['candidates'] if x['mode']==mode),None)
        if not x or x['reason']:print('SKIP',mode);continue
        lib.update(key,{'pick':x['key']})
        lib.run(key)
        check('启动 '+mode,until(lambda:(proj/marker).is_file(),8))
    check('可重新读取分类条目',js('project(focus).title')=='中文验收项目')
    js("navTo('star')")
    check('收藏筛选',js("document.querySelectorAll('.card').length")==1)
    click('[data-a=list]')
    check('切换列表',js("!!document.querySelector('.list .listDate')"))
    js("navTo('烂尾')")
    check('空状态页面',js("!!document.querySelector('.blank')"))
    js("navTo('settings')")
    check('显示扫描报告',js("!!document.querySelector('.setup')"))
    check('无 JS 或应用运行错误',not (data/'运行问题.log').exists())
    w.close()
    print('PASS',str(run))
if __name__=='__main__':go()
