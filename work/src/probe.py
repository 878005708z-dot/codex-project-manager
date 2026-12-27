"""单次取题与队列提交。界面只选择目标，不能指定网址或构造消息正文。"""
import os,time,threading,uuid
from PySide6.QtCore import QObject,Signal,Slot
from challenge import Reader,approve
from codex_link import mains,dispatch
from inbox import RPC,locate,create,new_folder,enqueue,valid
from answer import AnswerWindow

class Probe(QObject):
    replied=Signal(object)
    progress=Signal(int)
    def __init__(self,parent,lib):
        super().__init__(parent)
        self.lib=lib
        self.reader=Reader(self,lib.pref.parent/'指纹网站')
        self.answers=None
        self.state={'phase':'idle'}
        self.replied.connect(self.finished)
        self.progress.connect(self.record)
    @property
    def busy(self):
        return self.state['phase'] in ('reading','sending')
    def start(self,v):
        if self.busy:raise ValueError('当前三题正在处理')
        if not self.lib.config.get('fingerprint',True):raise ValueError('指纹三题已关闭')
        kind=v.get('kind')
        key=tid=None
        restore=False
        target='新建项目'
        if kind=='resume':
            key=v.get('id')
            p=self.lib.get(key)
            tid=v.get('thread')
            t=next((x for x in mains(p) if x['id']==tid),None)
            if not t:raise ValueError('请重新选择项目中的主对话')
            if t['archived']:
                if v.get('restore') is not True:raise ValueError('已归档，请确认是否取消归档再发送')
                restore=True
            target=t.get('title') or self.lib.view(p)['title']
        elif kind!='new':raise ValueError('该操作不会发送指纹题')
        self.state=dict(phase='reading',kind=kind,key=key,target=target,tid=tid,restore=restore,
                        sent=0,counts=[],questions=[],time=int(time.time()),message='')
        self.reader.fetch(self.loaded)
        return self.state
    def cancel(self):
        if self.state['phase']!='reading':return False
        self.reader.stop()
        self.state.update(phase='cancelled',message='已取消取题')
        return True
    def loaded(self,rows,error):
        if self.state['phase']!='reading':return
        if error:
            self.state.update(phase='error',message=error,canRetry=True)
            return
        self.state.update(phase='sending',counts=approve(rows),questions=rows)
        tid,restore=self.state['tid'],self.state['restore']
        def job(tid):
            result={}
            try:
                locate()
                if not tid:
                    folder=new_folder()
                    result['folder']=str(folder)
                    tid=create(folder,RPC)
                result['keys']=enqueue(tid,rows,restore,self.progress.emit,RPC)
            except (ValueError,OSError) as exc:result['message']=str(exc)[:230]
            except Exception:result['message']='Codex 返回的数据有变化，请检查该对话的消息队列'
            result['tid']=tid
            self.replied.emit(result)
        threading.Thread(target=job,args=(tid,),daemon=True).start()
    @Slot(int)
    def record(self,n):self.state['sent']=n
    @Slot(object)
    def finished(self,result):
        s=self.state
        s.update(result)
        if 'keys' in s:s['sent']=len(s['keys'])
        s['phase']='done' if s['sent']==3 and not s['message'] else 'error'
        if s['sent']:
            # 先显示本次取题的原页面，再把焦点交给 Codex。每轮都有独立标签。
            s['sheet']=uuid.uuid4().hex
            try:
                if self.answers is None:self.answers=AnswerWindow(self.parent().win)
                self.answers.add(self.reader.take_page(),s)
            except Exception:
                import traceback
                with (self.lib.pref.parent/'运行问题.log').open('a',encoding='utf8') as f:
                    f.write(traceback.format_exc())
                s.pop('sheet',None)
                s.update(phase='error',message='消息已经入队，但原题页显示失败。请勿重复发题。')
            try:self.open_target()
            except (ValueError,OSError):
                s.update(phase='error',message='已收到队列回执，未能唤起 Codex。请检查桌面端后仅重新打开。')
        else:self.reader.stop()
        if s['phase']=='done':s['message']='三题已分别排入同一个对话'
    def show_answers(self,key):
        if self.answers is None:raise ValueError('本次运行还没有可用的原题页')
        return self.answers.show_page(key)
    def open_target(self):
        s=self.state
        if self.busy or not s.get('tid'):raise ValueError('请等待队列处理完毕')
        tid=valid(s['tid'])
        p=self.lib.map.get(s.get('key'))
        row=p and next((t for t in mains(p) if t['id']==tid),None)
        if row:
            if s['restore'] and s['sent']:row['archived']=False
            r=dispatch(self.lib,dict(kind='resume',id=p['id'],thread=tid))
            s['project']=r['project']
        else:os.startfile('codex://threads/'+tid)
        if s['sent']:os.startfile('codex://threads/wake/'+tid)
        return True
