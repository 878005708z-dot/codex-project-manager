"""按真实工作目录归并成果，静态发现入口，所有写入均在库内。"""
import datetime as dt
import os
from pathlib import Path
import hashlib
import re
import json
import shutil
import stat
import sys
import time
import subprocess
import concurrent.futures
from history import BASE, HOME, CODEX, norm, local, sessions, readjson, savejson, excerpt, redact
from artwork import previews

APP = Path(__file__).resolve().parent
DATA = APP.parent/'资料库'
STATES = ['未标记','进行中','已完成','待开发','烂尾']
KINDS = ['游戏','应用','网页','视频','设计','文档','其他']
TYPES = dict(html='网页',htm='网页',exe='程序',cmd='批处理',bat='批处理',py='Python',pyw='Python 窗口',ps1='PowerShell',jar='Java',lnk='Windows 快捷方式')
AVOID=re.compile(r'(?i)(?:^|[\W_])(unins\w*|setup|upgrade|reset|deploy|install\w*|remove|backup|repair|delete|clean\w*|check|diagnostic|verify|test\w*|rebuild|update\w*|uninstall\w*|build|pack|patch|fix|download|cache|crashpad_handler)(?:\d|$|[\W_])|卸载|安装|删除|更新|清理|备份|恢复|修复|诊断|部署|打包|检查|测试|写入|刷入|格式化')
START=re.compile(r'(?i)^(?:一键)?(?:启动|打开|开始|运行|start|run|launch|play|main|gui|app|server|desktop|host|index|用浏览器打开)')
IGNORE=set('node_modules packages vendors vendor vendor_lib lib libs target obj cache __pycache__ python python312 site-packages __macosx venv env .git .venv .cache .next .gradle .idea artifacts temp tmp testing test tests examples example samples demo third_party third-party scripts 运行库 资料库'.split())
VISUAL={'.png','.jpg','.webp','.jpeg','.bmp','.gif'}
MOVIE={'.mp4','.webm','.mkv','.mov','.avi'}
DOCS={'.pdf','.doc','.docx','.pptx','.ppt','.xlsx','.xls','.md','.txt','.csv','.rtf'}
MODELS={'.blend','.obj','.stl','.glb','.dxf','.fbx','.gltf','.psd','.svg','.ai','.vdb'}
SAFE_OPEN=DOCS|VISUAL|MOVIE|{'.mp3','.wav','.flac'}
ICONS={'.ico','.svg','.gif'}
LOWIMG=re.compile(r'(?i)avatar|logo|icon|sprite|texture|mask|diffuse|原图|输入图|参考|reference|baseline|raw[-_.]|before|fail|error|debug|对比|局部|细节|patch|test[-_]|contact.?sheet|grid|拼图|拼版|[._-]thumb|mobile|手机|缩略')
GOODIMG=re.compile(r'(?i)preview|screen|cover|海报|封面|poster|render|预览|final|完成|成片|效果|壁纸|展示|全景|主镜|hero|panorama|overview|overlook|splash|desktop|实机|night|夜景|首页|interface|主界面|游戏画面')
PICWORK=re.compile(r'(?i)^(?:initial|side|up|down|test|check|detail|life|math|ui|new_home|new_detail|wide|scene|page0|dusk|day|night|still|main|app|home|hero|shot|frame|screen|run|full|capture|screenshot|result|view|output|library|desktop|main_window)(?:[-_ .0-9]|$)')
SHOW_FIRST={'.cmd','.exe','.html','.bat','.mp4','.docx','.pdf','.blend','.xlsx','.pptx'}
PLACEHOLDER=re.compile(r'(?i)^(?:index|app|test|main|new-chat(?:-\d+)?|game|run|start|output|启动|启动游戏|一键打开|一键启动|readme|文档|说明|launcher|app-release|desktop|final|gui|demo|zy[mn]\d*|untitled|sample)$')
FOLDERDATE=re.compile(r'^20\d\d-[01]\d-[0-3]\d$')

