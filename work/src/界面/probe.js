'use strict'
glyphs.print='<path d="M4.3 10a7.8 7.8 0 0 1 15.4.1m-12.5 6c1.1-2 .1-4.9 1.2-6.8a4.2 4.2 0 0 1 7.9 2.2c0 4.6-.8 7.1-2 9.8M9.1 21a20 20 0 0 0 2.9-10m7.8 2c0 2-.4 4-1.1 5.9M4 13c0 2.5-.4 3.7-1 4.6m4 .9-.4.7"/>'
let probeTarget=null,probeSeq=0,probeLast=null,probeBusyView='',probeStopping=false,hasSheets=false
function syncProbe(){
 const on=!!D.fingerprint
 $('#create').disabled=false
 $('#create').title=(on?'新建 Codex 对话并自动发送三道指纹题':'在 Codex 中打开新聊天')+'  Ctrl + N'
 const info=$('#probeInfo'),sw=$('#probeToggle')
 info.disabled=sw.disabled=false
 info.innerHTML=ic('print',18)+'指纹三题'+(!hasSheets&&probeLast?.phase==='error'?'<small class="warn">!</small>':'')
 $('#answerTab').hidden=!hasSheets
 $('#answerTab').innerHTML='<span>答题页</span>'+ic('jump',13)
 sw.setAttribute('aria-checked',on?'true':'false')
 sw.title=on?'已开启 · 回到对话和新建项目会自动发三题，点击关闭':'已关闭 · 点击开启自动发题'
}
function probeTitle(){
 const {kind,p,thread}=probeTarget
 return kind==='new'?'新建项目':conversations(p).find(t=>t.id===thread)?.title||p.title
}
function probeBanner(title,sub,spin=false){
 return `<div class="probeBanner"><i>${ic('print',30)}</i><div><strong>${esc(title)}</strong><p>${esc(sub)}</p></div>${spin?'<i class="probeSpin"></i>':''}</div>`
}
function probeRows(r){
 if(!r?.questions?.length)return ''
 return `<div class="probeQuestions">${r.questions.map((t,i)=>`<details>
 <summary><b>0${i+1}</b>第${['一','二','三'][i]}题 · ${r.counts[i]} 个数<span>${i<r.sent?'已入队':'未确认'}</span>${ic('down',15)}</summary>
 <p dir="auto">${esc(t)}</p>${button('probeCopy','copy','复制原题','flat',`data-v="${i}"`)}
 </details>`).join('')}</div>`
}
function probeInfo(){
 const r=probeLast
 const note=r?`<div class="probeRecent">最近一次　·　${date(r.time,true)}　·　${r.sent}/3 已入队</div><p class="probeDest">${esc(r.target)}</p>${probeRows(r)}${r.phase==='error'?`<p class="hint">${esc(r.message)}</p>`:''}`:''
 showModal('指纹三题',probeBanner('Dubias  ·  lm.ikale.io',D.fingerprint?'自动发送已开启':'自动发送已关闭')+
 `<p class="explain">开启后，点「回到对话」或「新建项目」会实时读取三道随机数列题，按网页顺序发到同一条对话。每次会增加三条消息并消耗 Tokens。</p>
 <p class="hint">入队后自动打开取题时的原网页，按顺序粘贴三条回复即可。多轮测试分标签保留，重新打开窗口不会换题。「启动成果」和「在此新聊」不发题。</p>${note}`,
 (r?.tid?button('probeOpen','chat','仅打开该对话','secondary'):'')+(hasSheets?button(r?.sheet?'probeSheet':'probeSheets','jump','回到原题页','primary'):button('close','','知道了','primary')),'probeDialog')
}
async function beginProbe(kind,p,thread,restore=false){
 if(sendingLink)return
 probeTarget={kind,p,thread,restore}
 const title=probeTitle()
 if(kind==='resume'&&!restore&&conversations(p).find(t=>t.id===thread)?.archived){
   showModal('这条对话已归档',probeBanner(title,'需要先取消归档，才能排入三道题。')+'<p class="hint">选择「仅打开」会保留归档状态，本次不发送消息。</p>',
   button('probeSkip','chat','仅打开','secondary')+button('probeRestore','print','取消归档并发送','primary'),'probeDialog')
   return
 }
 sendingLink=true
 probeBusyView=''
 const seq=++probeSeq
 try{
  const r=await call('probeStart',{kind,id:p?.id,thread,restore})
  probeLast=null
  syncProbe()
  await followProbe(seq,r)
 }catch(e){sendingLink=false;closeModal();tell(e.message)}
}
async function followProbe(seq,r){
 if(seq!==probeSeq)return
 if(['reading','sending'].includes(r.phase)){
  const view=r.phase+r.sent
  if(probeBusyView!==view){
   probeBusyView=view
   const reading=r.phase==='reading'
   const panel=probeBanner(reading?'正在读取三张题卡':'正在提交到同一对话',reading?'lm.ikale.io  ·  本次自动发送三条消息':`已收到 ${r.sent} / 3 条队列回执`,true)
   showModal('指纹三题',panel+`<div class="probeDest">${ic('chat',16)}${esc(r.target)}</div>`+
   (reading?'<div class="loadbar"><i></i></div>':`<div class="probeSteps">${r.counts.map((n,i)=>`<div class="${i<r.sent?'checked':''}">${ic(i<r.sent?'check':'clock',15)}${n} 个数</div>`).join('')}</div>`),
   reading?button('close','','取消','secondary')+button('probeSkip','jump','本次仅打开','primary'):'','probeBusy')
   if(!reading)$('#modal .dialogHead button').hidden=true
  }
  setTimeout(async()=>{
   if(seq!==probeSeq)return
   try{await followProbe(seq,await call('probeStatus'))}
   catch(e){sendingLink=false;closeModal();tell(e.message)}
  },230)
  return
 }
 sendingLink=false
 closeModal()
 if(r.phase==='cancelled')return
 probeLast=r
 if(r.sheet)hasSheets=true
 syncProbe()
 if(r.project)replace(r.project)
 if(r.sent)refreshOnReturn=true
 if(r.phase==='done'){tell('已入队 3/3 · 原题页已保留',button('probeSheet','jump','去答题','flat'));return}
 const extra=r.canRetry?'本次未发题，可以重新读取或仅打开对话。':'请先在 Codex 检查队列，项目管理器不会自动补发。'
 showModal('指纹三题未完成',probeBanner('收到 '+r.sent+' / 3 条队列回执',r.message)+
 `<p class="hint">${esc(extra)}</p>${r.folder?`<p class="herePath">${esc(r.folder)}</p>`:''}${probeRows(r)}`,
 button('close','','关闭','secondary')+button(r.tid&&!r.canRetry?'probeOpen':'probeSkip','chat','仅打开','secondary')+
 (r.canRetry?button('probeRetry','sync','重新读取','primary'):''),'probeDialog')
}
async function stopProbe(open){
 if(probeStopping)return
 probeStopping=true
 try{
  if(sendingLink){
   if(!await call('probeCancel')){tell('已经进入队列提交阶段，请稍候');return}
   ++probeSeq
   sendingLink=false
  }
  closeModal()
  if(open){
   const {kind,p,thread}=probeTarget
   await jumpTo(kind,p,thread,true)
  }
 }finally{probeStopping=false}
}
async function probeAction(a,v){
 if(a==='probeSheet'||a==='probeSheets'){
  await call('probeSheet',{sheet:a==='probeSheet'?probeLast?.sheet:null})
  if(modalType==='probeDialog')closeModal()
  return
 }
 if(a==='probeToggle'){
  const value=await call('fingerprint',{value:!D.fingerprint})
  D.fingerprint=value
  syncProbe()
  tell(value?'已开启 · 回到对话或新建项目会自动发送三题':'自动发送已关闭')
 }
 if(a==='probeInfo')probeInfo()
 if(a==='probeCopy'){await call('clipboard',{text:probeLast.questions[+v]});tell('已复制原题')}
 if(a==='probeSkip')return stopProbe(true)
 if(a==='probeOpen'){await call('probeOpen');refreshOnReturn=true;closeModal();tell('已请求打开对话，没有重复发题')}
 if(a==='probeRestore'||a==='probeRetry'){
  const {kind,p,thread,restore}=probeTarget
  return beginProbe(kind,p,thread,restore||a==='probeRestore')
 }
}
