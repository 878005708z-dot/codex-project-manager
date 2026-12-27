
"""只读 Codex 会话与流式用量索引。只保存摘要字段，不缓存原始消息。"""
import collections
import ctypes as ct
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HOME = Path.home()
CODEX = Path(os.environ.get("CODEX_HOME") or HOME / ".codex")
BASE = HOME / "Documents" / "Codex"
FIELDS = ('total_tokens','input_tokens','cached_input_tokens','output_tokens')
ID = re.compile(r'([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})\.jsonl(?:\.zst)?$',re.I)
VERSION = "7"

def readjson(p, fallback):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (ValueError,OSError):
        return fallback

def savejson(p, obj):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp = p.with_suffix('.writing')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    os.replace(tmp,p)

def norm(v):
    if not v: return ''
    v = str(v).removeprefix('\\\\?\\')
    return os.path.normpath(v) if v else ''

def local(p):
    return bool(p) and not str(p).startswith(('\\\\','//','UNC\\')) and Path(p).is_absolute()

def stamp(v):
    try: return int(dt.datetime.fromisoformat(v.replace('Z','+00:00')).timestamp())
    except Exception: return 0

def redact(v):
    s = str(v or '')
    s = re.sub(r'(?i)(sk-[\w-]{12,}|gh[pousr]_\w{15,}|AKIA\w{16}|eyJ[\w.-]{30,}|[a-z0-9_-]{40,}|(?:vless|ss|vmess|trojan)://\S+)', '[已隐藏]', s)
    s = re.sub(r'(?i)((?:pass(?:word|wd)?|secret|api[_ -]?key|authorization|(?:access[_ -]?)?token|密码|令牌|密钥|口令)\s*[：:=为是]\s*)(?:bearer\s+)?[^\s，。；]+',r'\1[已隐藏]',s)
    s = re.sub(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])','[IP]',s)
    return s

def excerpt(v,n=200):
    v = str(v or '')[:6000]
    if '## My request for Codex:' in v: v = v.rsplit('## My request for Codex:',1)[-1]
    v = re.sub(r'(?ims)^# Files mentioned by the user:.*?(?=^#|^<|$^)', '',v)
    v = re.sub(r'(?s)<(environment_context|INSTRUCTIONS|user_instructions|image|file|system-reminder)>.*?</\1>', '', v)
    v = re.sub(r'(?im)^\s*(?:# AGENTS\.md|# Files mentioned|<\w+>|.*?: [A-Z]:[\\/]).*$', '', v)
    v = re.sub(r'(?i)\b[A-Z]:[\\/][^\s，。]+','[本地路径]',v)
    v = re.sub(r'https?://\S+','[链接]',v)
    v = ' '.join(redact(v).split()).strip('#-` \t')
    return v[:n].rstrip('…')+('…' if len(v)>n else '')

class Buffer(ct.Structure):
    _fields_=[('data',ct.c_void_p),('size',ct.c_size_t),('pos',ct.c_size_t)]

