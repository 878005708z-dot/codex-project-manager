import os,sys,time,subprocess,json,uuid,threading,queue
from pathlib import Path
root=Path(__file__).parent.resolve()/'lab21'/str(time.time_ns())
root.mkdir(parents=True)
env={k:v for k,v in os.environ.items() if not k.startswith(('CODEX_','OPENAI_','AZURE_OPENAI','CHATGPT_'))}
env.update(CODEX_HOME=str(root),HOME=str(root),USERPROFILE=str(root))
(root/'config.toml').write_text('model = "gpt-5.4"\nmodel_provider = "lab"\n[model_providers.lab]\nname = "Local Test"\nbase_url = "http://127.0.0.1:1/v1"\nwire_api = "responses"\n',encoding='utf8')
class Probe:
 def __init__(self):
    self.p=subprocess.Popen([sys.argv[1],'app-server','--listen','stdio://'],cwd=root,env=env,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(root/'error.txt').open('ab'))
    self.n=0
    self.q=queue.Queue()
    def read():
        for line in self.p.stdout:self.q.put(json.loads(line))
    threading.Thread(target=read,daemon=True).start()
    self.call('initialize',{'clientInfo':{'name':'codex_library','version':'2.1.0'},'capabilities':{'experimentalApi':True}})
    self.send({'method':'initialized'})
 def send(self,j):
    self.p.stdin.write(json.dumps(j).encode()+b'\n');self.p.stdin.flush()
 def call(self,method,params):
    self.n+=1
    self.send(dict(method=method,id=self.n,params=params))
    while True:
        j=self.q.get(timeout=12)
        if j.get('id')==self.n:
            if 'error' in j:print('ERROR',method,str(j['error'])[:250]);return {}
            return j['result']
 def close(self):
    self.p.stdin.close()
    try:self.p.wait(4)
    except subprocess.TimeoutExpired:self.p.terminate()
if __name__=='__main__':
 print(root,flush=True)
 c=Probe()
 try:
    r=c.call('thread/start',{'cwd':str(root),'historyMode':'paginated','ephemeral':False})
    t=r['thread'];i=t['id']
    print('thread',i,t.get('path'),t['source'],t['historyMode'],t['status'],flush=True)
    print('named',c.call('thread/name/set',{'name':'新建项目 · 隔离测试','threadId':i}))
    time.sleep(.35)
    c.close(); c=Probe()
    print('before',c.call('thread/read',{'threadId':i}).get('thread',{}).get('id'))
    for k in range(3):
        r=c.call('thread/queue/add',{'clientUserMessageId':str(uuid.uuid4()),'threadId':i,'input':[dict(type='text',text='LAB-'+str(k))]})
        print('added',r.get('queuedSubmission',{}).get('id'))
    print('initial',len(c.call('thread/queue/list',{'threadId':i}).get('data',[])))
 finally:c.close()
 c=Probe()
 try:
    t=c.call('thread/read',{'threadId':i}).get('thread',{})
    print('durable',t.get('id'),t.get('path'),t.get('model'))
    print('pending',[x['input'][0]['text'] for x in c.call('thread/queue/list',{'threadId':i}).get('data',[])])
 finally:c.close()