def identity(p):
    return hashlib.sha256(os.path.normcase(norm(p)).encode('utf8')).hexdigest()[:20]
def is_link(p):
    return p.is_symlink() or p.is_junction()
def allowed_file(p,base=None):
    try:
        if not local(p) or is_link(p) or not p.is_file():return False
        if base and not p.resolve().is_relative_to(base.resolve()):return False
        return True
    except (OSError,ValueError,RuntimeError):return False
def read_head(p,n=5000):
    try:
        with p.open('rb') as f:return f.read(n).decode('utf-8-sig','replace')
    except OSError:return ''
def file_label(p):
    return p.suffix[1:].lower()
def relative(p,base):
    return p.relative_to(base).as_posix()
def children(p):
    try: return sorted(p.iterdir(),key=lambda x:x.name.lower())
    except OSError:return []
def version(name):
    nums=re.findall(r'\d+',name)
    return tuple(int(a[:8]) for a in nums[:5])
def clean(s):
    return re.sub(r'\s+',' ',s).strip(' -_·|：:。\n')
def runname(stem):
    return clean(re.sub(r'^(一键)?(?:启动|打开|运行)(?:[-_ ]*)','',stem))
def valid_project(p):
    return local(p) and p not in (HOME,BASE,HOME/'Desktop',HOME/'Documents',HOME/'Downloads',CODEX,HOME/'AppData',Path(p.anchor),Path(os.environ.get('windir','C:/Windows')),Path(os.environ.get('ProgramFiles','C:/Program Files'))) and not p.is_relative_to(CODEX)
def project_dirs(base,extra,records,linked):
    seen={}
    def add(path,origin,title=''):
        path=Path(norm(path))
        if not valid_project(path):return
        k=identity(path)
        if k not in seen: seen[k]=[path,origin,title,[]]
        elif title:seen[k][2]=title
    for p in children(base):
        if p.name.startswith('.') or not p.is_dir() or is_link(p):continue
        if FOLDERDATE.match(p.name):
            for q in children(p):
                if q.is_dir() and not q.name.startswith('.') and not is_link(q):add(q,'日期目录')
        elif p.name.casefold() not in IGNORE and p.name.lower() not in ('runs','outputs','work','artifacts'):add(p,'项目根目录')
    for path,name in linked:add(path,'Codex 项目',name)
    for path in extra:add(path,'手动添加')
    unassigned=[]
    for r in sorted(records,key=lambda x:-x['date']):
        p=Path(r['cwd'])
        if not valid_project(p) or (p.parent==base and FOLDERDATE.match(p.name)):
            unassigned.append(r)
            continue
        k=identity(p)
        if k not in seen:
            parent=next((a for a in p.parents if identity(a) in seen and a.parent.parent==base and FOLDERDATE.match(a.parent.name)),None)
            if parent:k=identity(parent)
            else:add(p,'会话目录')
        if k in seen:seen[k][3].append(r)
        else:unassigned.append(r)
    return list(seen.values()),unassigned

