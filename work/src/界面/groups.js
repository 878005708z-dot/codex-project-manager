Object.assign(glyphs,{
 layers:'<path d="M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5"/>',
 select:'<rect x="3" y="3" width="18" height="18" rx="4"/><path d="m7.5 12 3.5 3.5 6-7"/>',
 compare:'<path d="M12 2v20M8 5H3v14h5M16 5h5v14h-5"/>',
 undo:'<path d="m9 4-6 6 6 6M3 10h11a7 7 0 0 1 7 7v2"/>',
 stack:'<path d="M3 8h18v13H3zM5 5h14M8 2h8"/>',
 remove:'<path d="M5 12h14"/>',
 swap:'<path d="M3 8h17l-4-4m5 12H4l4 4"/>'
})
let setKey='',chosen=new Set(),picking=false,visibleIds=[],pickerIds=[],zoomPair=false,comparePair=[],pictureAt=[0,0],splitView=false,splitPosition=500
const activeGroup=()=>mode==='groups'&&setKey?D.groups.find(g=>g.id===setKey):null
const members=g=>g.ids.map(project).filter(Boolean)
const coverScore=p=>Number(real(p))*8+Number(['项目图片','自选封面'].includes(p.media[0].source))*3+Number(p.fav)*8+Number(p.media.length>1)
const coverSort=g=>members(g).sort((a,b)=>coverScore(b)-coverScore(a)||b.date-a.date)
const queryWords=t=>t.normalize('NFKC').toLowerCase().split(/\s+/).filter(Boolean)
function matches(p,words){
 if(!words.length)return true
 if(!p.searchText){
   const stamp=new Date(p.date*1000)
   p.searchText=[p.title,p.autoTitle,p.desc,p.path,p.note,p.next,p.kind,p.status,p.ready?'可启动':'',p.fav?'收藏':'',date(p.date),stamp.getFullYear()+'年'+(stamp.getMonth()+1)+'月'+stamp.getDate()+'日',...p.items.map(t=>t.file),...p.threads.map(t=>t.title+' '+t.id+' '+t.goal),...D.groups.filter(g=>g.ids.includes(p.id)).map(g=>g.name)].join(' ').normalize('NFKC').toLowerCase()
 }
 return words.every(w=>p.searchText.includes(w))
}
function groupCard(g){
 const ps=coverSort(g),imgs=ps.filter(real)
 const art=(imgs.length?imgs:ps).slice(0,3)
 const sumTok=sum(ps,p=>p.usage[0]),known=ps.filter(p=>p.usage[0]!=null).length
 return `<button class="groupCard" data-a="openGroup" data-v="${g.id}">
 <div class="groupPictures count${art.length}">${art.map(p=>`<img loading="lazy" src="${uri(p.media[0])}" alt="">`).join('')||ic('layers',42)}
 <span>${ic('stack',14)}${ps.length} 个项目</span>${!imgs.length&&ps.length?'<small>生成预览</small>':''}</div>
 <div class="groupCaption"><div><b>${esc(g.name)}</b><small>${ps.length?ps.filter(p=>p.ready).length+' 个可启动　·　'+(known?short(sumTok)+' Tokens'+(known<ps.length?'（部分）':''):'用量未记录'):'添加项目开始整理'}</small></div>${ic('forward',17)}</div></button>`
}
function groupPage(){
 const words=queryWords(q)
 const groups=D.groups.filter(g=>!q||words.every(w=>g.name.toLowerCase().includes(w))||members(g).some(p=>matches(p,words)))
 const mine=groups.filter(g=>!g.auto),smart=groups.filter(g=>g.auto)
 c.innerHTML=`<div class="collectionTop"><div><h2>我的合集 <span>${mine.length}</span></h2><p>同一个项目可以放入多个合集，原文件和用量保持独立。</p></div>
 <div class="actions">${D.canUndo?tool('undo','undo','撤销上次整理 · Ctrl Z'):''}${button('newGroup','plus','新建合集','primary small')}</div></div>
 ${mine.length?`<div class="groupTiles">${mine.map(groupCard).join('')}</div>`:''}
 ${smart.length?`<div class="collectionTop suggests"><div><h2>${ic('sparkle',17)} 推荐合集 <span>${smart.length}</span></h2><p>根据项目名和成果文件名归组，打开后可挑选两项对比。</p></div></div><div class="groupTiles">${smart.map(groupCard).join('')}</div>`:''}
 ${!groups.length?blank(q?'没有匹配的合集':'等待你创建第一个合集',q?'试试其他名称或项目关键词。':'也可从项目库右键添加，或多选后批量加入。'):''}`
}
function openGroup(id){
 stopPicking()
 setKey=id;mode='groups';tab='';search.value=q='';focus='';sort=id?'最近更新':'智能排序';closeModal();render(true)
}
function collectionHeader(g){
 const ps=members(g),hero=coverSort(g)[0],total=sum(ps,p=>p.usage[0]),known=ps.filter(p=>p.usage[0]!=null).length
 return `<section class="collectionHead">
 ${hero?`<img src="${uri(hero.media[0],true)}">`:''}
 <div class="collectionText"><small>${ic(g.auto?'sparkle':'layers',15)}${g.auto?'推荐合集':'我的合集'}</small><h2 title="${esc(g.name)}">${esc(g.name)}</h2>
 <p>${ps.length} 个项目<span>·</span>${ps.filter(p=>p.ready).length} 个可启动<span>·</span><span title="有可核实用量的项目 ${known} 个">${known?amount(total)+' Tokens':'暂无可核实用量'}${known&&known!==ps.length?'（部分）':''}</span></p></div>
 <div class="actions">${ps.length>=2?button('pairGroup','compare','对比项目','primary small'):''}
 ${g.auto?button('cloneGroup','plus','存为我的合集','glass small'):button('addMembers','plus','添加项目','glass small')+tool('groupMenu','more','管理合集','','glass groupMore')}</div></section>`
}
function stopPicking(){picking=false;chosen.clear()}
function pickOne(id){
 if(!project(id))return
 if(!picking){picking=true;chosen.add(id);render();return}
 if(chosen.has(id))chosen.delete(id);else chosen.add(id)
 for(const el of $$('.card')){
   const val=chosen.has(el.dataset.id)
   el.classList.toggle('selected',val)
   el.setAttribute('aria-pressed',String(val))
   const box=el.querySelector('.selectionBox')
   if(box)box.innerHTML=val?ic('check',15):''
 }
 selectionBar()
}
function selectionBar(){
 const bar=$('#selection')
 bar.hidden=!picking||!!focus
 sc.classList.toggle('batching',!bar.hidden)
 if(bar.hidden){bar.innerHTML='';return}
 const n=chosen.size,disabled=n?'':'disabled',group=activeGroup()
 const full=visibleIds.length&&visibleIds.every(i=>chosen.has(i))
 const countHere=visibleIds.filter(i=>chosen.has(i)).length
 bar.innerHTML=`<strong title="其中 ${countHere} 项在当前筛选内">已选 ${n} 项</strong>
 ${button('selectAll','',full?'取消本页全选':'全选当前','flat',visibleIds.length?'':'disabled')}<i></i>
 ${button('compare','compare','对比','',n===2?'':'disabled title="请选择两个项目"')}
 ${button('bulkStatus','bookmark','状态','',disabled)}${button('bulkFav','star','收藏','',disabled)}
 ${button('addTo','layers','加入合集','',disabled)}
 ${group&&!group.auto?tool('dropSelected','remove','移出当前合集',disabled):''}
 ${tool('endPick','close','结束多选 · Esc')}`
}
async function organize(values,msg,openNew=false){
 const next=await call('organize',values)
 stopPicking();closeModal()
 if(openNew){mode='groups';setKey=next.groups[0].id;tab='';focus='';q=search.value='';sort='最近更新'}
 if(mode==='groups'&&setKey&&!next.groups.some(g=>g.id===setKey))setKey=''
 load(next)
 if(openNew)sc.scrollTop=0
 tell(msg,next.canUndo?button('undo','undo','撤销','flat'):'')
}
function undoBatch(){
 if(D?.canUndo)return organize({op:'undo'},'已撤销上次整理')
 tell('当前没有可以撤销的整理操作')
}
function nameDialog(action,ids=[],initial=''){
 pickerIds=[...ids]
 const isEdit=action==='rename'
 showModal(isEdit?'重命名合集':'新建合集',`<label class="fieldName">合集名称<input id="groupName" value="${esc(initial)}" maxlength="36" placeholder="例如　我的互动作品" autocomplete="off"></label><p class="hint">${isEdit?'只修改合集名称。':ids.length?'将加入 '+ids.length+' 个项目。':'创建后可以从项目库中添加成员。'}</p>`,
 button('close','','取消','secondary')+button('storeGroup','check',isEdit?'保存名称':'创建合集','primary',`data-v="${action}"`),'naming')
 $('#groupName').focus();$('#groupName').select()
}
function addTo(ids){
 pickerIds=[...ids]
 const gs=D.groups.filter(g=>!g.auto)
 if(!gs.length)return nameDialog('create',pickerIds)
 showModal('加入合集',`<p class="explain">已选择 ${ids.length} 个项目。重复的成员只会保留一次。</p>${gs.map(g=>{
 const have=ids.every(i=>g.ids.includes(i))
 return button('putIn','layers',esc(g.name)+'<span class="spacer"></span><small>'+(have?'已加入':members(g).length+' 个项目')+'</small>','entry',`data-v="${g.id}" ${have?'disabled':''}`)
 }).join('')}`,button('newWith','plus','新建合集','primary'),'addDialog')
}
function memberRows(){
 const g=activeGroup(),terms=queryWords($('#memberSearch').value)
 const ps=all.filter(p=>!g.ids.includes(p.id)&&matches(p,terms)).sort((a,b)=>Number(b.has)-Number(a.has)||b.date-a.date)
 $('#memberList').innerHTML=ps.map(p=>`<label class="member"><input type="checkbox" data-k="${p.id}" ${pickerIds.includes(p.id)?'checked':''}><img loading="lazy" src="${uri(p.media[0])}"><div><strong>${esc(p.title)}</strong><small>${p.kind} · ${date(p.date)} · ${esc(base(p.path))}</small></div></label>`).join('')||'<p class="hint">没有符合条件的其他项目</p>'
}
function addMembers(){
 pickerIds=[]
 showModal('添加到「'+activeGroup().name+'」',`<input id="memberSearch" placeholder="搜索标题、文件、日期" autocomplete="off"><div id="memberList"></div>`,button('close','','取消','secondary')+button('commitMembers','plus','添加 0 项','primary','disabled'),'memberPicker')
 memberRows();$('#memberSearch').focus()
}
function showCompare(ids){
 comparePair=ids.slice(0,2)
 if(comparePair.length!==2||!comparePair.every(project))return
 pictureAt=[0,0];splitView=false;splitPosition=500;zoomPair=false
 renderComparison()
}
function renderComparison(){
 const pair=comparePair.map(project)
 const media=pair.map((p,i)=>p.media[pictureAt[i]]||p.media[0])
 const idxs=activeGroup()?.ids||visibleIds
 const pool=Array.from(new Set([...comparePair,...idxs])).map(project).filter(Boolean)
 const sides=pair.map((p,i)=>{
  const m=media[i]
  return `<div class="compareSide"><div class="sideTop"><span class="ab">${i?'B':'A'}</span>
  <select class="compareSelect" data-side="${i}" aria-label="切换第 ${i+1} 个项目">${pool.map(x=>`<option value="${x.id}" ${x===p?'selected':''} ${x===pair[1-i]?'disabled':''}>${esc(x.title)}　·　${date(x.date)}　·　${esc(base(x.path))}</option>`).join('')}</select></div>
  ${splitView?'':`<div class="frame"><img src="${uri(m,true)}"><span>${esc(m.source)}</span></div>`}
  <div class="compareThumbs">${p.media.map((a,j)=>`<button data-a="cmpPic" data-v="${i}-${j}" title="${esc(a.file)}" class="${j===pictureAt[i]?'on':''}"><img src="${uri(a)}"></button>`).join('')}</div>
  <div class="compareMeta"><span>${ki(p,15)} ${p.kind} · ${p.status}</span><span>${p.count} 项成果</span><span>${p.usage[0]!=null?amount(p.usage[0])+' Tokens':'缺少核实用量'}</span></div>
  <div class="compareFoot" data-id="${p.id}"><small title="${esc(p.path)}">${esc(p.choice?.file||p.reason||base(p.path))}</small>${fav(p)}${button('cmpDetail','','查看详情','secondary small')}</div></div>`
 }).join('')
 const compare=splitView?`<div class="splitFrame" style="--cut:${splitPosition/10}%"><img src="${uri(media[1],true)}"><img class="before" src="${uri(media[0],true)}"><div class="handle"><i>‹ ›</i></div><b>A · ${esc(media[0].source)}</b><b>B · ${esc(media[1].source)}</b><input id="slider" type="range" min="0" max="1000" value="${splitPosition}" aria-label="拖动查看两侧预览"></div>`:''
 const titleBar=`<div class="comparisonTools">${button('cmpMode','grid','并排','small '+(!splitView?'current':''),'data-v="sides"') }${button('cmpMode','compare','滑动','small '+(splitView?'current':''),'data-v="split"') }${tool('cmpSwap','swap','交换左右项目')}${button('cmpZoom',zoomPair?'stack':'expand',zoomPair?'显示信息':'放大看图','small '+(zoomPair?'current':''))}</div>`
 showModal('项目对比',compare+'<div class="twoSides">'+sides+'</div>','','compareModal')
 modal.classList.toggle('zoomPair',zoomPair)
 $('.compareModal .dialogHead h2').insertAdjacentHTML('afterend',titleBar)
}
document.addEventListener('input',e=>{
 const el=e.target
 if(el.id==='memberSearch')memberRows()
 if(el.id==='slider'){splitPosition=+el.value;el.parentElement.style.setProperty('--cut',splitPosition/10+'%')}
})
document.addEventListener('change',e=>{
 const el=e.target
 if(el.matches('.compareSelect')){
  const i=Number(el.dataset.side);comparePair[i]=el.value;pictureAt[i]=0;renderComparison()
 }
 if(el.matches('.member input')){
  const id=el.dataset.k
  pickerIds=el.checked?[...pickerIds,id]:pickerIds.filter(k=>k!==id)
  const b=$('[data-a=commitMembers]')
  b.disabled=!pickerIds.length;b.innerHTML=ic('plus',16)+'添加 '+pickerIds.length+' 项'
 }
})
async function groupAction(el,a,id,v){
 const g=activeGroup(),ids=[...chosen],n=chosen.size
 switch(a){
 case 'openGroup':openGroup(v);break
 case 'newGroup':nameDialog('create');break
 case 'cloneGroup':nameDialog('create',members(g).map(x=>x.id),g.name);break
 case 'newWith':nameDialog('create',pickerIds);break
 case 'groupMenu':chooseMenu(el,button('renameGroup','pen','修改名称')+button('delGroup','remove','删除合集'));break
 case 'renameGroup':nameDialog('rename',[],g.name);break
 case 'delGroup':showModal('删除这个合集？','<p>将移除「'+esc(g.name)+'」的分组记录。项目文件、标记和其他合集都会保留。</p>',button('close','','取消','secondary')+button('confirmDelete','','删除合集','primary'));break
 case 'confirmDelete':await organize({op:'delete',group:g.id},'已移除合集');break
 case 'storeGroup':await organize({op:v,group:v==='rename'?g.id:'',name:$('#groupName').value,ids:pickerIds},v==='create'?'已创建合集':'合集已改名',v==='create');break
 case 'addTo':addTo(picking&&!focus?ids:[id]);break
 case 'putIn':await organize({op:'add',group:v,ids:pickerIds},'项目已加入合集');break
 case 'addMembers':addMembers();break
 case 'commitMembers':await organize({op:'add',group:g.id,ids:pickerIds},'已添加 '+pickerIds.length+' 个项目');break
 case 'dropSelected':await organize({op:'remove',group:g.id,ids},'已从合集移出 '+n+' 个项目');break
 case 'pickMode':if(picking)stopPicking();else picking=true;render(true);break
 case 'endPick':stopPicking();render();break
 case 'selectOne':pickOne(id);break
 case 'selectAll':{
   const full=visibleIds.every(i=>chosen.has(i))
   visibleIds.forEach(i=>full?chosen.delete(i):chosen.add(i));render();break
 }
 case 'bulkStatus':chooseMenu(el,states.map(s=>button('bulkSet','',dots(s)+s,'',`data-v="${s}"`)).join(''));break
 case 'bulkSet':await organize({op:'status',ids,value:v},'所选 '+n+' 项已标记为「'+v+'」');break
 case 'bulkFav':chooseMenu(el,button('markFav','star','全部收藏','','data-v="yes"')+button('markFav','remove','取消收藏','','data-v="no"'));break
 case 'markFav':await organize({op:'fav',ids,value:v==='yes'},'已更新收藏');break
 case 'undo':await undoBatch();break
 case 'compare':showCompare(ids);break
 case 'pairGroup':showCompare(coverSort(g).map(x=>x.id));break
 case 'cmpMode':splitView=v==='split';renderComparison();break
 case 'cmpZoom':zoomPair=!zoomPair;renderComparison();break
 case 'cmpSwap':comparePair.reverse();pictureAt.reverse();renderComparison();break
 case 'cmpPic':{const [i,j]=v.split('-').map(Number);pictureAt[i]=j;renderComparison();break}
 case 'cmpDetail':closeModal();openProject(id);break
 }
}
