"""Codex 桌面端的本地 URL 入口。只接受已索引的主会话或明确指定的新对话。"""
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode,quote
import inventory as inv

THREAD_ID=re.compile(r'[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}')
def mains(project):
    rows=[t for t in project['threads'] if t['role']=='主会话' and THREAD_ID.fullmatch(t['id'])]
    return sorted(rows,key=lambda t:(bool(t['archived']),-t['date']))

def dispatch(lib,v):
    kind=v.get('kind')
    key=v.get('id')
    project=lib.get(key) if key else None
    thread=None
    if kind=='resume' and project:
        selected=v.get('thread')
        thread=next((x for x in mains(project) if x['id']==selected),None)
        if thread is None:raise ValueError('这条主对话不属于当前项目，请刷新后重试')
        url='codex://threads/'+thread['id']
        message='已请求打开归档对话，继续编辑时可在 Codex 内取消归档' if thread['archived'] else '已请求 Codex 打开这条对话'
    elif kind in ('new','here'):
        args={'mode':'codex'}
        if kind=='here':
            if project is None:raise ValueError('需要先选择项目')
            folder=Path(project['path'])
            if not inv.valid_project(folder) or not folder.is_dir() or inv.is_link(folder):
                raise ValueError('原目录不可用，可用左侧「新建项目」打开空白对话')
            args['path']=str(folder)
        url='codex://threads/new?'+urlencode(args,quote_via=quote)
        message='已请求在当前目录新建 Codex 对话' if kind=='here' else '已请求打开 Codex 新聊天'
    else:raise ValueError('无效的 Codex 操作')
    try:
        os.startfile(url)
    except OSError as exc:
        raise ValueError('无法唤起 Codex，请检查桌面端和 Windows 的 codex 链接关联') from exc
    if thread:
        e=lib.config['edits'].setdefault(key,{})
        e.update(lastChat=int(time.time()),lastChatId=thread['id'])
        try:lib.persist()
        except OSError:message='已请求打开对话，最近记录未能写入'
    return dict(message=message,project=lib.view(project) if thread else None)