def inventory(root,self_root=False):
    """优先成品目录。跳过环境与依赖。work 只用于查找预览、源码线索和常见启动文件。"""
    files=[]
    shots=[]
    hints=[]
    sources=[]
    limit=False
    warnings=[]
    scan_count=0
    def walk(p,zone,depth):
        nonlocal limit,scan_count
        if depth> (3 if zone=='work' else 4):return
        if scan_count>18000:limit=True;return
        try:entries=list(os.scandir(p))
        except OSError:
            warnings.append('无法读取 '+relative(p,root))
            return
        sub=[]
        for e in entries:
            if e.name.startswith(('.', '~$')) or e.name.casefold() in IGNORE:continue
            try:
                if e.is_symlink() or e.is_junction():continue
                x=Path(e.path)
                if e.is_dir(follow_symlinks=False):
                    if self_root or (depth==0 and zone=='root' and e.name.lower() in ('work','outputs')):continue
                    if zone=='work' and depth>0 and not re.search(r'(?i)output|dist|build|art|render|preview|screen|shots|captures|image|final|result|src|app|预览|截图',e.name):continue
                    sub.append(x)
                    continue
                if not e.is_file(follow_symlinks=False):continue
                scan_count+=1
                if scan_count>18000:limit=True;break
                ext=x.suffix.lower()
                s=e.stat(follow_symlinks=False)
                if ext in VISUAL and 1800<s.st_size<90*1024**2 and depth<4:
                    good=GOODIMG.search(e.name)
                    low=LOWIMG.search(e.name)
                    if zone!='work' or good or (depth<=1 and (PICWORK.search(e.name) or (p.name.lower()=='qa' and re.match(r'^\d\d[-_]',e.name)))):
                        pts={'out':68,'root':50,'work':13}[zone]-depth*6+(30 if good else 0)-(45 if low else 0)
                        pts+=10 if s.st_size>120000 else 0
                        if re.search('(?i)全景|主镜|封面|cover|poster|壁纸|panorama|overview|overlook|地表|hero|final',e.name):pts+=14
                        if re.search('(?i)up|down|side|page[0-9]|test',e.name):pts-=7
                        if re.search(r'(?i)calibration|contact.?sheet|stage0[-_]test',e.name):pts-=30
                        if zone=='work' and re.search(r'(?i)^new_home|01-standby|life1[0-9]{3}|^check0|^ui_shot',e.name):pts+=13
                        if zone!='work' or pts>=0:shots.append((pts,s.st_mtime,x))
                if zone=='work':
                    if depth<=1 and (e.name.lower()=='package.json' or file_label(x) in TYPES and START.search(x.stem) and ext!='.html'):sources.append(x)
                    continue
                if depth<=1 and ext in ('.md','.txt') and re.search('(?i)^readme|说明|先读|使用|简介|概览',e.name):hints.append(x)
                if depth<2 or ext in SHOW_FIRST|MOVIE|DOCS|{'.apk','.pyw'} or e.name.lower()=='package.json' or (file_label(x) in TYPES and START.search(x.stem)):
                    files.append((x,s.st_size,int(s.st_mtime),zone,depth))
            except (OSError,ValueError):continue
        for q in sorted(sub,key=lambda x:(not bool(re.search(r'(?i)dist|release|bin|preview|shot|final|win64',x.name)),x.name)):
            if scan_count>18000:break
            walk(q,zone,depth+1)
    for q,zone in [(root/'outputs','out'),(root,'root'),(root/'work','work')]:
        if q.is_dir() and not is_link(q) and not(self_root and zone=='work'):walk(q,zone,0)
    if limit:warnings.append('大型目录已限制扫描深度或文件数')
    return files,sorted(shots,key=lambda t:(-t[0],-t[1],t[2].name)),hints,sources,warnings

def modes(p,custom=False):
    ext=file_label(p)
    if p.name.lower()=='package.json':
        data=readjson(p,{}) if p.stat().st_size<1024**2 else {}
        scripts=data.get('scripts',{}) if isinstance(data,dict) else {}
        if isinstance(scripts,dict):
            for task in ['start','dev','preview']:
                if isinstance(scripts.get(task),str):
                    why=''
                    if not shutil.which('npm.cmd'):why='未找到 npm'
                    elif (data.get('dependencies') or data.get('devDependencies')) and not (p.parent/'node_modules').is_dir():why='未找到 node_modules，请先准备项目依赖'
                    yield task,'npm run '+task,why
        return
    if ext not in TYPES:return
    if ext=='lnk' and not custom and (not p.parent.name=='outputs' or re.search(r'(?i)停止|关闭|移除|重置|清空|stop|exit|reset',p.stem)):return
    if not custom and (AVOID.search(p.stem) or re.search('(?i)^(apply|apple|application_update|transcribe_|launcher-smoke|edge-playback|run_docx|run_test|render_|main_test)',p.stem)):return
    if ext in ('py','pyw','ps1','cmd','bat','jar') and not custom and not START.search(p.stem) and not p.stem.lower().endswith(('gui','launcher','启动','运行','项目管理器','助手')):return
    need={'py':'python.exe','pyw':'pythonw.exe','jar':'java.exe','ps1':'powershell.exe'}.get(ext)
    missing=('未找到 '+need) if need and not external(need) else ''
    yield ext,TYPES[ext],missing

