"""只读推荐相近成果；手动合集与批量修改只操作独立的用户设置。"""
from copy import deepcopy
from pathlib import Path
import hashlib
import re
from uuid import uuid4

# 过滤构建产物的通用词，避免按 index.html 或 README 跨项目归组。
GENERIC=set("""start launch install main launcher app setup preview video final output outputs test test2 test3 temp user files check sheet report info release source project desktop mobile screen capture render contact image assets guide data model client server windows python dist export frame script backup cache demo linux android html svg game index readme codex ready build installer patch result example plugin real process before version movie archive tools play camera still new chat code watch work vue exercise notebook summary results screenshot canvas cover local browser status card extract latest light dark draft sketch scene front proof panel site page board title sample study compare chinese package controller analysis blender three static docs stable native audit download update notes audio contents 开发规划 使用说明 使用手册 交接文档 一键启动 一键打开 项目说明 命令行工具 验收报告 验收记录 使用指南 完整项目 预览图片 生成视频 需求文档 项目交接 测试报告 原始需求 启动游戏 课程论文 参考文献 项目源码 设计说明 参考资料 开发计划 原始开发规划 课程设计 完整交接 先读我 本地运行 整理说明""".split())
EXT={'.exe','.html','.htm','.bat','.cmd','.zip','.apk','.mp4','.blend','.docx','.pptx','.pdf','.pyw','.lnk','.msi','.mjs','.webm'}
def keys(p):
    raw=p['autoTitle']
    tokens={}
    def add(s,pts):
        s=s.strip('. _-·')
        lower=s.casefold()
        if lower in GENERIC or not 3<=len(s)<=23 or re.match('(?i)^(?:new.chat|hello|untitled|archive|未命名|项目库|预览|参考|打开|[0-9])',s):return
        if re.fullmatch(r'[a-zA-Z]+',s) and len(s)<5:return
        if len(s)<4 and not re.search('[一-龥]',s):return
        tokens[lower]=(s,max(tokens.get(lower,('',0))[1],pts))
    files=[Path(x['file']).stem for x in p['items'] if Path(x['file']).suffix.lower() in EXT and x['file'].count('/')<=1]
    for stem in [raw]+files[:32]:
        head=re.sub(r'^(?:一键|启动|运行|构建|制作|创建|优化|使用|开发|先读我|打开)+','',stem)
        head=re.split(r'[\s_.｜·/—（(]|-(?=[\dA-Za-z一-龥])',head,1)[0]
        head=re.sub(r'(?i)(?:v\d+|完整项目|源代码|源码|交接包|说明)$','',head)
        if re.fullmatch('[一-龥]{3,12}',head) and not re.search('制作|完成|搭建|咨询|提取|生成|课程设计|分析|填[写表]|这个|批量|执行|下载|诊断|检查|评估|安装|逐张|修改|实际|查看|恢复',head):
            add(head,9 if stem==raw else 8)
        if re.fullmatch(r'[a-zA-Z][a-zA-Z0-9]{4,20}',head):add(head,7 if stem==raw else 6)
        if re.match(r'^[一-龥]{1,10}[0-9]{2,}',head):add(re.match(r'^[一-龥]{1,10}[0-9]{2,}',head)[0],10)
        if stem==raw:
            for word in re.findall(r'[A-Za-z][A-Za-z0-9]{4,20}',stem):
                if not word.islower():add(word,4)
    return tokens

def suggest(projects):
    groups={}
    for p in projects:
        if not p['has'] or p['own']:continue
        for k,(label,pts) in keys(p).items():
            g=groups.setdefault(k,dict(name=label,score=0,items=[]))
            if any(c.isupper() for c in label) and g['name'].islower():g['name']=label
            g['score']+=pts
            g['items'].append(p)
    candidates=[(k,g) for k,g in groups.items() if len(g['items'])>=2 and g['score']>=6*len(g['items'])]
    candidates.sort(key=lambda item:(-item[1]['score'],-len(item[1]['items']),item[0]))
    taken=set()
    result=[]
    for k,g in candidates:
        items=[p for p in g['items'] if p['id'] not in taken]
        if len(items)<2:continue
        ids=[p['id'] for p in sorted(items,key=lambda p:(-p['date'],p['id']))]
        name=g['name']
        taken.update(ids)
        result.append(dict(id='auto-'+hashlib.sha1(k.encode()).hexdigest()[:14],name=name,ids=ids,auto=True))
    return result

def organize(library,v):
    """一次写入一组修改。撤销只回滚触及的字段，保留后来写的备注及启动记录。"""
    from inventory import STATES
    action=v.get('op')
    cfg=deepcopy(library.config)
    groups=cfg.setdefault('collections',[])
    edits=cfg['edits']
    ids=list(dict.fromkeys(v.get('ids',[])))
    for key in ids:library.get(key)
    change=None
    if action=='undo':
        if not library.undo_stack:raise ValueError('暂时没有可撤销的整理操作')
        previous=library.undo_stack[-1]
        if 'groups' in previous:cfg['collections']=previous['groups']
        else:
            field=previous['field']
            for key,old in previous['old'].items():
                edit=edits.setdefault(key,{})
                if edit.get(field)!=previous['value']:continue
                if old is None:edit.pop(field,None)
                else:edit[field]=old
    elif action in ('fav','status'):
        if not ids:raise ValueError('请先选择项目')
        value=v.get('value')
        if action=='status' and value not in STATES:raise ValueError('无效的状态')
        if action=='fav' and type(value) is not bool:raise ValueError('无效的收藏状态')
        changed={}
        for k in ids:
            edit=edits.setdefault(k,{})
            if edit.get(action,False if action=='fav' else '未标记')==value:continue
            changed[k]=edit.get(action)
            edit[action]=value
        if not changed:raise ValueError('所选项目已经是这个状态')
        change=dict(field=action,value=value,old=changed)
    elif action in ('create','rename','delete','add','remove'):
        change=dict(groups=deepcopy(groups))
        target=next((g for g in groups if g['id']==v.get('group')),None)
        if not target and action!='create':raise ValueError('该合集已经不存在')
        if action in ('create','rename'):
            name=' '.join(str(v.get('name','')).split())
            if not 1<=len(name)<=36:raise ValueError('请输入 1 至 36 个字符的合集名称')
            if any(g['name'].casefold()==name.casefold() and g!=target for g in groups):raise ValueError('已经有同名合集')
            if action=='create':
                target=dict(id=uuid4().hex[:16],name=name,ids=ids,auto=False)
                groups.insert(0,target)
            else:target['name']=name
        elif action=='delete':groups.remove(target)
        elif action=='add':
            target['ids']=list(dict.fromkeys(target['ids']+ids))
        elif action=='remove':
            target['ids']=[k for k in target['ids'] if k not in ids]
        if change['groups']==groups:raise ValueError('合集没有变化')
    else:raise ValueError('不支持的整理操作')
    from history import savejson
    savejson(library.pref,cfg)
    library.config=cfg
    if action=='undo':library.undo_stack.pop()
    elif change:
        library.undo_stack.append(change)
        library.undo_stack=library.undo_stack[-12:]
    return library.snapshot()
