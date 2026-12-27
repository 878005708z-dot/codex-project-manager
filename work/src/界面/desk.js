'use strict'
let deskId='',deskScroll=0
const deskTime=p=>mode==='recent'?lastOpen(p):p.date
const shortDate=t=>{
 if(!t)return '未记录'
 const ts=new Date(t*1000),now=new Date(),prefix=ts.getFullYear()===now.getFullYear()?'':ts.getFullYear()+'.'
 const yesterday=new Date(now);yesterday.setDate(now.getDate()-1)
 if(ts.toDateString()===now.toDateString())return '今天 '+date(t,true).slice(-5)
 if(ts.toDateString()===yesterday.toDateString())return '昨天 '+date(t,true).slice(-5)
 return prefix+String(ts.getMonth()+1).padStart(2,'0')+'.'+String(ts.getDate()).padStart(2,'0')
}
function deskRow(p){
 const selected=chosen.has(p.id),ms=conversations(p),n=ms.length
 const ch=n?(ms.every(t=>t.archived)?'已归档 · '+n+' 条':n+' 条对话'):'无主对话'
 return `<article tabindex="0" role="button" aria-pressed="${picking?selected:deskId===p.id}" data-a="inspect" data-id="${p.id}" class="card projectRow ${selected?'selected':''} ${p.id===deskId?'current':''}">
 ${picking?`<span class="selectionBox">${selected?ic('check',15):''}</span>`:''}
 <div class="rowShot"><img loading="lazy" src="${uri(p.media[0])}" alt="">${!real(p)?`<small>${esc(p.media[0].source)}</small>`:''}</div>
 <div class="rowData"><strong title="${esc(p.title+' · '+p.path)}">${esc(p.title)}</strong>
 <div class="rowMeta"><span title="${date(deskTime(p),true)}">${ic('clock',15)}${shortDate(deskTime(p))}</span><span title="只列可打开的主对话">${ic('chat',15)}${ch}</span>${p.status!=='未标记'?`<span>${dots(p.status)}${p.status}</span>`:''}</div></div>
 <div class="rowOps">${n?chatButton(p,'quickChat',true):''}${fav(p)}${tool('more','more','更多操作')}</div></article>`
}
function inspector(p){
 const chats=conversations(p),m=p.media[0]
 const files=p.items.slice(0,4)
 const chatHead=`<div class="sectionLabel"><h3>关联对话</h3><b>${chats.length}</b><span class="spacer"></span>${p.present?tool('here','plus','在此目录新建对话','', 'hereLink',17):''}${button('openThreads','','查看全部'+ic('forward',13),'subLink')}</div>`
 const chatList=chats.length?chats.slice(0,2).map(t=>conversationLine(p,t)).join(''):`<p class="deskEmpty">${p.threads.length?'仅找到子任务或守护记录。':'未找到关联的主对话。'}${p.present?'可在此目录新聊。':''}</p>`
 const fileList=files.map((item,i)=>`<button data-a="locate" data-v="${i}" title="定位文件 · ${esc(item.file)}">${ic(/\.(?:png|jpe?g|webp)$/i.test(item.file)?'photo':/\.(?:mp4|mov|avi)$/i.test(item.file)?'movie':/\.(?:cmd|html|exe|bat)$/i.test(item.file)?'app':'files',16)}
 <span>${esc(base(item.file))}</span><small>${bytes(item.size)}</small>${ic('folder',15)}</button>`).join('')
 return `<div data-id="${p.id}" class="inspectContents">
 <button data-a="deskPhoto" class="inspectorPhoto" title="查看项目预览"><img src="${uri(m,true)}" alt=""><span>${esc(m.source)}</span>${ic('expand',17)}</button>
 <div class="inspectHeading"><button data-a="detail" title="查看项目详情 · ${esc(p.title)}"><h2>${esc(p.title)}</h2></button>${fav(p,'miniBorder') }${tool('more','more','更多操作','','miniBorder')}</div>
 <p title="${esc(p.desc)}" class="deskDesc">${esc(p.desc)}</p>
 <div class="inspectActions">${chatButton(p)}${outputButton(p)}</div>
 ${chatHead}<div class="chatList">${chatList}</div>
 <div class="sectionLabel"><h3>项目成果</h3><b>${p.count}</b><span class="spacer"></span>
 <small title="整个项目的可核实用量，不按文件拆分">${p.usage[0]!=null?'共 '+amount(p.usage[0])+' Tokens':p.estimated?'约 '+amount(p.estimated)+' Tokens':'用量未记录'}</small></div>
 ${fileList?`<div class="deskFiles">${fileList}</div>`:'<p class="deskEmpty">暂未发现独立的交付文件。</p>'}
 <div class="inspectLinks">${button('detail','','项目详情'+ic('forward',14),'subLink')}<span class="spacer"></span>${tool('open','folder','打开项目目录',p.present?'':'disabled') }${tool('edit','pen','编辑项目信息') }${tool('export','export','生成交接文档') }</div>
 </div>`
}
function inspect(id,scroll=false){
 const target=project(id)
 if(!target||!$('.deskRows'))return
 deskId=id
 for(const el of $$('.projectRow')){
  const on=el.dataset.id===id
  el.classList.toggle('current',on)
  if(!picking)el.setAttribute('aria-pressed',String(on))
  if(on&&scroll)el.scrollIntoView({block:'nearest'})
 }
 const box=$('#inspector')
 box.innerHTML=inspector(target)
 box.scrollTop=0
}
function deskPage(items,tabs,list,empty){
 if(!visibleIds.includes(deskId))deskId=visibleIds[0]||''
 const p=project(deskId)
 const filters=['',...tabs].map(k=>`<button class="filter ${k===tab?'on':''}" data-a="tab" data-v="${k}">${k?ic(symbols[kinds.indexOf(k)],15):''}${k||'全部'}<small>${k?list.filter(p=>p.kind===k).length:list.length}</small></button>`).join('')
 c.classList.add('studio')
 c.innerHTML=`<section class="deskMain">
 <div id="filters"><div class="categoryStrip">${filters}</div></div>
 <div class="deskTools"><button class="sort" data-a="sort">${ic('sort',16)}${sort}${ic('down',14)}</button>
 <div class="spacer"></div>${button('pickMode','select',picking?'取消多选':'多选','pickMode '+(picking?'enabled':''),'',16)}
 ${viewButtons()}</div>
 <div class="deskRows cards ${picking?'picking':''}">${items.length?items.map(deskRow).join(''):empty}</div>
 </section><aside id="inspector">${p?inspector(p):`<div class="noInspect">${ic('desk',31)}<p>选择项目后在此查看对话与成果</p></div>`}</aside>`
 const rows=$('.deskRows')
 rows.scrollTop=deskScroll
 rows.addEventListener('scroll',()=>{deskScroll=rows.scrollTop;pop.hidden=true})
 $('#inspector').addEventListener('scroll',()=>pop.hidden=true)
 const strip=$('.categoryStrip')
 strip.addEventListener('wheel',e=>{if(e.deltaY&&strip.scrollWidth>strip.clientWidth){e.preventDefault();strip.scrollLeft+=e.deltaY}},{passive:false})
 const on=strip.querySelector('.on')
 if(on)strip.scrollLeft=Math.max(0,on.offsetLeft+on.offsetWidth-strip.clientWidth)
}
function viewButtons(){
 const views=[['desk','desk','三栏视图'],['grid','grid','封面视图'],['list','list','列表视图']]
 const current=layout==='desk'&&activeGroup()?'grid':layout
 return '<div class="layout">'+views.filter(v=>!activeGroup()||v[0]!=='desk').map(([a,i,title])=>tool(a,i,title,'',current===a?'on':'',17)).join('')+'</div>'
}
document.addEventListener('keydown',e=>{
 if(!$('.deskRows')||!veil.hidden||!pop.hidden||picking||e.ctrlKey||e.altKey||e.target.closest('input,textarea,select,button'))return
 if(['ArrowUp','ArrowDown'].includes(e.key)){
   e.preventDefault()
   const i=visibleIds.indexOf(deskId)+(e.key==='ArrowDown'?1:-1)
   if(visibleIds[i])inspect(visibleIds[i],true)
 }
 if(e.key==='Enter'&&deskId){e.preventDefault();openProject(deskId)}
})
document.addEventListener('dblclick',e=>{
 const card=e.target.closest('.projectRow')
 if(card&&!picking&&!e.target.closest('button'))openProject(card.dataset.id)
})