def external(name):
    search=os.pathsep.join(x for x in os.get_exec_path() if x and Path(x).is_absolute() and not Path(x).is_relative_to(APP))
    return shutil.which(name,path=search)

def candidate(p,root,mode,kind,why,score,custom=False):
    rel=relative(p,root) if p.is_relative_to(root) else str(p)
    return dict(file=rel,kind=kind,mode=mode,reason=why,score=score,custom=custom,key=identity(p)+'-'+mode)

def entries(files,sources,root):
    results=[]
    def add(p,zone,depth):
        if depth>=2 and p.suffix.lower() in ('.htm','.html') and p.name.lower()!='index.html':return
        if any(x.casefold() in ('tools','runtime','external','vendor','dependencies','data','tests','test','test-results','deps','neural_deps','python_deps','embedded','evidence','examples','third_party','assets','resources','report','docs') for x in p.relative_to(root).parts[:-1]):return
        for mode,label,why in modes(p):
            pts=dict(exe=87,cmd=81,bat=80,html=79,htm=78,pyw=69,py=62,start=63,dev=60,preview=53,jar=64,ps1=59,lnk=72)[mode]
            pts+=dict(out=28,root=15,work=-8)[zone]-depth*11
            if START.search(p.stem):pts+=12
            if mode in ('cmd','bat') and p.stem.endswith('助手'):pts+=12
            if re.search('(?i)^一键|^启动|launcher|启动器|项目管理器',p.stem):pts+=13
            if re.search('(?i)gui|desktop|主程序|win64',p.stem):pts+=6
            if mode=='exe' and re.search('(?i)python|node$|ffmpeg|electron|helper|unins|cli$|driver|crash|renderer|worker|service|console|server|browser|bootstrap',p.stem):pts-=52
            if mode=='html' and re.search('(?i)report|test|example|demo|文档|报告|说明|说明书|验收|readme',p.stem):pts-=44
            if mode=='html' and p.name.lower()=='index.html':
                if p.parent.name in ('dist','build'):pts+=20
                if p.parent.name=='source' or (p.parent/'package.json').exists():pts-=24
            if p.name.lower() in ('game.exe','play.exe'):pts+=16
            if zone=='work':pts=min(pts,58)
            if why:pts-=45
            if pts>=19 or why:results.append(candidate(p,root,mode,label,why,pts))
    for p,_,_,zone,depth in files:
        if file_label(p) in TYPES or p.name.lower()=='package.json':add(p,zone,depth)
    if not results and not any(z=='out' and d==0 and p.suffix.lower() in (DOCS|MODELS|MOVIE|{'.apk','.zip'}) for p,_,_,z,d in files):
        for p in sources:add(p,'work',len(p.relative_to(root).parts)-2)
    results.sort(key=lambda x:(x['score'],version(Path(x['file']).stem)),reverse=True)
    return results[:25]

def choose(cands,chosen):
    if chosen:
        target=next((x for x in cands if x['key']==chosen),None)
        if not target:return None,'指定入口已失效'
        return target,target['reason']
    if not cands:return None,'未识别到启动入口'
    top=cands[0]
    if top['reason']:return top,top['reason']
    if top['score']<65:return None,'需要确认启动入口'
    if len(cands)>1 and top['score']-cands[1]['score']<5:
        a,b=[Path(x['file']) for x in cands[:2]]
        base=lambda f:re.sub(r'(?i)[ -_v.]*\d+(?:\.\d+)*$','',f.stem).lower()
        if base(a)!=base(b) or version(a.stem)==version(b.stem):return None,'有多个入口，请先选择'
    return top,''

