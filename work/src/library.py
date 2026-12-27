"""本机资料库，用户修改与扫描结果分开持久化。"""
import json
import os
import re
import sys
import time
import shutil
import threading
import subprocess
import webbrowser
import urllib.parse
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import inventory as inv
from organize import suggest
from codex_link import mains
from history import readjson,savejson,redact,local,norm
from artwork import picture

def date(n):
    return time.strftime('%Y-%m-%d %H:%M',time.localtime(n)) if n else '未记录'
def amount(n):
    return f'{n:,}' if n is not None else '缺少记录'
def line(t):
    return str(t).replace('\r',' ').replace('\n',' ').replace('<','&lt;').replace('>','&gt;').replace('|','｜').replace('![','! [').replace('](','] (')
def note(d):
    return '\n'.join('> '+line(s) for s in d.splitlines())

class LocalSite(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def list_directory(self,path):self.send_error(403);return None
    def send_head(self):
        path=Path(self.translate_path(self.path))
        root=Path(self.directory)
        try:
            rel=path.resolve().relative_to(root.resolve())
            if any(part.startswith('.') or part.lower() in ('node_modules','.git','data-private') for part in rel.parts):raise ValueError
            if path.is_dir() and (path/'index.html').is_symlink():raise ValueError
        except (ValueError,OSError,RuntimeError):
            self.send_error(403)
            return None
        return super().send_head()

def launch_file(file,mode,sites):
    p=Path(file)
    if not inv.allowed_file(p):raise ValueError('入口不可用，请重新扫描或指定新入口')
    cwd=str(p.parent)
    if mode in ('html','htm'):
        txt=inv.read_head(p,256000)
        if p.parent.name.lower() in ('build','dist') or (re.search(r'<script[^>]+type=["\']module["\']',txt,re.I) and re.search(r'<script[^>]+src=["\'](?:\.?/|[a-zA-Z0-9_-]+/)',txt,re.I)):
            if cwd not in sites:
                s=ThreadingHTTPServer(('127.0.0.1',0),partial(LocalSite,directory=cwd))
                threading.Thread(target=s.serve_forever,daemon=True).start()
                sites[cwd]=s
            os.startfile('http://127.0.0.1:'+str(sites[cwd].server_port)+'/'+urllib.parse.quote(p.name))
            return '浏览器已接收本地预览地址，使用期间请保留项目库窗口'
        os.startfile(str(p),cwd=cwd)
    elif mode in ('cmd','bat','lnk'):
        os.startfile(str(p),cwd=cwd)
    else:
        exe=inv.external
        if mode=='exe':args=[str(p)]
        elif mode=='pyw':args=[exe('pythonw.exe'),'-B',str(p)]
        elif mode=='py':args=[exe('python.exe'),'-B',str(p)]
        elif mode=='jar':args=[exe('java.exe'),'-jar',str(p)]
        elif mode=='ps1':args=[exe('powershell.exe'),'-NoProfile','-File',str(p)]
        elif mode in ('start','dev','preview') and p.name.lower()=='package.json':
            tool=exe('npm.cmd')
            if not tool:raise ValueError('未找到 npm')
            args=[os.environ.get('COMSPEC',r'C:\Windows\System32\cmd.exe'),'/d','/c',tool,'run',mode]
        else:raise ValueError('不支持的启动方式')
        if not args[0]:raise ValueError('所需运行环境已不可用，请重新扫描')
        env=dict(os.environ)
        for k in list(env):
            if k.startswith(('QTWEBENGINE_','QT_PLUGIN_PATH','QML2_IMPORT_PATH')):env.pop(k)
        subprocess.Popen(args,cwd=cwd,env=env,creationflags=0 if mode in ('exe','pyw') else subprocess.CREATE_NEW_CONSOLE)
    return '已发送启动请求 · '+p.name

class Library:
    def __init__(self,data=inv.DATA):
        self.data=Path(data).absolute()
        self.data.mkdir(parents=True,exist_ok=True)
        self.pref=self.data/'我的设置.json'
        self.config=readjson(self.pref,{'extra':[],'edits':{}})
        self.index=readjson(self.data/'项目索引.json',{})
        self.map={x['id']:x for x in self.index.get('library',[])}
        self.sites={}
        self.suggestions=suggest(self.map.values())
        self.undo_stack=[]
    def persist(self):
        savejson(self.pref,self.config)
    def get(self,key):
        if key not in self.map:raise ValueError('项目不存在，请刷新项目库')
        return self.map[key]
    def finish(self,idx):
        if not idx['library'] and idx['warnings'] and self.map:raise ValueError('没有读到项目，已保留上次索引')
        savejson(self.data/'项目索引.json',idx)
        self.index=idx
        self.map={x['id']:x for x in idx['library']}
        self.suggestions=suggest(self.map.values())
    def view(self,p):
        edit=self.config['edits'].get(p['id'],{})
        media=list(p['media'])
        if edit.get('customArt') and (self.data/'封面'/edit['customArt']['large']).is_file():
            media.insert(0,edit['customArt'])
        if edit.get('cover'):
            media.sort(key=lambda x:x['large']!=edit['cover'])
        options=list(p['candidates'])
        if edit.get('custom'):
            opt=edit['custom']
            if inv.allowed_file(Path(p['path'])/opt['file']):
                options=[opt]+[x for x in options if x['key']!=opt['key']]
        choice,reason=inv.choose(options,edit.get('pick'))
        if not p['present'] and not (choice and choice.get('custom')):choice=None;reason='项目目录不可用'
        return dict(p,title=edit.get('title') or p['autoTitle'],desc=edit.get('desc') or p['autoDesc'],descType='手动填写' if edit.get('desc') else p['source'],
            customTitle=edit.get('title',''),customDesc=edit.get('desc',''),autoKind=p['kind'],kind=edit.get('kind') or p['kind'],status=edit.get('status','未标记'),note=edit.get('note',''),next=edit.get('next',''),fav=bool(edit.get('fav')),pick=edit.get('pick',''),
            mainIds=[t['id'] for t in mains(p)],lastChat=edit.get('lastChat',0),lastChatId=edit.get('lastChatId',''),
            lastLaunch=edit.get('lastLaunch',0),launches=edit.get('launches',0),media=media,candidates=options,choice=choice,reason=reason,ready=bool(choice and not reason))
    def snapshot(self):
        return dict(self.index,library=[self.view(x) for x in self.map.values()],mediaURL=(self.data/'封面').as_uri()+'/',extra=self.config['extra'],storage=str(self.data),
            groups=self.config.get('collections',[])+self.suggestions,canUndo=bool(self.undo_stack),
            fingerprint=self.config.get('fingerprint',True),layout=self.config.get('layout','desk'))
    def update(self,key,values):
        p=self.get(key)
        e=self.config['edits'].setdefault(key,{})
        for name,length in [('title',80),('desc',700),('note',6000),('next',2500)]:
            if name in values:e[name]=str(values[name]).strip()[:length]
        for name,allowed in [('status',inv.STATES),('kind',inv.KINDS+['']),('cover',[x['large'] for x in self.view(p)['media']]+['']),('pick',[x['key'] for x in self.view(p)['candidates']]+[''])]:
            if name in values and values[name] in allowed:e[name]=values[name]
        if 'fav' in values:e['fav']=bool(values['fav'])
        if values.get('resetArt'):e.pop('customArt',None);e.pop('cover',None)
        if values.get('resetEntry'):e.pop('custom',None);e.pop('pick',None)
        self.persist()
        return self.view(p)
    def custom(self,key,path,art=False):
        p=self.get(key)
        edit=self.config['edits'].setdefault(key,{})
        if not inv.allowed_file(path):raise ValueError('请选择本机的普通文件')
        root=Path(p['path'])
        if art:
            img=picture(self.data,root,path,manual=True)
            if not img:raise ValueError('图片尺寸过大或无法识别')
            edit.update(customArt=img,cover=img['large'])
        else:
            mode=next(inv.modes(path,True),None)
            if not mode:raise ValueError('没有找到可用入口。package.json 需要 start、dev 或 preview 脚本')
            x=inv.candidate(path,root,*mode,999,custom=True)
            edit.update(custom=x,pick=x['key'])
        self.persist()
        return self.view(p)
    def run(self,key):
        p=self.view(self.get(key))
        if not p['ready']:raise ValueError(p['reason'])
        c=p['choice']
        f=Path(p['path'])/c['file']
        if not c.get('custom') and not inv.allowed_file(f,Path(p['path'])):raise ValueError('启动文件已移动，请重新扫描')
        msg=launch_file(f,c['mode'],self.sites)
        e=self.config['edits'].setdefault(key,{})
        e.update(lastLaunch=int(time.time()),launches=p['launches']+1)
        self.persist()
        return dict(project=self.view(self.get(key)),message=msg)
    def open_item(self,key,file,reveal=False):
        p=self.get(key)
        root=Path(p['path'])
        if not file:
            if not root.is_dir() or not local(root):raise ValueError('找不到原工作目录')
            os.startfile(str(root))
            return
        item=next((i for i in p['items'] if i['file']==file),None)
        path=root/file
        if not item or not inv.allowed_file(path,root):raise ValueError('未找到文件，请重新扫描')
        if reveal or not item['view']:
            subprocess.Popen([str(Path(os.environ['WINDIR'])/'explorer.exe'),'/select,',str(path)])
        elif path.suffix.lower() in inv.SAFE_OPEN:os.startfile(str(path))
    def export(self,key):
        p=self.view(self.get(key))
        folder=self.data/'交接文档'
        folder.mkdir(exist_ok=True,parents=True)
        name=re.sub(r'[\x00-\x1f<>:"/\\|?*]','_',p['title'])[:50].strip('. ') or '项目'
        path=folder/(name+' · '+time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000).zfill(6)+'.md')
        path.write_text(handoff(p,self.index.get('last')),encoding='utf-8-sig')
        return str(path)