def get_zstd():
    candidates=[Path(sys.executable).parent/'libzstd.dll',Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Git/mingw64/bin/libzstd.dll',HOME/'AppData/Local/Programs/Git/mingw64/bin/libzstd.dll']
    for p in candidates:
        if not p.is_file(): continue
        try:
            lib=ct.CDLL(str(p))
            for name,args,result in [
                ('createDStream',[],ct.c_void_p),('initDStream',[ct.c_void_p],ct.c_size_t),
                ('freeDStream',[ct.c_void_p],ct.c_size_t),
                ('decompressStream',[ct.c_void_p,ct.POINTER(Buffer),ct.POINTER(Buffer)],ct.c_size_t),
                ('isError',[ct.c_size_t],ct.c_uint)]:
                fn=getattr(lib,'ZSTD_'+name)
                fn.argtypes=args
                fn.restype=result
            return lib
        except (OSError,AttributeError): continue

ZSTD=get_zstd()
def chunks(fp,compressed):
    if not compressed:
        while b:=fp.read(524288): yield b
        return
    if not ZSTD: raise OSError('缺少 Zstandard')
    s=ZSTD.ZSTD_createDStream()
    if not s: raise OSError('解压内存不足')
    try:
        ZSTD.ZSTD_initDStream(s)
        out=ct.create_string_buffer(1024*512)
        ob=Buffer(ct.addressof(out),len(out),0)
        rc=1
        while data:=fp.read(131072):
            ib=Buffer(ct.cast(ct.c_char_p(data),ct.c_void_p),len(data),0)
            while ib.pos<ib.size:
                ob.pos=0
                rc=ZSTD.ZSTD_decompressStream(s,ct.byref(ob),ct.byref(ib))
                if ZSTD.ZSTD_isError(rc): raise OSError("压缩数据异常")
                if ob.pos: yield out[:ob.pos]
        if rc: raise OSError("压缩记录不完整")
    finally: ZSTD.ZSTD_freeDStream(s)

def events(fp,compressed):
    tail=b''
    skip=False
    for data in chunks(fp,compressed):
        lines=data.split(b'\n')
        if skip:
            if len(lines)==1: continue
            lines[0]=b''
            skip=False
        else: lines[0]=tail+lines[0]
        tail=lines.pop()
        if len(tail)>4*1024*1024: tail=b'';skip=True
        for line in lines:
            if b'"token_count"' in line[:350] or b'"session_meta"' in line[:250]:
                yield line
    if tail:yield tail

def usage(v):
    if isinstance(v,dict) and isinstance(v.get(FIELDS[0]),int):
        return [max(0,int(v[k])) if isinstance(v.get(k),int) else None for k in FIELDS]
    return []

def parse_log(path):
    meta={}
    trace=[]
    initial=None
    ended=0
    first=None
    last=None
    prev=None
    count=0
    resets=0
    delta=[0]*4
    lastkey=None
    baseline=None
    error=''
    try:
        with path.open('rb') as f:
            for line in events(f,path.suffix=='.zst'):
                try:
                    ev=json.loads(line)
                    if not isinstance(ev,dict):continue
                    q=ev.get('payload') or {}
                    if not isinstance(q,dict):continue
                    if ev.get('type')=='session_meta' and not meta:
                        meta=dict(id=q.get('id',''),cwd=norm(q.get('cwd')),created=stamp(q.get('timestamp','')),fork=q.get('forked_from_id') or q.get('forked_from_thread_id') or '',source=str(q.get('source',''))[:180])
                        continue
                    if ev.get('type')!='event_msg' or q.get('type')!='token_count': continue
                    info=q.get('info')
                    if not isinstance(info,dict):continue
                    total=usage(info.get('total_token_usage'))
                    step=usage(info.get('last_token_usage'))
                    key=total or (ev.get('timestamp'),step)
                    if not key or lastkey==key:continue
                    lastkey=key
                    if total:
                        if meta.get('fork') and stamp(ev.get('timestamp',''))<meta.get('created',0):
                            baseline=total
                            continue
                        if prev and total[0]<prev[0]: resets+=1
                        if first is None:
                            first=total
                            initial=step
                        ended=stamp(ev.get('timestamp',''))
                        trace.append(total[0])
                        prev=last=total
                        count+=1
                    if step:
                        delta=[(a+b if a is not None and b is not None else None) for a,b in zip(delta,step)]
                except (ValueError,TypeError,KeyError,AttributeError):continue
    except OSError as e: error=str(e)[:80]
    meta.update(last=last,first=first,count=count,resets=resets,delta=delta,baseline=baseline,error=error)
    meta.update(initial=initial,trace=trace,ended=ended)
    return meta

def logs(root=CODEX):
    out={}
    for folder in ('sessions','archived_sessions'):
        for path in (root/folder).rglob('rollout-*.jsonl*'):
            m=ID.search(path.name)
            if not m or path.is_symlink():continue
            try:
                s=path.stat()
                k=m[1].lower()
                if k not in out or s.st_mtime_ns>out[k][1]:out[k]=(path,s.st_mtime_ns,s.st_size)
            except OSError:pass
    return out

def aggregate_logs(paths,cache,report):
    old=readjson(cache,{})
    fresh={}
    items=sorted(paths.items(),key=lambda i:-i[1][2])
    def parse(item):
        key,(path,mtime,size)=item
        sig=f'{VERSION}-{mtime}-{size}-{path.suffix}'
        saved=old.get(key,{})
        if saved.get('sig')==sig and not saved.get('error'): return key,saved
        data=parse_log(path)
        return key,dict(data,sig=sig)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,(k,summary) in enumerate(pool.map(parse,items)):
            fresh[k]=summary
            if i%12==0:report('核对会话用量',i+1,len(items))
    savejson(cache,fresh)
    return fresh

def db_rows(root):
    files=sorted(root.glob('state_[0-9]*.sqlite'),key=lambda p:p.stat().st_mtime,reverse=True)
    if not files:return [],[],['未检测到会话数据库，使用本地日志。']
    c=sqlite3.connect(files[0].as_uri()+'?mode=ro',uri=True,timeout=3)
    try:
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA query_only=ON')
        keys={r[1] for r in c.execute('pragma table_info(threads)')}
        fields=['id','cwd','name','title','preview','first_user_message','created_at','updated_at','tokens_used','archived','source','project_id','model']
        expr=','.join('substr('+f+',1,3500) as '+f if f in ('preview','first_user_message','name','title') else f for f in fields if f in keys)
        rows=[dict(r) for r in c.execute('select '+expr+' from threads')]
        try: roots=[(norm(r[0]),excerpt(r[1],60)) for r in c.execute('select path,name from project_roots left join projects on projects.id=project_roots.project_id')]
        except sqlite3.Error:roots=[]
        return rows,roots,[]
    finally:c.close()

def merge_parts(data):
    groups=collections.defaultdict(list)
    for k,v in data.items():
        groups[v.get('id') or k].append(v)
    merged={}
    points=collections.defaultdict(set)
    for key,parts in groups.items():
        parts.sort(key=lambda v:(v.get('created',0),v.get('ended',0)))
        latest=max(parts,key=lambda v:(v.get('ended',0),v.get('created',0)))
        start=next((p for p in parts if p.get('last')),parts[0])
        m=dict(latest,parts=len(parts),first=start.get('first'),initial=start.get('initial'),fork=start.get('fork'),baseline=start.get('baseline'))
        for p in parts:
            points[p.get('cwd','')].update(p.get('trace',[]))
        merged[key]=m
    for k,v in merged.items():
        first,initial=v.get('first'),v.get('initial')
        if not first or not initial:continue
        diff=[a-b if None not in (a,b) and a>=b else None for a,b in zip(first,initial)]
        if not diff[0]:continue
        parent=merged.get(v.get('fork'),{})
        if diff[0] in parent.get('trace',[]) or diff[0] in points[v.get('cwd','')]:
            v['baseline']=diff
        elif v.get('fork') or 'subagent' in v.get('source',''):
            v['inferred']=diff
    return merged

def resolve_usage(meta,db):
    last=meta.get('last')
    delta=meta.get('delta') or [0]*4
    baseline=meta.get('baseline') or meta.get('inferred')
    if baseline and last and last[0]>baseline[0]:
        return [a-b if None not in (a,b) and a>=b else None for a,b in zip(last,baseline)],('fork' if meta.get('baseline') else 'estimated')
    if meta.get('fork') and (db or last) and (not meta.get('initial') or meta.get('first',[0])[0]!=meta['initial'][0]):
        return [None]*4,'uncertain'
    if last and last[0] and (not meta.get('error') or last[0]==db):
        return last,('reset' if meta.get('resets') else 'log')
    if db and db>0:return [db,None,None,None],'index'
    if delta[0]: return delta,'estimated'
    return [None]*4,'missing'

def sessions(cache,report,root=CODEX):
    try: rows,roots,warnings=db_rows(root)
    except (sqlite3.Error,OSError) as exc: rows,roots,warnings=[],[],['会话索引无法读取，改用本地日志。'+str(exc)]
    by={r['id']:r for r in rows}
    names={}
    try:
        with (root/'session_index.jsonl').open('rb') as f:
            for raw in f:
                try:
                    v=json.loads(raw)
                    if v.get('thread_name'):names[v['id']]=v['thread_name']
                except (ValueError,KeyError,AttributeError):pass
    except OSError:pass
    paths=logs(root)
    report('读取用量记录',0,len(paths))
    totals=merge_parts(aggregate_logs(paths,cache,report))
    records=[]
    for key in sorted(set(totals)|set(by)):
        r=by.get(key,{})
        v=totals.get(key,{})
        if v.get('id') and v['id']!=key: v={}
        path=norm(r.get('cwd') or v.get('cwd'))
        src=str(r.get('source') or v.get('source') or '')
        role='守护' if 'guardian' in src else '子任务' if 'subagent' in src else '主会话'
        title=excerpt(r.get('name') or names.get(key) or r.get('title'),75)
        request=excerpt(r.get('first_user_message') or r.get('preview'),350)
        db=r.get('tokens_used') or 0
        u,method=resolve_usage(v,db)
        isarch=bool(r.get('archived') or key in paths and 'archived_sessions' in paths[key][0].parts)
        records.append(dict(id=key,cwd=path,role=role,title=title if role=='主会话' else '',goal=request if role=='主会话' else '',
            date=int(r.get('updated_at') or v.get('created') or 0),archived=isarch,usage=u,method=method,
            parts=v.get('parts',0),deduct=(v.get('baseline') or v.get('inferred') or [0])[0],conflict=bool(u[0] and db and db!=u[0] and method=='log'), compressed=key in paths and paths[key][0].suffix=='.zst'))
    return records,roots,warnings
