"""本地图片缩略、视频抽帧和程序化封面。永不渲染项目中的 HTML/SVG。"""
import hashlib
import html
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import io
from PIL import Image,ImageOps

PALETTES=[
    ('0b1028','305d94','f4af8e','ffdcac','132b4b','061427'),
    ('0a1727','1b6873','84e2d0','e1ffbe','14414d','061924'),
    ('100f28','644482','f3939e','ffe4c0','3c2c58','100f26'),
    ('08122f','243a84','518cc1','e1f5ff','102c56','060f28'),
    ('170e29','813855','f47c6c','ffd6a1','572342','1b1022'),
    ('0c1732','174965','89b0d3','ffefd5','183352','081226'),
    ('111431','503753','ce845d','ffe4bf','36263d','140e23'),
    ('0b1330','444591','8f9afa','f8d9da','242959','090f2c'),
    ('101c27','2d5e67','e1bc89','ffefd0','20414b','0c1d2b')
]
def landscape(key):
    rnd=random.Random(key)
    pick=rnd.uniform
    a,b,c,d,e,f=rnd.choice(PALETTES)
    sx,sy,r=round(pick(675,995)),round(pick(153,270)),round(pick(58,137))
    horizon=round(pick(408,451))
    code=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="1200" height="675">',
        f'<defs><linearGradient id="s" x2="0" y2="1"><stop stop-color="#{a}"/><stop offset=".35" stop-color="#{b}"/><stop offset=".65" stop-color="#{c}"/><stop offset="1" stop-color="#{a}"/></linearGradient>',
        f'<radialGradient id="halo"><stop stop-color="#{d}" stop-opacity=".7"/><stop offset="1" stop-color="#{d}" stop-opacity="0"/></radialGradient>',
        f'<linearGradient id="sun" x2="0" y2="1"><stop stop-color="#{d}"/><stop offset="1" stop-color="#{c}"/></linearGradient></defs>',
        '<path fill="url(#s)" d="M0 0h1200v675H0z"/>']
    add=code.append
    for i in range(172):
        x,y=rnd.randrange(1200),rnd.randrange(300)
        add(f'<circle fill="white" cx="{x}" cy="{y}" r="{pick(.4,1.9):.1f}" opacity="{pick(.2,.85):.2f}"/>')
    add(f'<circle cx="{sx}" cy="{sy}" r="{r*3}" fill="url(#halo)"/>')
    add(f'<circle cx="{sx}" cy="{sy}" r="{r}" fill="url(#sun)"/>')
    if rnd.random()<.6:
        for dr in (25,36,128):
            add(f'<circle cx="{sx}" cy="{sy}" r="{r+dr}" stroke="#{d}" fill="none" opacity=".35"/>')
    else:
        add(f'<ellipse cx="{sx}" cy="{sy}" rx="{r*2.7:.1f}" ry="{r*.34:.1f}" fill="none" stroke="#{d}" opacity=".68" stroke-width="3" transform="rotate(-19 {sx} {sy})"/>')
    for i in range(9):
        x,y=rnd.randrange(1200),rnd.randrange(135,345)
        add(f'<path d="M{x} {y}l{rnd.randrange(40,195)} -3 35 4z" fill="#{d}" opacity=".2"/>')
    def ridge(x1,y1,x2,y2,amp):
        if x2-x1<=13:return [(x1,int(y1))]
        mid=(x1+x2)//2
        h=(y1+y2)/2+pick(-amp,amp)
        return ridge(x1,y1,mid,h,amp*.56)+ridge(mid,h,x2,y2,amp*.56)
    for i in range(4):
        h=horizon-96+i*32
        pts=ridge(0,h-pick(20,128),sx,h+pick(-14,12),100)+ridge(sx,h,1200,h-pick(26,123),96)
        poly=' '.join(f'{x},{y}' for x,y in pts)
        add(f'<polygon points="{poly} 1200,{h-63:.0f} 1200,675 0,675" fill="#{e if i<3 else f}" opacity="{[.42,.60,.9,.86][i]}"/>')
    if rnd.random()<.56:
        for i in range(46):
            x=rnd.randrange(800,1160)
            h=int(pick(12,123)*(1-abs(x-978)/250))
            w=rnd.randrange(9,31)
            y=horizon-h
            add(f'<path fill="#{f}" d="M{x} {y}h{w}v{h}h-{w}z M{x+4} {y}v-9h2v9"/>')
            for j in range(h//10):
                if rnd.random()<.45:add(f'<path d="M{x+4} {y+6+j*9}h{w-7}" stroke="#{d}" stroke-width="2" opacity=".75"/>')
    add(f'<path d="M0 {horizon}H1200V675H0z" fill="url(#s)" opacity=".58"/>')
    for i in range(190):
        y=rnd.randrange(horizon,660)
        x=rnd.randrange(1190) if i<120 else int(pick(sx-r,sx+r))
        add(f'<path d="M{x} {y}h{rnd.randrange(6,100)}" stroke="#{d}" stroke-width="{pick(.8,3.1):.1f}" opacity="{pick(.06,.28) if i<120 else pick(.15,.58):.2f}"/>')
    front=ridge(0,440,610,627,67)+ridge(610,627,1200,496,67)
    add('<path d="M'+' L'.join(f'{x} {y}' for x,y in front)+f' L1200 487V675H0Z" fill="#{f}"/>')
    for x,y in front:
        if (x<340 or x>990) and rnd.random()<.85:
            h=int(pick(20,109)*(abs(x-650)/600))
            w=h//7
            add(f'<path fill="#{f}" d="M{x} {y-h}l{w} {h+12}h-{2*w}z"/>')
    return ''.join(code)+'</svg>'

def picture(data,root,src,video=False,manual=False):
    media=data/'封面'
    media.mkdir(parents=True,exist_ok=True)
    s=src.stat()
    key=hashlib.sha1((str(src)+str(s.st_size)+'/'+str(s.st_mtime_ns)+'-4').encode('utf8')).hexdigest()[:24]
    large=media/(key+'.jpg')
    small=media/(key+'-s.jpg')
    if not small.exists() or not large.exists():
        if video:
            tool=shutil.which('ffmpeg.exe')
            if not tool:return None
            cmd=[tool,'-hide_banner','-loglevel','error','-nostdin','-protocol_whitelist','file','-format_whitelist','mov,matroska,webm,avi','-ss','1.5','-i',str(src),'-frames:v','1','-an','-vf','scale=1600:900:force_original_aspect_ratio=decrease','-f','image2pipe','-vcodec','mjpeg','-']
            r=subprocess.run(cmd,capture_output=True,timeout=9,creationflags=subprocess.CREATE_NO_WINDOW)
            if not r.stdout:return None
            im=Image.open(io.BytesIO(r.stdout))
        else:
            im=Image.open(src,formats=['PNG','JPEG','BMP','WEBP','GIF'])
        with im:
            if im.width*im.height>48000000 or (not manual and (im.width<300 or im.height<160 or im.width/im.height>4.1)):return None
            im.draft('RGB',(1800,1100))
            im.thumbnail((1920,1250),Image.Resampling.LANCZOS,reducing_gap=2)
            x=ImageOps.exif_transpose(im)
            if 'A' in x.getbands() or 'transparency' in x.info:
                out=Image.new('RGB',x.size,'#172238')
                x=x.convert('RGBA')
                out.paste(x,mask=x.getchannel('A'))
            else:out=x.convert('RGB')
            out.save(large,quality=91,subsampling=0)
            out.thumbnail((654,450),Image.Resampling.LANCZOS)
            out.save(small,quality=86)
    name=str(src.relative_to(root)) if src.is_relative_to(root) else src.name
    return dict(large=large.name,small=small.name,source='自选封面' if manual else '视频截帧' if video else '项目图片' if src.is_relative_to(root/'outputs') else '本地图片',file=name)

def file_board(title,kind,documents):
    def safe(text,limit):
        text=''.join(c for c in text if ord(c)>31)
        return html.escape(text if len(text)<=limit else text[:limit-1]+'…')
    cards=[]
    distinct={}
    for item in documents:
        distinct.setdefault(Path(item['file']).name.casefold(),item)
    for i,x in enumerate(list(distinct.values())[:4]):
        f=Path(x['file'])
        suffix=safe(f.suffix[1:].upper() or 'FILE',6)
        size=x['size']
        size_text=f'{size/1048576:.1f} MB' if size>=1048576 else f'{size/1024:.1f} KB'
        y=225+i*102
        cards.append(f'<g transform="translate(60 {y})"><rect width="1080" height="85" rx="15" fill="#1e2c3a"/><rect x="18" y="17" width="100" height="51" rx="10" fill="#18493f"/><text x="68" y="51" font-size="20" text-anchor="middle" fill="#7affdc">{suffix}</text><text x="144" y="52" font-size="26" fill="#f3f6fc">{safe(f.name,28)}</text><text x="1054" y="51" text-anchor="end" font-size="21" fill="#a3b6c9">{size_text}</text></g>')
    if len(distinct)<len(documents):
        cards.append(f'<text x="1138" y="75" text-anchor="end" font-size="22" fill="#9db7c8">{len(documents)} 项成果 · 同名文件仅展示一份</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="1200" height="675"><rect width="1200" height="675" fill="#0f1924"/><g font-family="Microsoft YaHei UI"><text x="64" y="75" fill="#63efc9" font-size="26">{kind}　/　成果文件速览</text><text x="60" y="160" fill="white" font-weight="bold" font-size="46">{safe(title,22)}</text>'+''.join(cards)+'</g></svg>'

def small_art(media,name):
    target=media/(name[:-4]+'-s.jpg')
    if target.exists():return target.name
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QImage,QPainter
    from PySide6.QtSvg import QSvgRenderer
    renderer=QSvgRenderer(QByteArray((media/name).read_bytes()))
    if not renderer.isValid():return name
    img=QImage(576,324,QImage.Format_RGB32)
    img.fill(0x101824)
    paint=QPainter(img)
    paint.setRenderHint(QPainter.Antialiasing,True)
    renderer.render(paint)
    paint.end()
    return target.name if img.save(str(target),'JPG',89) else name

def previews(data,root,shots,files,key,title,kind,documents):
    pics=[]
    media=data/'封面'
    media.mkdir(parents=True,exist_ok=True)
    for _,_,p in shots[:13]:
        try:
            x=picture(data,root,p)
            if x:pics.append(x)
        except Exception:pass
        if len(pics)>=5:break
    if not pics:
        for p,_,_,zone,depth in files:
            if p.suffix.lower() in {'.mp4','.webm','.mov','.mkv','.avi'} and depth==0:
                try:
                    x=picture(data,root,p,True)
                    if x:pics.append(x)
                except Exception:pass
                break
    if not pics:
        name='art4-'+key+'.svg'
        if not (media/name).exists():(media/name).write_text(landscape(key),encoding='utf8')
        pics.append(dict(large=name,small=small_art(media,name),source='生成封面',file='按项目标识生成的风景插画'))
        if documents:
            board=file_board(title,kind,documents)
            info='files-'+hashlib.sha1(board.encode('utf8')).hexdigest()[:20]+'.svg'
            if not (media/info).exists():(media/info).write_text(board,encoding='utf8')
            pics.append(dict(large=info,small=info,source='文件速览',file='按文件名和大小生成的清单'))
    return pics