def documented_result(p):
    """只在导出时查找与当前成果同名的最终回复。"""
    import sqlite3
    names={Path(x['file']).name.lower() for x in p['items'] if len(Path(x['file']).stem)>2 and Path(x['file']).stem.lower() not in ('readme','main','index','app','使用说明','说明','交接文档')}
    if not names:return ''
    path=inv.CODEX/'thread_history_1.sqlite'
    if not path.is_file():return ''
    try:
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)
        try:
            for t in [r for r in p['threads'] if r['role']=='主会话'][:3]:
                query="""select i.item_json from thread_turns t join thread_items i
                    on t.thread_id=i.thread_id and t.turn_id=i.turn_id and t.final_agent_item_id=i.item_id
                    where t.thread_id=? and t.status='completed' and i.item_type='agentMessage'
                    order by t.rollout_ordinal desc limit 12"""
                for raw, in db.execute(query,(t['id'],)):
                    body=json.loads(raw).get('text','')
                    if not any(n in urllib.parse.unquote(body).lower() for n in names):continue
                    body=re.sub(r'(?m)^(?:::|📊|!\[).*$', '',body)
                    body=re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',body)
                    body=re.sub(r'\*\*|#{1,5}\s*','',body)
                    body='\n'.join(s for s in body.splitlines() if not re.search('(?i)口令|密码|密钥|秘钥|api.key|password|secret|凭据|私钥|://',s))
                    return inv.excerpt(body,520)
        finally:db.close()
    except (sqlite3.Error,OSError,ValueError,AttributeError):pass
    return ''

