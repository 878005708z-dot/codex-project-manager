function replace(p){
 if(!p)return
 const i=all.findIndex(x=>x.id===p.id)
 if(i>=0)all[i]=p
 render()
}
async function save(id,changes,msg){
 const p=await call('save',{id,...changes})
 replace(p)
 if(msg)tell(msg)
}
function progress(v){
 scanning=!!v
 $('#sync').classList.toggle('spin',scanning)
 $('#sync').disabled=scanning
 $('#add').disabled=scanning
 $('#progress').hidden=!scanning
 if(!v)return
 $('#progress').style.setProperty('--pct',Math.max(1,Math.min(100,v.i/Math.max(1,v.total)*100))+'%')
 $('#progress').textContent=v.title+(v.total>1?'　'+v.i+' / '+v.total:'')
}
function load(x){
 if(!D)layout=x.layout||'desk'
 D=x;all=x.library
 syncProbe()
 D.groups=D.groups||[]
 chosen=new Set([...chosen].filter(project))
 if(focus&&!project(focus))focus=''
 render()
}
function slideTo(i){
 banner=i
 const el=$('.hero')
 if(el)el.outerHTML=hero()
}
async function act(el,a,id,v){
 const p=project(id)
 if(a==='window')return host.control(v)
 if(a.startsWith('probe'))return probeAction(a,v)
 if(a==='close')return closeModal()
 if(a==='back')return back()
 if(a==='scan'){
   if(!scanning){scanManual=true;await call('scan');track()}
   return
 }
 if(a==='add'){
   if(scanning){tell('请等这次扫描完成后再添加');return}
   const r=await call('folder')
   if(r?.exists){tell('这个项目已经在库中');openProject(r.exists)}
   if(r?.added){navTo('library');tell('已添加 '+base(r.added));track()}
   return
 }
 if(a==='newProject')return jumpTo('new')
 if(!D)return
 switch(a){
  case 'resume':if(p.mainIds.length===1)await jumpTo('resume',p,p.mainIds[0]);else if(p.mainIds.length)conversationPicker(p);else startHere(p);break
  case 'thread':await jumpTo('resume',p,v);break
  case 'here':startHere(p);break
  case 'hereGo':await jumpTo('here',p);break
  case 'inspect':inspect(id);break
  case 'openThreads':openProject(id);detailTab='threads';render();$('.detailGrid').scrollIntoView({block:'start'});break
  case 'deskPhoto':photo=0;lightbox(p);break
  case 'nav':navTo(v);break
  case 'home':navTo('library');break
  case 'clear':search.value=q='';render(true);break
  case 'grid':case 'list':case 'desk':layout=a;render();await call('layout',{value:a});break
  case 'tab':tab=v;render(true);break
  case 'sort':chooseMenu(el,['智能排序','最近更新','名称顺序','用量最高','最近打开'].map(x=>button('order','',x+(sort===x?ic('check',15):''),'','data-v="'+x+'"')).join(''));break
  case 'manual':await call('location',{what:'manual'});break
  case 'order':sort=v;deskId='';render(true);break
  case 'slide':slideTo(+v);break
  case 'prev':slideTo(banner-1);break
  case 'next':slideTo(banner+1);break
  case 'detail':openProject(id);break
  case 'more':more(id,el);break
  case 'fav':await save(id,{fav:!p.fav},p.fav?'已取消收藏':'已加入收藏');if(modalType==='compareModal')renderComparison();break
  case 'open':await call('open',{id});break
  case 'launch':
   if(!p.ready)return entries(p)
   el.disabled=true
   try{const r=await call('launch',{id});replace(r.project);tell(r.message)}
   finally{el.disabled=false}
   break
  case 'export':{
   const file=await call('export',{id})
   showModal('交接文档已生成',`<div class="exportResult">${ic('doc',35)}<p>${esc(base(file))}</p></div><p class="hint break">${esc(file)}</p><p class="hint">含本机路径和会话摘录，发给他人前请核对内容。</p>`,
    button('copyOutput','copy','复制路径','secondary')+button('docs','folder','打开所在文件夹','primary'))
   modal.dataset.file=file
   break
  }
  case 'storage':case 'docs':await call('location',{what:a==='storage'?'data':'docs'});break
  case 'copyOutput':case 'copyPath':case 'copyThread':
    await call('clipboard',{text:a==='copyPath'?p.path:a==='copyOutput'?modal.dataset.file:v});tell('已复制');break
  case 'entries':entries(p);break
  case 'use':closeModal();await save(id,{pick:p.candidates[+v].key},'已设为启动入口');break
  case 'autoEntry':closeModal();await save(id,{resetEntry:true},'已恢复自动识别');break
  case 'art':art(p);break
  case 'chooseFile':case 'choosePic':{
    const x=await call(a,{id})
    if(x){closeModal();photo=0;replace(x);tell(a==='choosePic'?'封面已更新':'入口已保存')}
    break
  }
  case 'autoArt':case 'useArt':photo=0;closeModal();await save(id,a==='autoArt'?{resetArt:true}:{cover:p.media[+v].large},'封面已更新');break
  case 'photo':photo=+v;render();break
  case 'enlarge':lightbox(p);break
  case 'photoPrev':case 'photoNext':photo=(photo+(a==='photoNext'?1:-1)+p.media.length)%p.media.length;if(focus)render();lightbox(p);break
  case 'edit':edit(p);break
  case 'commit':{
   const form=Object.fromEntries(new FormData($('#editor')))
   await save(id,form,'已保存项目信息');closeModal();break
  }
  case 'detailTab':detailTab=v;render();break
  case 'status':chooseMenu(el,`<div data-id="${id}">${states.map(s=>button('setStatus','',dots(s)+s+(s===p.status?ic('check',15):''),'',`data-v="${s}"`)).join('')}</div>`);break
  case 'setStatus':await save(id,{status:v},'状态已更新为「'+v+'」');break
  case 'item':case 'locate':await call('open',{id,file:p.items[+v].file,reveal:a==='locate'});break
  case 'removeExtra':if(!scanning){await call('removeExtra',{path:D.extra[+v]});track();tell('已取消单独索引，原文件仍然保留')}break
  case 'unassigned':showModal('未分配到项目的会话','<p class="hint">这些会话没有明确的项目目录，已从项目总量中排除。</p>'+threadRows(D.unassigned));break
  case 'method':showModal('Tokens 统计口径',`<div class="about">
   <h3>本地累计值</h3><p>同一会话按 ID 合并日志分段，只取末次有效累计值。按工作目录归入项目，包含关联的子任务和守护会话。父记录中能核对的继承用量已扣除。</p>
   <h3>估算与缺失</h3><p>只剩增量或无法完整核对继承基数的值单独估算。只有索引总量时不推算输入和输出。缺少数据时保留空值。未分配记录不计入项目统计。</p>
   <h3>如何阅读</h3><p>缓存输入已包含在输入中。总量取记录中的 total_tokens。主界面 K、M、B 分别表示千、百万、十亿。数字反映本机留存记录，不能直接换算为账单。</p></div>`);break
  default:await groupAction(el,a,id,v)
 }
}
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-a]')
 pop.hidden=true
 if(e.target===veil)return closeModal()
 if(!el||el.disabled)return
 const id=el.closest('[data-id]')?.dataset.id||focus
 if(el.closest('.card')&&(picking||e.ctrlKey||e.shiftKey)){
  if(e.shiftKey&&picking&&chosen.size){
   const anchor=visibleIds.indexOf([...chosen].at(-1)),end=visibleIds.indexOf(id)
   if(anchor>=0&&end>=0){
     visibleIds.slice(Math.min(anchor,end),Math.max(anchor,end)+1).forEach(x=>chosen.add(x))
     render();return
   }
  }
  pickOne(id);return
 }
 act(el,el.dataset.a,id,el.dataset.v??'').catch(e=>{if($('#toast').hidden)tell(e.message)})
})
document.addEventListener('contextmenu',e=>{
 e.preventDefault()
 const el=e.target.closest('.card')
 if(el&&!picking)more(el.dataset.id,el,e)
})
document.addEventListener('pointerdown',e=>{
 if(!e.target.closest('#popover'))pop.hidden=true
 if(e.button===0&&e.target.closest('.drag')&&!e.target.closest('button,label,input'))host.control('drag')
 if(e.button===0&&e.target.closest('[data-edge]'))host.control('resize'+e.target.dataset.edge)
 if(e.button===3)back()
})
document.addEventListener('dblclick',e=>{
 if(e.target.closest('.drag')&&!e.target.closest('button,label,input'))host.control('max')
})
sc.addEventListener('scroll',()=>pop.hidden=true)
window.addEventListener('resize',()=>pop.hidden=true)
search.addEventListener('input',()=>{
 q=search.value.trim().toLowerCase()
 if(['stats','settings'].includes(mode))mode='library'
 focus='';tab='';render(true)
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){
   if(!pop.hidden)pop.hidden=true
   else if(!veil.hidden&&modalType==='compareModal'&&zoomPair){zoomPair=false;renderComparison()}
   else if(!veil.hidden)closeModal()
   else if(document.activeElement===search&&search.value){search.value=q='';render(true)}
   else back()
   e.preventDefault();return
 }
 if(!veil.hidden){
   if(modalType==='naming'&&e.key==='Enter'&&!e.isComposing)$('[data-a=storeGroup]').click()
   if(modalType==='light'&&e.key.startsWith('Arrow'))act(null,e.key==='ArrowLeft'?'photoPrev':'photoNext',modal.dataset.id)
   if(modalType==='edit'&&e.ctrlKey&&e.key==='Enter')$('[data-a="commit"]').click()
   return
 }
 if(e.ctrlKey&&e.key.toLowerCase()==='n'){e.preventDefault();if(!e.repeat)$('#create').click();return}
 if(e.ctrlKey&&e.key.toLowerCase()==='k'){e.preventDefault();search.focus();search.select();return}
 if(e.key==='F5'){e.preventDefault();$('#sync').click();return}
 if(e.target.closest('input,textarea,select'))return
 if(e.key==='/'&&!focus){e.preventDefault();search.focus()}
 if(e.ctrlKey&&e.key.toLowerCase()==='z'){e.preventDefault();undoBatch();return}
 if(e.ctrlKey&&e.key.toLowerCase()==='a'&&picking&&!focus){e.preventDefault();$('[data-a=selectAll]').click();return}
 if(e.key==='Enter'&&e.target.matches('.card')){if(picking)pickOne(e.target.dataset.id);else if(!e.target.classList.contains('projectRow'))openProject(e.target.dataset.id)}
 if(e.key==='ArrowLeft'&&$('.hero'))slideTo(banner-1)
 if(e.key==='ArrowRight'&&$('.hero'))slideTo(banner+1)
})
$('#windowButtons').innerHTML=['min','max','close'].map((k,i)=>tool('window',k,['最小化','最大化 / 还原','关闭'][i],'data-v="'+(k==='close'?'exit':k)+'"','',15)).join('')
$('#magnifier').innerHTML=ic('search',17)
$('#sync').innerHTML=ic('sync',18)
$('#add').innerHTML=ic('folderPlus',19)
$('#create').innerHTML=ic('plus',21)+'新建项目'
$('#border').innerHTML=['n','s','e','w','ne','nw','se','sw'].map(k=>`<i class="${k}" data-edge="${k}"></i>`).join('')
async function track(){
 const r=await call('status')
 if(r.progress){
   progress(r.progress)
   setTimeout(track,300)
   return
 }
 progress(null)
 if(r.fail){
   if(!D)c.innerHTML=blank('扫描中断',r.fail,button('scan','sync','重新扫描','secondary'))
   tell(r.fail)
 }else if(r.data){
   load(r.data)
   if(scanManual)tell('已更新 '+r.data.library.length+' 个项目'+(r.data.warnings.length?'，请在设置中查看提示':''))
 }
 scanManual=false
}
new QWebChannel(qt.webChannelTransport,async channel=>{
 host=channel.objects.host
 const data=await call('ready')
 if(data)load(data)
 track()
})
