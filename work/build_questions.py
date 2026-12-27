"""开发时校对本版 Dubias 的多语言模板，生成允许题面摘要。项目管理器不会执行此脚本。"""
import re,urllib.request,hashlib,itertools
from pathlib import Path
from string import Template
site='https://lm.ikale.io/'
def read(uri):
    req=urllib.request.Request(uri,headers={'User-Agent':'Codex-Launcher/2.1 (+Windows; local question reader)','Referer':site})
    with urllib.request.urlopen(req,timeout=14) as response:
        assert response.geturl().startswith(site)
        return response.read(2000000).decode()
html=read(site)
source=read(site+re.search('src="[.]/(assets/index-[a-z0-9]+[.]js)"',html).group(1))
tick=chr(96)
block=re.search(r'Object\.values\(\{zh:\{space:.*?\}\}\);function',source,re.S)[0]
assert hashlib.sha256(block.encode()).hexdigest()=='962f1d4f385067a20c55cebad6fffd346ec5fb3344fd1165b17fd98aba7fe8e9','模板有改动，需先人工检查实际内容'
seen=set()
parts=re.split(r'[a-z]{2}:\{space:',block)[1:]
assert len(parts)==11,len(parts)
for part in parts:
    def chunks(tag):
        a=part.split(tag+':[')[1].split(']')[0]
        return re.findall(tick+'([^'+tick+']+)'+tick,a)
    def scalar(tag):
        return part.split(tag)[1].split(tick)[1]
    gap=part.split(tick)[1]
    request=Template(scalar('request:'))
    rules=scalar('rules:')
    start=scalar('start:')
    for opening,action,ending,sep in itertools.product(chunks('openings'),chunks('actions'),chunks('endings'),chunks('separators')):
        value=gap.join([opening,request.substitute(e=action,t='#'),rules,ending,sep,start])
        assert '355' in value and value.count('#')==1 and 'Python' in value
        seen.add(hashlib.sha256(value.encode('utf8')).digest())
print('approved',len(seen))
assert len(seen)>=5000
(Path(__file__).parent/'src'/'challenges.dat').write_bytes(b''.join(sorted(seen)))