def handoff(p,scanned):
    tick=chr(96)
    code=lambda s:tick+str(s).replace(tick,'ˋ')+tick
    lines=['# '+line(p['title'])+' · 项目交接','',f"生成于 {date(time.time())}　｜　扫描于 {date(scanned)}", '',
        '## 项目概况','',f"- 类型　{p['kind']}",f"- 状态　{p['status']}","- 目录　"+code(p['path']),'- 简介来源　'+p['descType'],'',note(p['desc']),'']
    add=lines.append
    goals=list(dict.fromkeys(t['goal'] for t in p['threads'] if t.get('goal') and t['goal']!=p['desc']))
    if goals:
        add('### 原始需求摘录');add('')
        for goal in goals[:3]:add(note(goal));add('')
    result=documented_result(p)
    if result:
        add('### 与成果文件匹配的历史回复摘录');add('');add(note(result));add('')
    add('## 启动与复现');add('')
    if p['choice']:
        c=p['choice']
        add('- 入口　'+code(c['file']))
        add('- 方式　'+line(c['kind'])+'，工作目录为入口所在文件夹。')
        if p['reason']:add('- 当前限制　'+line(p['reason']))
        if p['lastLaunch']:add('- 最近一次发起启动　'+date(p['lastLaunch'])+'，未自动判定运行结果。')
        else:add('- 尚未通过项目库启动验证。')
    else:add(line(p['reason'])+'。可先在项目库中查看文件或指定入口。')
    if p['warnings']:add('- 扫描说明　'+line(' / '.join(p['warnings'])))
    add('');add('## 主要成果');add('')
    if not p['items']:add('本次扫描未找到可列出的交付文件。')
    for x in p['items'][:35]:
        add('- '+code(x['file'])+'　'+format(x['size'],',')+' 字节　'+date(x['date']))
    if p['count']>35:add(f"\n另有 {p['count']-35} 个文件，请在原目录查看。")
    add('');add('## 当前进度与下一步');add('')
    add(note(p['note']) if p['note'] else '暂无手动进度备注。')
    add('')
    if p['next']:add(note(p['next']))
    else:
        add('### 根据当前记录建议');add('')
        if not p['present']:add('- 确认原目录的位置。')
        elif p['ready'] and not p['lastLaunch']:add('- 在本机确认入口与依赖，启动后检查主要操作。')
        elif p['items']:add('- 先核对主要成果的版本，再根据需求决定是否继续修改。')
        else:add('- 从下列会话恢复上下文，确认交付文件是否保存在其他位置。')
        if p['status']=='未标记':add('- 确认项目进度并更新状态。')
    add('');add('## 用量与会话');add('')
    for k,n in zip(['可核实 Tokens','输入','其中缓存输入','输出'],p['usage']):add('- '+k+'　'+amount(n))
    if p['estimated']:add('- 另有估算　'+amount(p['estimated'])+'，未计入上方总量。')
    add('- 缺少可核实用量的记录　'+str(p['missing'])+' 条（不含估算）。')
    add('');add('同一会话只取一次累计值，能核实的分支继承量已扣除。缓存输入包含在输入中。统计只反映本机记录。');add('')
    labels={'log':'日志','fork':'扣除继承量','reset':'累计重置','index':'索引','estimated':'估算','uncertain':'归属待核对','missing':'缺失'}
    if not p['threads']:add('未找到关联会话。')
    for t in p['threads']:
        add('- '+date(t['date'])+'　'+line(t['title'] or t['role'])+'　'+code(t['id'])+'　'+labels[t['method']]+' '+amount(t['usage'][0]))
    return '\n'.join(lines)+'\n'
