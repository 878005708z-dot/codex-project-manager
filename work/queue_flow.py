"""本地响应样例。只在独立 CODEX_HOME 和 127.0.0.1 验证队列消费。"""
import json,os,sys,time,uuid,threading,queue
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
received=[]
class Local(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        self.send_error(404)
    def do_POST(self):
        data=self.rfile.read(int(self.headers['Content-Length']))
        if self.headers.get('Content-Encoding')=='zstd':
            import ctypes
            path=Path(__file__).resolve().parents[1]/'outputs/程序/runtime/libzstd.dll'
            z=ctypes.CDLL(str(path))
            out=ctypes.create_string_buffer(1024*1024*8)
            n=z.ZSTD_decompress(out,len(out),data,len(data))
            assert n>0
            data=out.raw[:n]
        body=json.loads(data)
        users=[r for r in body.get('input',[]) if r.get('role')=='user']
        last='\n'.join(item.get('text','') for item in users[-1].get('content',[])) if users else ''
        received.append(last)
        print('mock response',len(received),'user text chars',len(last),flush=True)
        key='resp_'+uuid.uuid4().hex[:14]
        resp={'id':key,'object':'response','status':'completed','output':[],'usage':{'input_tokens':4,'output_tokens':3,'total_tokens':7}}
        text='LAB_OK_'+str(len(received))
        item={'id':'msg_'+key,'type':'message','role':'assistant','status':'completed','content':[{'type':'output_text','text':text}]}
        events=[dict(type='response.created',response=dict(resp,status='in_progress')),dict(type='response.output_item.added',output_index=0,item=dict(item,content=[],status='in_progress')),dict(type='response.output_text.delta',output_index=0,item_id=item['id'],content_index=0,delta=text),dict(type='response.output_item.done',item=item,output_index=0),dict(type='response.completed',response=dict(resp,output=[item]))]
        content=''.join('event: '+e['type']+'\ndata: '+json.dumps(e)+'\n\n' for e in events).encode()
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(content)));self.end_headers()
        self.wfile.write(content)
def configure(root):
    server=ThreadingHTTPServer(('127.0.0.1',0),Local)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    (root/'config.toml').write_text('model = "gpt-5.4"\nmodel_provider = "lab"\n[model_providers.lab]\nname = "Local Test"\nbase_url = "http://127.0.0.1:'+str(server.server_port)+'/v1"\nwire_api = "responses"\nrequest_max_retries=0\nstream_max_retries=0\n',encoding='utf8')
    return server
if __name__=='__main__':
    from rpcprobe import Probe,root
    service=configure(root)
    print(root,flush=True)
    c=Probe()
    t=c.call('thread/start',{'cwd':str(root),'historyMode':'paginated','ephemeral':False})['thread'];i=t['id']
    c.call('thread/name/set',{'name':'隔离会话','threadId':i});c.close()
    c=Probe()
    if 'archive' in sys.argv:c.call('thread/archive',{'threadId':i})
    if 'loaded' in sys.argv:
        dest=Probe()
        print('already loaded',dest.call('thread/resume',{'threadId':i}).get('thread',{}).get('id'))
    for k in range(3):
        r=c.call('thread/queue/add',{'clientUserMessageId':str(uuid.uuid4()),'threadId':i,'input':[dict(type='text',text='LAB-'+str(k))]})
        print('added',r.get('queuedSubmission',{}).get('id'))
    print('queued',len(c.call('thread/queue/list',{'threadId':i}).get('data',[])),flush=True)
    c.close()
    c=dest if 'loaded' in sys.argv else Probe()
    try:
        r=c.call('thread/resume',{'threadId':i})
        print('resume',r.get('thread',{}).get('id'),flush=True)
        start=time.time();done=0
        while time.time()-start<10 and done<3:
            try:ev=c.q.get(timeout=.3)
            except queue.Empty:continue
            if ev.get('method') in ('turn/completed','turn/started','error'):
                turn=ev['params'].get('turn',{})
                print('event',ev['method'],turn.get('status'),str(turn.get('error') or ev['params'].get('error'))[:160],flush=True)
                if ev['method']=='turn/completed':done+=1
        print('left',len(c.call('thread/queue/list',{'threadId':i}).get('data',[])), 'received',len(received),'ordered',received==['LAB-0','LAB-1','LAB-2'])
    finally:c.close();service.shutdown()