def names(files,choices,threads,folder,explicit,docs):
    main=next((t for t in threads if t['role']=='主会话'),{})
    ask=main.get('goal','')
    dbname=main.get('title','')
    dbname=clean(dbname) if not dbname.startswith(('#','<','[','http','用户','请在这个','不要参考之前','直接创建一个')) else ''
    if re.match(r'^(执行|按照|继续|根据|查看|完成)(提示词|提供的|要求|附件|文档|任务)',dbname):dbname=''
    primary=Path(choices[0]['file']) if choices else None
    title=''
    desc=''
    html_title=''
    if primary and primary.suffix.lower() in ('.html','.htm'):
        import html
        txt=read_head(folder/primary,24000)
        m=re.search(r'(?is)<title[^>]*>([^<]{1,180})</title>',txt)
        if m:html_title=clean(html.unescape(m[1]))
        m=re.search(r'(?is)<meta[^>]*name=["\']description["\'][^>]+content=["\']([^"\']+)',txt)
        if m:desc=excerpt(html.unescape(m[1]),170)
    heading=''
    for doc in sorted(docs,key=lambda p:(len(p.parts),not p.name.startswith('先读')))[:4]:
        lines=read_head(doc,4500).splitlines()
        for line in lines[:24]:
            line=clean(line.strip('#* >'))
            if not line:continue
            if not heading and len(line)<45:heading=line
            if not desc and 14<=len(line)<=240 and line!=heading and not re.search(r'(?i)https?://|[/\\]|^(\d+\W|启动|双击|运行|当前目录|文件|安装|用法|注意|版本|本轮|请先|使用方法|本次|交付|下载|依赖|输入|打开|目录|点击|建议|上次|说明)|\.(cmd|exe|zip|py|html)|[<|{}]|(?:npm|pip) ',line):
                desc=excerpt(line.replace('**','').replace(chr(96),''),175)
                break
        if desc:break
    if primary:
        stem=runname(primary.stem)
        if primary.name.lower()=='package.json':
            stem=primary.parent.name if primary.parent.name not in ('','outputs','work') else ''
        if stem and not PLACEHOLDER.match(stem) and len(stem)<=40:title=stem
        if not title and primary.suffix.lower() in ('.cmd','.bat') and re.search('一键|启动',primary.stem):
            same=next((p.stem for p,_,_,_,d in files if d<=1 and p.suffix.lower()=='.html' and not PLACEHOLDER.match(p.stem)),None)
            if same:title=same
        if html_title and not PLACEHOLDER.match(html_title) and len(html_title)<42 and (not title or (title.isascii() and not html_title.isascii())):title=html_title
    if title in ('演示','展览','预览','中文版','项目','游戏','程序','工具','服务','客户端','服务端','run','Game','Launcher') or title.isnumeric():title=''
    if dbname and len(dbname)<=32 and not re.match(r'^(你|我想|帮|为|按|先|请|把|做个|做一|给|这是|用|使用|不要|能|怎么|有没有|分析一下|优化，|这是|是|直接|让|可以)',dbname):
        if not title or ('·' in dbname and len(dbname)<=26):title=dbname
    if not title:
        for p,_,_,zone,d in files:
            if d==0 and p.suffix.lower() in SHOW_FIRST|{'.apk','.doc'} and not PLACEHOLDER.match(p.stem) and not AVOID.search(p.stem):
                title=runname(p.stem)[:46]
                break
    if title in ('填写表格','完成课程设计','执行项目任务','回应问候','生成课程结业论文','转写公式图片','执行提示词','') and not choices:
        doc_name=next((x.stem for x,_,_,z,d in files if d==0 and z=='out' and x.suffix.lower() in {'.doc','.docx','.pptx','.xlsx','.pdf','.md'} and len(x.stem)>5 and not AVOID.search(x.stem)),None)
        if doc_name:title=clean(re.sub(r'（正式修订版）|_最终版$','',doc_name))
    if not title and re.match(r'(?i)^(type|status|name|project):',heading):title=folder.name
    title=explicit or title or (heading if heading and len(heading)<32 else '') or excerpt(dbname or ask,32)
    if not title or title in ('[本地路径]','[链接]','[IP]') or len(title)<2:
        title=folder.name if not PLACEHOLDER.match(folder.name) and len(folder.name)>2 else '未命名项目 · '+folder.parent.name[-5:]+' / '+folder.name
    title=excerpt(title,54)
    if html_title and re.sub(r'[ ·_-]','',html_title)==re.sub(r'[ ·_-]','',title) and not desc:
        paragraphs=re.findall(r'(?is)<p(?:\s[^>]*)?>([^<>]{22,146})</p>',read_head(folder/primary,150000))
        desc=next((excerpt(v,140) for v in paragraphs if re.search('[一-龥]',v) and not re.search(r'://|[{}]|cookie|密码|登录',v)),'')
    if html_title and html_title!=title and len(html_title)>len(title) and (not desc or len(desc)<20):
        desc=html_title
    if not desc and ask and 16<len(ask)<280 and not re.search('用户在原对话|请在这个新对话|交给新对话|# |严格按照|^<|提供的提示词|交接给|请你帮我推荐|消耗一下|继续迭代|原图|(?:优化|优先级)，|^不要参考|密码|密钥|\\[IP\\]',ask):
        desc=excerpt(ask,150)
        origin='需求摘录'
    else:origin='项目说明'
    return title,desc,origin,html_title,ask

