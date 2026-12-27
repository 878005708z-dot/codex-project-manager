'use strict'
Object.assign(glyphs,{
 chat:'<path d="M21 11.5c0 4.7-4 8.5-9 8.5a10 10 0 0 1-4-.8L3 21l1.45-4.9A8.2 8.2 0 0 1 3 11.5C3 6.8 7 3 12 3s9 3.8 9 8.5Z"/><path d="M8.1 11.5h.1M12 11.5h.1M15.9 11.5h.1" stroke-width="2.4"/>',
 desk:'<rect x="2.5" y="4" width="19" height="16" rx="2.2"/><path d="M14 4v16M6 9h5M6 13h5"/>',
 files:'<path d="M14 3H5v17h13V7zM14 3v5h4M8 12h7M8 16h5"/>'
})
const conversations=p=>(p.mainIds||[]).map(id=>p.threads.find(t=>t.id===id)).filter(Boolean)
const lastOpen=p=>Math.max(p.lastChat||0,p.lastLaunch||0)
function chatButton(p,cls='primary',compact=false){
 const ts=conversations(p)
 if(!ts.length&&!p.present)return ''
 const label=ts.length>1?'选择对话':ts.length?'回到对话':'在此新聊'
 const title=ts.length>1?'选择要打开的主对话':ts.length?(ts[0].archived?'打开已归档的主对话':'在 Codex 中打开原对话'):'没有对应的主对话，在此目录打开新聊天'
 const a=ts.length?'resume':'here'
 return compact?tool(a,'chat',title,'',cls):button(a,'chat',label,cls,'title="'+title+'"',18)
}
function outputButton(p,cls='secondary'){
 return p.ready?button('launch','play','启动成果',cls):p.candidates.length?button('entries','settings','选择入口',cls):button('open','folder','打开目录',cls,p.present?'':'disabled')
}
function conversationLine(p,t){
 return `<button class="conversation" data-a="thread" data-id="${p.id}" data-v="${esc(t.id)}" title="${esc(t.title||t.goal||t.id)}">${ic('chat',17)}
 <span><strong>${esc(t.title||t.goal||'未命名对话')}</strong><small>${date(t.date,true)}${p.mainIds.length>1?'　·　'+esc(t.id.slice(-6)):''}${t.archived?'　·　已归档':''}${p.lastChatId===t.id?'　·　上次打开':''}</small></span>${ic('jump',15)}</button>`
}
function conversationPicker(p){
 showModal('选择要继续的对话',`<p class="explain">${esc(p.title)}　·　${p.mainIds.length} 条主对话</p>
 ${conversations(p).map(t=>conversationLine(p,t)).join('')}
 <p class="hint">归档对话可能需要在 Codex 内取消归档后才能继续编辑。</p>`,
 (p.present?button('here','plus','在此目录新建对话','secondary'):'')+button('close','','取消','secondary'),'threadPicker',p.id)
}
function startHere(p){
 showModal('在此目录新建对话',`<p class="explain">将在 Codex 中打开新聊天，并将当前目录设为工作目录。Codex 可能会把这个目录加入项目列表。</p>
 <p class="herePath">${esc(p.path)}</p>`,button('close','','取消','secondary')+button('hereGo','chat','前往 Codex','primary'),'hereDialog',p.id)
}
let sendingLink=false,refreshOnReturn=false
window.addEventListener('focus',async()=>{
 if(!refreshOnReturn||!D||scanning||!veil.hidden)return
 refreshOnReturn=false
 try{await call('scan');track()}catch(e){tell(e.message)}
})
async function jumpTo(kind,p,thread,bypass=false){
 if(sendingLink||!D)return
 if(!bypass&&D.fingerprint&&['resume','new'].includes(kind))return beginProbe(kind,p,thread)
 sendingLink=true
 try{
  const r=await call('codex',{kind,id:p?.id,thread})
  closeModal()
  refreshOnReturn=true
  if(r.project)replace(r.project)
  tell(r.message)
 }catch(e){
  const t=conversations(p||{mainIds:[]}).find(t=>t.id===thread)
  showModal('暂时无法打开 Codex',`<p class="explain">${esc(e.message)}</p>${t?`<p class="herePath">${esc(t.title||t.id)}</p><p class="hint">可复制标题到桌面端搜索。项目管理器没有启动项目成果。</p>`:''}`,
  (t?button('copyThread','copy','复制标题','secondary',`data-v="${esc(t.title||t.id)}"`)+button('copyThread','copy','复制会话 ID','secondary',`data-v="${esc(t.id)}"`):'')+button('close','','知道了','primary'))
 }finally{sendingLink=false}
}
