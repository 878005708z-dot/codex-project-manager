"""通过本机 Codex App Server 的正式消息接口排队，绝不模拟键盘或编辑 Codex 数据库。"""
import json,os,time,threading,subprocess,queue,uuid
from pathlib import Path
from functools import lru_cache
from codex_link import THREAD_ID
from challenge import approve,question_size
import inventory as inv

@lru_cache(maxsize=1)
def locate():
    shell=Path(os.environ['WINDIR'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    try:
        result=subprocess.run([str(shell),'-NoProfile','-NonInteractive','-Command',
            '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; (Get-AppxPackage OpenAI.Codex).InstallLocation'],
            creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=9)
        base=Path(result.stdout.decode('utf-8-sig').strip())
        if base.is_absolute() and (base/'app/resources/codex.exe').is_file():return base/'app/resources/codex.exe'
    except (OSError,subprocess.TimeoutExpired,ValueError):pass
    root=Path(os.environ['LOCALAPPDATA'])/'OpenAI/Codex/bin'
    files=sorted(root.glob('*/codex.exe'),key=lambda p:p.stat().st_mtime,reverse=True)
    if files:return files[0]
    raise ValueError('未找到桌面端自带的 codex.exe，可选择仅打开对话')

class RPC:
    def __init__(self,exe=None,home=None,environment=None):
        self.exe=exe
        self.home=home or inv.HOME
        self.env=dict(os.environ if environment is None else environment)
        self.env.pop('CODEX_THREAD_ID',None)
        self.env.pop('CODEX_INTERNAL_ORIGINATOR_OVERRIDE',None)
        self.incoming=queue.Queue()
        self.num=0
    def __enter__(self):
        self.ps=subprocess.Popen([str(self.exe or locate()),'app-server','--listen','stdio://'],cwd=self.home,
            env=self.env,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        def read():
            try:
                for line in self.ps.stdout:
                    obj=json.loads(line)
                    if 'id' in obj and 'method' not in obj:self.incoming.put(obj)
            except (ValueError,OSError):pass
            finally:self.incoming.put(None)
        threading.Thread(target=read,daemon=True).start()
        try:
            self.call('initialize',{'clientInfo':{'name':'codex_library','version':'2.3.0'},'capabilities':{'experimentalApi':True}})
            self.send({'method':'initialized'})
        except Exception:
            self.close()
            raise
        return self
    def __exit__(self,*a):self.close()
    def close(self):
        try:self.ps.stdin.close()
        except OSError:pass
        try:self.ps.wait(4)
        except subprocess.TimeoutExpired:self.ps.terminate();self.ps.wait(2)
    def send(self,obj):
        self.ps.stdin.write(json.dumps(obj,ensure_ascii=False).encode('utf8')+b'\n')
        self.ps.stdin.flush()
    def call(self,method,params):
        self.num+=1
        self.send(dict(method=method,params=params,id=self.num))
        try:r=self.incoming.get(timeout=22)
        except queue.Empty:raise ValueError('Codex 响应超时，请查看对话与队列，避免重复提交')
        if not r or r.get('id')!=self.num:raise ValueError('Codex 消息服务已断开，请检查会话队列')
        if 'error' in r:
            err=str(r['error'].get('message','')).lower()
            if 'archived' in err:raise ValueError('此对话已归档，请重扫后选择取消归档并发送')
            if 'no rollout' in err or 'not found' in err:raise ValueError('本机无法读取这条会话，请刷新索引')
            raise ValueError('Codex 未接受 '+method+' 请求，请检查桌面端版本和对话状态')
        return r['result']

def new_folder():
    base=inv.BASE/time.strftime('%Y-%m-%d')
    base.mkdir(parents=True,exist_ok=True)
    for n in range(1,10000):
        folder=base/('new-chat' if n==1 else 'new-chat-'+str(n))
        try:folder.mkdir()
        except FileExistsError:continue
        return folder
    raise ValueError('新项目目录名冲突')

def valid(tid):
    if not isinstance(tid,str) or not THREAD_ID.fullmatch(tid):raise ValueError('未取得有效的 Codex 会话编号')
    return tid

def create(folder,server):
    with server() as c:
        t=c.call('thread/start',{'cwd':str(folder),'ephemeral':False,'historyMode':'paginated'})['thread']
        tid=valid(t['id'])
        # 给空白会话命名后，桌面端可以按 ID 找到它。新建和排队分开，避免临时服务执行第一题。
        c.call('thread/name/set',dict(threadId=tid,name='新建项目 · '+time.strftime('%m月%d日 %H:%M:%S')))
    return tid

def enqueue(tid,questions,restore=False,progress=lambda n:None,server=RPC):
    valid(tid)
    approve(questions)
    if restore:
        with server() as c:
            restored=c.call('thread/unarchive',{'threadId':tid})['thread']
            if restored.get('id')!=tid:raise ValueError('取消归档返回的会话不匹配')
    with server() as c:
        t=c.call('thread/read',{'threadId':tid,'includeTurns':False})['thread']
        if t['id']!=tid:raise ValueError('Codex 返回的会话不匹配')
        pending=c.call('thread/queue/list',dict(threadId=tid,limit=100))['data']
        if any(question_size(part.get('text')) for item in pending for part in item['input']):
            raise ValueError('这条对话仍有指纹题等待处理，本次未重复发送')
        keys=[]
        for k,text in enumerate(questions):
            nonce=str(uuid.uuid4())
            entry=c.call('thread/queue/add',dict(threadId=tid,clientUserMessageId=nonce,input=[dict(type='text',text=text)]))['queuedSubmission']
            if entry['clientUserMessageId']!=nonce or entry['id'] in keys or entry['input'][0].get('text')!=text:
                raise ValueError('队列回执不一致，请先查看原会话的消息队列')
            keys.append(entry['id'])
            progress(k+1)
        return keys