def classify(title,html,ask,files,choices,shots):
    exts={p.suffix.lower() for p,_,_,_,depth in files if depth<=1}
    topic=(title+' '+html+' '+ask[:120]).lower()
    if choices:
        if re.search(r'沙盒|游戏|可玩|玩法|\bgame\b|模拟经营|回合制|塔防|关卡|roguelike',title+' '+html+' '+choices[0]['file'].lower()) or re.search('第一次玩|^制作一款游戏|^做一个游戏',ask) or any(p.suffix.lower()=='.pck' for p,*_ in files):return '游戏'
        if choices[0]['mode'] in ('htm','html','start','dev','preview'):return '网页'
        return '应用'
    if exts&MOVIE:return '视频'
    if exts&{'.apk','.aab','.msi','.pyw','.exe','.aar'}:return '应用'
    if exts&(DOCS-{'.md','.txt'}):return '文档'
    if exts&(VISUAL|MODELS):return '设计'
    if exts&DOCS:return '文档'
    return '其他'

def count_usage(threads):
    reliable=[t['usage'] for t in threads if t['method'] in ('log','index','fork','reset') and t['usage'][0] is not None]
    sums=[sum(row[j] for row in reliable) if reliable and all(row[j] is not None for row in reliable) else None for j in range(4)]
    return dict(usage=sums,estimated=sum(t['usage'][0] or 0 for t in threads if t['method']=='estimated'),known=len(reliable),missing=sum(t['usage'][0] is None for t in threads))

