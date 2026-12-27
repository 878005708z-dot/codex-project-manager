'use strict'
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)]
const esc=v=>String(v??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]))
const amount=v=>v==null?'—':v.toLocaleString('en-US')
const short=v=>v==null?'—':v>=1e9?(v/1e9).toFixed(2)+'B':v>=1e6?(v/1e6).toFixed(2)+'M':v>=1e3?(v/1e3).toFixed(1)+'K':String(v)
const bytes=v=>v>=1048576?(v/1048576).toFixed(1)+' MB':v>=1024?Math.ceil(v/1024)+' KB':v+' B'
const date=(ts,time=false)=>{if(!ts)return '未记录';let x=new Date(ts*1000),z=n=>String(n).padStart(2,'0');return `${x.getFullYear()}.${z(x.getMonth()+1)}.${z(x.getDate())}${time?'  '+z(x.getHours())+':'+z(x.getMinutes()):''}`}
const kinds=['游戏','应用','网页','视频','设计','文档','其他'],symbols=['game','app','web','movie','photo','doc','box']
const ki=(p,n)=>ic(symbols[kinds.indexOf(p.kind)]||'box',n)
const states=['进行中','已完成','待开发','烂尾','未标记']
const dots=s=>`<i class="dot st${states.indexOf(s)}"></i>`
const sources={log:'累计日志',index:'索引总量',fork:'已扣除继承',reset:'累计重置',estimated:'估算',uncertain:'分支待核对',missing:'缺少数据'}
const c=$('#content'),sc=$('#scroll'),search=$('#search'),pop=$('#popover'),modal=$('#modal'),veil=$('#veil')
let host,D,all=[],mode='library',tab='',q='',sort='智能排序',layout='grid',focus='',banner=0,photo=0,detailTab='items',savedScroll=0,scanning=false,searchMode='',modalType='',tipTimer,scanManual=false
const project=k=>all.find(p=>p.id===k)
const uri=(m,big=false)=>D.mediaURL+encodeURIComponent(big?m.large:m.small)
const real=p=>!['生成封面','文件速览'].includes(p.media[0].source)
const base=s=>s.split(/[\\/]/).pop()
const button=(a,icon,label='',cls='',data='',size=17)=>`<button data-a="${a}" class="${cls}" ${data}>${icon?ic(icon,size):''}${label}</button>`
const tool=(a,icon,label,data='',cls='',size=18)=>button(a,icon,'','tool '+cls,`title="${esc(label)}" aria-label="${esc(label)}" ${data}`,size)
const fav=(p,cls='')=>tool('fav','star',p.fav?'取消收藏':'加入收藏','data-id="'+p.id+'"',cls+(p.fav?' gold':''),19)
const sum=(xs,f)=>xs.reduce((a,x)=>a+(f(x)||0),0)
function tell(s,action=''){
 clearTimeout(tipTimer)
 const n=$('#toast')
 n.innerHTML=ic('info',17)+'<span>'+esc(s)+'</span>'+action
 n.hidden=false
 tipTimer=setTimeout(()=>n.hidden=true,action?6500:3350)
}
function call(action,v={}){
 return new Promise((ok,no)=>host.call(action,JSON.stringify(v),raw=>{
   let x=JSON.parse(raw)
   if(x.ok)ok(x.data)
   else{tell(x.error);no(new Error(x.error))}
 }))
}
function header(){
 const title=focus?'项目详情':({library:'项目库',run:'可启动',star:'我的收藏',recent:'最近打开',all:'全部记录',groups:'项目合集',stats:'用量统计',settings:'扫描与设置'}[mode]||mode)
 const back=focus||setKey||['stats','settings'].includes(mode)
 $('#breadcrumb').innerHTML=(back?tool('back','back','返回  Esc'):'')+'<h1>'+esc(title)+'</h1>'
}
function nav(){
 if(!D)return
 const navitem=(k,i,label,n)=>`<button class="navbtn ${mode===k?'active':''}" data-a="nav" data-v="${k}">${i?ic(i,18):dots(k)}<span>${label}</span><b>${n}</b></button>`
 $('#nav').innerHTML=` ${navitem('library','layers','项目库',all.filter(p=>p.has||p.own||p.origin=='手动添加').length)}${navitem('groups','library','项目合集',D.groups.length)}${navitem('run','run','可启动',all.filter(p=>p.ready).length)}${navitem('star','star','我的收藏',all.filter(p=>p.fav).length)}${navitem('recent','clock','最近打开',all.filter(lastOpen).length)}${navitem('all','archive','全部记录',all.length)}
 <div class="subhead second">项目状态</div>${states.map(s=>navitem(s,'',s,all.filter(p=>p.status==s).length)).join('')}`
 const total=sum(all,p=>p.usage[0])
 $('#lower').innerHTML=navitem('stats','chart','用量统计',total?short(total):'—')+navitem('settings','settings','扫描与设置','')+`<button class="navbtn" data-a="manual">${ic('info',18)}<span>使用说明</span><b>v2.3</b></button>`
 header()
}
function monthly(){
 const groups={}
 for(const p of all)for(const t of p.threads)if(t.usage[0]&&t.method!=='estimated'){
  const k=date(t.date).slice(0,7)
  groups[k]=(groups[k]||0)+t.usage[0]
 }
 return Object.entries(groups).sort().slice(-12)
}
function pool(){
 const group=activeGroup()
 const ids=new Set(group?.ids||[])
 const baseMode={library:p=>p.has||p.own||p.origin==='手动添加',groups:p=>ids.has(p.id),run:p=>p.ready,star:p=>p.fav,recent:lastOpen,all:p=>true}[mode] || (p=>p.status===mode)
 const words=queryWords(q)
 return all.filter(p=>(q&&mode==='library'||baseMode(p))&&matches(p,words))
}
function featureList(){
 const priority=p=>(p.fav?30:0)+(p.media[0].source==='自选封面'?12:0)+(p.kind==='游戏'?6:0)+(/壁纸|海报|主镜|全景|poster|hero|cover/i.test(p.media[0].file)?6:0)+(p.media.length>=2?2:0)+(p.date/86400)*.035
 const xs=all.filter(p=>real(p)&&p.ready)
 const list=xs.sort((a,b)=>priority(b)-priority(a)).filter((p,i,l)=>l.findIndex(t=>t.title===p.title)===i)
 return list.slice(0,6)
}
function hero(){
 const list=featureList()
 if(!list.length)return ''
 banner=(banner+list.length)%list.length
 const p=list[banner],title=p.title.split(' · '),compact=title.length==2&&title[0].length>title[1].length&&title[1].length<10
 const name=compact?title[1]:p.title
 const desc=compact?title[0]:(p.desc.startsWith(p.title+' · ')?p.desc.slice(p.title.length+3):p.desc)
 return `<div class="hero" data-id="${p.id}" data-a="detail">
 <img src="${uri(p.media[0],true)}" class="heroPic"><div class="heroShade"></div>
 <div class="heroCopy"><div class="kicker">${ic('sparkle',16)}${p.mainIds.length?'继续创作':'精选项目'}<i></i>${ki(p,16)}${p.kind}</div>
 <h2 class="${name.length>14?'long':''}" title="${esc(p.title)}">${esc(name)}</h2>
 <p>${esc(desc)}</p>
 <div class="actions">${chatButton(p)}${outputButton(p,'glass')}${fav(p,'glass')}</div></div>
 <div class="heroNav">${tool('prev','back','上一项','','round',16)}<div class="heroStrip">${list.map((x,i)=>`<button class="previewTick ${i===banner?'on':''}" data-a="slide" data-v="${i}" title="${esc(x.title)}" aria-label="${esc(x.title)}"><img src="${uri(x.media[0])}"></button>`).join('')}</div>${tool('next','forward','下一项','','round',16)}</div></div>`
}
function sortList(list){
 if(mode==='recent'&&sort==='智能排序')return list.sort((a,b)=>lastOpen(b)-lastOpen(a))
 if(sort==='智能排序'){
  const rank=p=>(p.fav?90:0)+(layout==='desk'&&lastOpen(p)?40+lastOpen(p)/1e9:0)-(p.own?12:0)+(real(p)?18:0)+(p.ready?9:0)+(p.has?3:0)+(p.date/86400)*.045
  list.sort((a,b)=>rank(b)-rank(a))
  const seen=new Set(),tail=[]
  list=list.filter(p=>{
   const id=p.title.split(' · ')[0]
   if(seen.has(id)){tail.push(p);return false}seen.add(id);return true
  }).concat(tail)
 }else if(sort==='最近更新')list.sort((a,b)=>b.date-a.date)
 else if(sort==='名称顺序')list.sort((a,b)=>a.title.localeCompare(b.title,'zh-CN'))
 else if(sort==='用量最高')list.sort((a,b)=>(b.usage[0]??-1)-(a.usage[0]??-1))
 else if(sort==='最近打开')list.sort((a,b)=>lastOpen(b)-lastOpen(a))
 return list
}
function tokenText(p){return p.usage[0]!=null?short(p.usage[0]):p.estimated?'约 '+short(p.estimated):'未记录'}
function card(p){
 const m=p.media[0],src=!real(p),sel=chosen.has(p.id)
 return `<article tabindex="0" role="button" data-a="detail" data-id="${p.id}" class="card ${sel?'selected':''}" aria-pressed="${sel}">${picking?`<span class="selectionBox">${sel?ic('check',15):''}</span>`:''}
 <div class="cover"><img loading="lazy" decoding="async" src="${uri(m)}" alt=""><span class="type">${ki(p,14)}${p.kind}</span>${src?'<span class="generated">'+esc(m.source)+'</span>':''}
 ${fav(p,'floatFav')}<div class="hoverActions">${chatButton(p,'primary small')}${p.ready?tool('launch','play','启动成果 '+p.title,'','glass fastPlay',18):''}</div></div>
 <div class="body"><div class="titleLine"><strong title="${esc(p.title)}">${esc(p.title)}</strong>${tool('more','more','更多操作','','more',17)}</div>
 ${activeGroup()?`<div class="dirHint" title="${esc(p.path)}">${ic('folder',13)}<span>${esc(p.path.split(/[\\/]/).slice(-2).join(' / '))}</span></div>`:''}
 <div class="meta">${p.status!=='未标记'?`<span class="status">${dots(p.status)}${p.status}</span>`:`<span>${date(mode==='recent'?lastOpen(p):p.date)}</span>`}
 <span class="spacer"></span><span title="${p.usage[0]==null?'暂无可核实用量':amount(p.usage[0])+' Tokens'}">${ic('token',13)}${tokenText(p)}</span></div></div>
 ${layout==='list'?`<span class="listKind">${ki(p,16)}${p.kind}</span><span class="listDate">${date(p.date)}</span><span class="listStatus">${dots(p.status)}${p.status}</span>${fav(p)}${chatButton(p,'listChat',true)}${p.ready?button('launch','play','启动','small secondary'):button('detail','','详情','small secondary')}${tool('more','more','更多操作')}`:''}</article>`
}
function blank(title,desc,action=''){
 return `<div class="blank">${ic('box',38)}<strong>${esc(title)}</strong><p>${esc(desc)}</p>${action}</div>`
}
function gallery(){
 let list=pool()
 const tabs=kinds.filter(x=>list.some(p=>p.kind===x))
 if(!tabs.includes(tab))tab=''
 const items=sortList(list.filter(p=>!tab||p.kind===tab))
 const spotlight=layout==='grid'&&!picking&&!tab&&!q&&mode==='library'&&sort==='智能排序'
 const slide=spotlight?hero():''
 if(slide&&items.length>8){
  const selected=featureList()[banner]
  const i=items.indexOf(selected)
  if(i>=0&&i<4&&!selected.fav)items.splice(6,0,...items.splice(i,1))
 }
 visibleIds=items.map(p=>p.id)
 const navs=['',...tabs].map(k=>`<button class="filter ${tab===k?'on':''}" data-a="tab" data-v="${k}">${k||'全部'}${tab===k?'<small>'+items.length+'</small>':''}</button>`).join('')
 const controls=`<div id="filters"><div class="tabs">${navs}</div><div class="spacer"></div>
 ${button('pickMode','select',picking?'取消多选':'多选','pickMode '+(picking?'enabled':''),'',16)}
 <button class="sort" data-a="sort">${ic('sort',16)}${sort}${ic('down',13)}</button>
 ${viewButtons()}</div>`
 const empty=q?blank('没有匹配的项目','也可以尝试目录名、会话标题或成果文件名。',button('clear','','清除搜索','secondary')):mode==='star'?blank('还没有收藏','点击项目封面上的星标，把喜欢的作品留在这里。',button('home','','浏览项目库','secondary')):mode==='recent'?blank('还没有打开记录','从这里打开 Codex 对话或启动成果后，就能在这里找到最近记录。',button('home','','浏览项目库','secondary')):blank('这里暂时没有项目','可以在项目详情或右键菜单中更改项目状态。',button('home','','浏览项目库','secondary'))
 if(layout==='desk'&&!activeGroup()){deskPage(items,tabs,list,empty);return}
 const intro=activeGroup()?collectionHeader(activeGroup()):''
 c.innerHTML=intro+slide+(q?`<div class="results">搜索 “${esc(search.value.trim())}” <span>找到 ${list.length} 项${mode==='library'?' · 含全部记录':''}</span></div>`:'')+controls+(items.length ? `<div class="cards ${layout==='desk'?'grid':layout} ${picking?'picking':''}">${items.map(card).join('')}</div><div class="foot">已显示 ${items.length} 个项目</div>`:(activeGroup()&&!q?blank('这个合集还没有可用项目','用上方的「添加项目」从库中添加成员。'):empty))
}
function render(reset=false){
 if(!D)return
 if(setKey&&!activeGroup())setKey=''
 if(reset&&!focus)deskScroll=0
 c.classList.remove('studio')
 let y=reset?0:sc.scrollTop
 visibleIds=[]
 nav()
 if(focus&&project(focus))detail(project(focus))
 else if(mode==='groups'&&!setKey)groupPage()
 else if(mode==='stats')stats()
 else if(mode==='settings')settings()
 else gallery()
 sc.scrollTop=y
 selectionBar()
}
function navTo(next){
 stopPicking();setKey='';deskId=''
 mode=next;tab='';search.value=q='';focus='';sort='智能排序';closeModal();render(true)
}
function openProject(id){
 if(!project(id))return
 if(!focus)savedScroll=sc.scrollTop
 focus=id;photo=0;detailTab='items';render(true)
}
function back(){
 if(!veil.hidden){closeModal();return}
 if(focus){focus='';render();sc.scrollTop=savedScroll}
 else if(picking){stopPicking();render()}
 else if(q){search.value=q='';render(true)}
 else if(setKey){openGroup('')}
 else if(mode!=='library')navTo('library')
 else if(tab){tab='';render(true)}
}
function chooseMenu(anchor,html,event){
 pop.innerHTML=html;pop.hidden=false
 const r=anchor.getBoundingClientRect(),h=pop.offsetHeight,w=pop.offsetWidth
 let x=event?event.clientX:r.right-w,y=event?event.clientY:r.bottom+6
 if(y+h>innerHeight-8)y=event?innerHeight-h-8:r.top-h-6
 Object.assign(pop.style,{top:Math.max(6,y)+'px',left:Math.max(6,Math.min(x,innerWidth-w-8))+'px'})
}
function more(id,el,event){
 const p=project(id)
 chooseMenu(el,`<div data-id="${id}">${p.mainIds.length?button('resume','chat',p.mainIds.length>1?'选择对话':'回到对话'):''}${p.present?button('here','plus','在此目录新建对话'):''}${p.ready?button('launch','play','启动成果'):''}<hr>${button('detail','box','项目详情') }${button('fav','star',p.fav?'取消收藏':'加入收藏')}${button('addTo','layers','加入合集') }${button('selectOne','select','多选项目') }${button('open','folder','打开目录')}<hr>
 ${states.map(s=>button('setStatus','',dots(s)+s+(s===p.status?ic('check',15):''),'',`data-v="${s}"`)).join('')}<hr>${button('edit','pen','编辑信息') }${button('export','export','生成交接文档')}</div>`,event)
}