def scan_one(row,data,app_root):
    root,origin,label,threads=row
    key=identity(root)
    own=root==app_root
    present=root.is_dir() and not is_link(root)
    files,shots,docs,sources,warnings=inventory(root,own) if present else ([],[],[],[],[])
    choices=entries(files,sources,root) if not own else []
    title,desc,info,html,goal=names(files,choices,threads,root,label,docs)
    kind=classify(title,html,goal,files,choices,shots)
    if choices and docs and any('第一次玩' in read_head(p,1200) for p in docs[:3]):kind='游戏'
    if own:
        title='Codex 项目管理器'
        desc='从作品回到原来的 Codex 对话，或直接开始新项目。支持预览、启动成果、整理合集和生成交接文档。'
        info='项目说明'
        kind='应用'
    files.sort(key=lambda f:(f[4],f[3]!='out',f[0].suffix.lower() not in SHOW_FIRST,-f[2],f[0].name.lower()))
    documents=[dict(file=relative(p,root),size=size,date=ts,view=p.suffix.lower() in SAFE_OPEN) for p,size,ts,_,depth in files if depth==0 or p.suffix.lower() in SHOW_FIRST|DOCS|MOVIE|{'.apk','.zip','.mp3'}]
    outputs=sum(1 for f in files if f[3]=='out' and f[4]==0)
    if not desc:
        info='自动摘要'
        lead=next((p for p,_,_,z,d in files if z=='out' and d<=1 and p.suffix.lower() in MOVIE|MODELS|DOCS|{'.apk'} and len(p.stem)>4),None)
        labels=list(dict.fromkeys(Path(f['file']).suffix[1:].upper() for f in documents if Path(f['file']).suffix))[:4]
        if lead and kind in ('设计','视频','文档','应用') and not choices:
            desc='主要成果为「'+lead.name+'」。'
            related=[f for f in labels if f!=lead.suffix[1:].upper()]
            if related:desc+='同目录还收录了 '+'、'.join(related)+' 文件。'
        elif labels:desc='此项目包含 '+'、'.join(labels)+' 等格式的文件。' + (('可通过 '+Path(choices[0]['file']).name+' 打开。') if choices else '可在项目成果中查看文件和所在位置。')
        elif threads:desc='该目录关联了 '+str(len(threads))+' 条会话记录。'+('暂未找到独立的交付文件。' if present else '未找到原工作目录。')
        else:desc='尚未找到对应的会话或可展示的成果，可在项目详情里补充说明。'
    if not present:warnings.append('目录已移动、不可用或属于链接')
    default=0
    if FOLDERDATE.match(root.parent.name):default=int(dt.datetime.fromisoformat(root.parent.name).timestamp())
    if not default and present:default=int(root.stat().st_mtime)
    t=max([default]+[s['date'] for s in threads]+[f[2] for f in files if f[4]==0])
    shots=[s for s in shots if s[0]>=0 and (s[2].is_relative_to(root/'outputs') or kind in ['设计','视频','应用','网页','游戏']) and not (kind in ('文档','其他') and (re.search(r'(?i)CT|病历|证件|实习|鉴定表|扫描件',title) or not GOODIMG.search(s[2].name)))]
    if own:
        shots=[(100,0,x) for x in (root/'outputs'/'界面预览').glob('*.png') if x.stem in ('首页','项目详情','用量统计') and allowed_file(x,root)]
        shots.sort(key=lambda item:item[2].stem!='首页')
    media=previews(data,root,shots,files,key,title,kind,documents)
    return dict(id=key,autoTitle=title,autoDesc=desc,source=info,kind=kind,path=str(root),present=present,origin=origin,own=own,
        date=t,items=documents[:120],outputs=outputs,count=len(documents),candidates=choices,media=media,warnings=warnings,threads=threads,
        has=bool(files or sources),**count_usage(threads))

def scan(data,extra,report,base=BASE,code=CODEX,app_root=None):
    started=time.time()
    if app_root is None:app_root=APP.parent.parent
    records,linked,warnings=sessions(data/'usage.json',report,code)
    folders,unassigned=project_dirs(base,extra,records,linked)
    result=[]
    def worker(row):
        try:return scan_one(row,data,app_root)
        except Exception as exc:
            warnings.append('部分读取失败 · '+row[0].name+' · '+type(exc).__name__+' '+str(exc)[:100])
            return None
    report('生成项目预览',0,len(folders))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(worker,row) for row in folders]
        for i,f in enumerate(concurrent.futures.as_completed(futures)):
            p=f.result()
            if p:result.append(p)
            if i%9==0:report('整理项目与封面',i+1,len(folders))
    result.sort(key=lambda p:(-p['date'],p['path']))
    return dict(library=result,unassigned=unassigned,warnings=warnings,folders=len(folders),last=int(time.time()),
        elapsed=round(time.time()-started,1),recordCount=len(records),partCount=sum(r['parts'] for r in records),zstd=sum(r['compressed'] for r in records),root=str(base))
