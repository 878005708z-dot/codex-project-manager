function usagePanel(p){
 return `<div class="panel usage"><div class="panelHead">${ic('token',18)}<h3>Tokens 用量</h3></div>
 <div class="bigNum" title="可核实的累计总量">${amount(p.usage[0])}</div>
 ${p.usage[0]!=null?`<div class="meter"><i style="width:${Math.min(100,100*(p.usage[2]||0)/Math.max(1,p.usage[0]))}%"></i></div>`:''}
 <div class="pair"><span>输入</span><b>${amount(p.usage[1])}</b></div>
 <div class="pair sub"><span>其中缓存</span><b>${amount(p.usage[2])}</b></div>
 <div class="pair"><span>输出</span><b>${amount(p.usage[3])}</b></div>
 ${p.estimated?`<p class="amber">另有估算 ${amount(p.estimated)}，未计入总量</p>`:''}
 <p class="hint">${p.threads.length?'可核实 '+p.known+' / '+p.threads.length+' 条会话'+(p.missing?'，另有 '+p.missing+' 条缺少数据':''):'没有关联会话，用量未知'}</p></div>`
}
function thumbs(p){
 return `<div class="thumbs">${p.media.map((m,i)=>`<button data-a="photo" data-v="${i}" title="${esc(m.file)}" class="${i===photo?'on':''}"><img src="${uri(m)}"></button>`).join('')}</div>`
}
function sideDetail(p){
 return `<aside class="detailaside"><div class="panel launchPanel">
 <div class="panelHead">${ic('run',18)}<h3>启动方式</h3></div>
 <p class="break">${p.choice?esc(p.choice.file):'尚未指定'}</p>
 ${p.reason?`<p class="hint amber">${esc(p.reason)}</p>`:`<p class="hint">${esc(p.choice.kind)} · ${p.pick?'手动指定':'自动识别'}${p.lastLaunch?' · 已发起 '+p.launches+' 次':' · 未试运行'}</p>`}
 ${button('entries','settings','管理启动入口','secondary small full')}
 </div>${usagePanel(p)}
 <div class="panel"><div class="panelHead">${ic('bookmark',18)}<h3>进度与待办</h3>${tool('edit','pen','编辑信息')}</div>
 <p class="pre">${esc(p.note||'暂无进度备注')}</p>${p.next?`<div class="next">下一步</div><p class="pre">${esc(p.next)}</p>`:''}</div></aside>`
}
function detail(p){
 if(photo>=p.media.length)photo=0
 const m=p.media[photo],id=p.id
 c.innerHTML=`<section class="detail" data-id="${id}">
 <div class="detailTitle"><h2>${esc(p.title)}</h2>${fav(p)}${tool('edit','pen','编辑项目名称、分类、简介与进度')}${tool('addTo','layers','加入合集')}<div class="spacer"></div>${button('status','',dots(p.status)+p.status+ic('down',14),'statusBtn')}</div>
 <div class="dtop"><div class="dmedia">
 <button class="bigPic" data-a="enlarge" title="查看大图"><img src="${uri(m,true)}"><span>${esc(m.source)}</span>${ic('expand',20)}</button>
 <div class="strip">${thumbs(p)}${tool('art','photo','管理封面')}</div>
 </div><div class="intro">
 <div class="tags"><span>${ki(p,16)}${p.kind}</span><b>·</b> ${date(p.date)} <b>·</b> ${p.threads.length} 条会话</div>
 <p class="desc">${esc(p.desc)}</p><div class="origin">${esc(p.descType)}</div>
 <button class="path" data-a="copyPath" title="${esc(p.path)}"><span>${esc(p.path)}</span>${ic('copy',14)}</button>
 <div class="spacer"></div>
 <div class="actions topactions">${chatButton(p)}${outputButton(p)}
 ${p.ready||p.candidates.length?tool('open','folder','打开项目目录',p.present?'':'disabled','secondary'):''}
 ${tool('export','export','生成交接文档','','secondary')}</div>
 </div></div>
 <div class="detailGrid"><div>
 <div class="tabs underline">${[['items','项目成果',p.count],['threads','关联会话',p.threads.length],['about','项目信息','']].map(([k,t,n])=>button('detailTab','',t+' <small>'+n+'</small>',detailTab===k?'on':'',`data-v="${k}"`)).join('')}</div>
 <div class="rows">${detailTab==='items'?itemRows(p):detailTab==='threads'?threadRows(p.threads,p):about(p)}</div>
 </div>${sideDetail(p)}</div></section>`
}
function itemRows(p){
 if(!p.items.length)return blank('没有可列出的成果','可以打开项目目录查看工作文件，或在关联会话中查找原始需求。')
 return p.items.map((x,i)=>`<div class="fileRow"><span class="fileIcon">${ic(/\.(?:jpg|png|gif|webp)$/i.test(x.file)?'photo':/\.(?:exe|cmd|bat|html)$/i.test(x.file)?'app':/\.mp4$/i.test(x.file)?'movie':'doc',18)}</span>
 <div class="fileInfo"><strong title="${esc(x.file)}">${esc(base(x.file))}</strong><span>${esc(x.file.split('/').slice(0,-1).join('/')||'根目录')}　·　${bytes(x.size)}　·　${date(x.date)}</span></div>
 ${x.view?button('item','','打开','flat',`data-v="${i}"`):''}${tool('locate','folder','定位文件',`data-v="${i}"`,'',17)}</div>`).join('')+(p.count>p.items.length?'<p class="hint">这里显示了前 120 项，其余文件请打开目录查看。</p>':'')
}
function threadRows(ts,p=null){
 if(p)ts=[...conversations(p),...ts.filter(t=>!p.mainIds.includes(t.id))]
 const actions=p&&p.present?`<div class="newHere">${button('here','plus','在此目录新建对话','secondary small')}</div>`:''
 return actions+(ts.length?ts.map(t=>`<div class="threadRow"><div class="fileInfo"><strong title="${esc(t.goal||t.title)}">${esc(t.title||t.role)}</strong><span>${date(t.date)}　·　${t.role}${t.archived?' · 归档':''}${t.parts>1?' · 合并 '+t.parts+' 段':''}</span><code>${esc(t.id)}</code></div>
 <div class="threadVal" title="输入 ${amount(t.usage[1])} · 缓存 ${amount(t.usage[2])} · 输出 ${amount(t.usage[3])}${t.deduct?' · 扣除 '+amount(t.deduct):''}">${amount(t.usage[0])}<span class="${t.method==='estimated'?'amber':''}">${sources[t.method]}${t.conflict?' · 索引有差异':''}</span></div>${p&&p.mainIds.includes(t.id)?button('thread','chat',t.archived?'打开归档':'打开对话','small secondary directChat',`data-v="${esc(t.id)}"`):''}${tool('copyThread','copy','复制会话 ID',`data-v="${esc(t.id)}"`,'',15)}</div>`).join(''):blank('没有关联会话','缺少用量时将保留空值。'))
}
function about(p){
 return `<div class="about"><h3>扫描来源</h3><p>${p.origin} · ${p.present?'路径可用':'目录缺失'} · ${p.outputs} 个顶层交付文件</p>
 <p class="break">${esc(p.path)}</p>${p.warnings.map(w=>`<p class="amber">${esc(w)}</p>`).join('')}
 <h3>当前预览</h3><p>${esc(p.media[photo].source)} · ${esc(p.media[photo].file)}</p>
 <h3>原始需求摘录</h3><p>${esc(p.threads.find(t=>t.goal)?.goal||'未找到可显示的需求摘录')}</p>
 <h3>打开对话</h3><p>${p.lastChat?date(p.lastChat,true)+' · 已请求打开原对话':'尚未通过项目管理器打开对话'}</p>
 <h3>最近启动</h3><p>${p.lastLaunch?date(p.lastLaunch,true)+' · 共发起 '+p.launches+' 次':'尚未通过项目库启动'}</p></div>`
}
function showModal(title,body,foot='',type='normal',id=focus){
 modalType=type
 veil.hidden=false
 modal.className=type
 modal.dataset.id=id
 modal.innerHTML=`<div class="dialogHead"><h2>${esc(title)}</h2>${tool('close','close','关闭')}</div>
 <div class="dialogBody">${body}</div>${foot?`<div class="dialogFoot">${foot}</div>`:''}`
}
function closeModal(){
 if(modalType==='probeBusy'&&sendingLink){stopProbe(false).catch(e=>tell(e.message));return}
 veil.hidden=true;modal.innerHTML='';modalType=''
}
function edit(p){
 showModal('编辑项目信息',`<form id="editor">
 <label class="col2">项目名称<input name="title" maxlength="80" value="${esc(p.customTitle)}" placeholder="${esc(p.autoTitle)}"></label>
 <label>项目分类<select name="kind"><option value="">自动 · ${p.autoKind}</option>${kinds.map(s=>`<option ${p.kind!==p.autoKind&&s===p.kind?'selected':''}>${s}</option>`).join('')}</select></label>
 <label>当前状态<select name="status">${states.map(s=>`<option ${s===p.status?'selected':''}>${s}</option>`).join('')}</select></label>
 <label class="col2">项目简介<textarea name="desc" rows="3" maxlength="700" placeholder="${esc(p.autoDesc)}">${esc(p.customDesc)}</textarea></label>
 <label class="col2">进度备注<textarea name="note" maxlength="6000" rows="3" placeholder="记录已完成的工作和需要留意的问题">${esc(p.note)}</textarea></label>
 <label class="col2">下一步<textarea name="next" rows="2" maxlength="2500" placeholder="会一并写进交接文档">${esc(p.next)}</textarea></label>
 </form>`,button('close','','取消','secondary')+button('commit','check','保存修改','primary'),'edit',p.id)
}
function entries(p){
 const opts=p.candidates.map((x,i)=>`<button data-a="use" data-v="${i}" class="entry ${x.key===p.choice?.key?'picked':''}" ${x.reason?'disabled':''}>
 <span>${ic('run',19)}</span><div><b>${esc(x.file)}</b><small>${esc(x.kind)} · ${esc(x.reason||(x.custom?'手动添加':x.key===p.choice?.key?'当前入口':'可选入口'))}</small></div>${x.key===p.choice?.key?ic('check',18):''}</button>`).join('')
 showModal('启动入口',`<p class="explain">选择入口会记住这个项目的启动方式。点击「启动成果」后才会运行。请先核对文件路径。</p>${opts||'<p class="hint">没有找到可自动选择的入口，可以指定本地文件。</p>'}`,button('autoEntry','','恢复自动识别','secondary')+button('chooseFile','folder','指定文件','primary'),'normal',p.id)
}
function art(p){
 showModal('选择项目封面',`<div class="artgrid">${p.media.map((m,i)=>`<button data-a="useArt" data-v="${i}" class="${i===0?'picked':''}"><img src="${uri(m)}"><small>${esc(m.source)} · ${esc(base(m.file))}</small></button>`).join('')}</div>`,button('autoArt','','恢复默认','secondary')+button('choosePic','photo','从本机选择','primary'),'normal',p.id)
}
function lightbox(p){
 const m=p.media[photo]
 showModal(m.source+'　'+(photo+1)+' / '+p.media.length,`<div class="lightbox"><img src="${uri(m,true)}">${p.media.length>1?tool('photoPrev','back','上一张','','round')+tool('photoNext','forward','下一张','','round'):''}</div><p class="caption">${esc(m.file)}</p>`,'','light',p.id)
}
function stats(){
 const reliable=all.filter(x=>x.usage[0]!=null).sort((a,b)=>b.usage[0]-a.usage[0])
 const total=sum(all,p=>p.usage[0]),n=sum(all,p=>p.known),est=sum(all,p=>p.estimated),missing=sum(all,p=>p.missing)
 const metrics=[['可核实总量',total],['输入 Tokens',sum(all,p=>p.usage[1])],['其中缓存输入',sum(all,p=>p.usage[2])],['输出 Tokens',sum(all,p=>p.usage[3])]]
 const count=all.flatMap(p=>p.threads),un=D.unassigned||[],m=monthly(),max=Math.max(...m.map(x=>x[1]),1)
 c.innerHTML=`<div class="metrics">${metrics.map(([t,v])=>`<div class="panel"><p>${t}</p><strong>${n?amount(v):'—'}</strong></div>`).join('')}</div>
 <div class="panelInfo">${ic('info',17)}<span>${n} 条会话可核实，${missing} 条缺失。另有估算 ${amount(est)} Tokens，未计入总量。缓存属于输入的一部分。</span>${button('method','','统计口径','flat')}</div>
 <div class="statsGrid"><div class="panel"><div class="panelHead"><h3>项目用量排行</h3><span class="hint">${reliable.length} 个项目</span></div>
 ${reliable.map((p,i)=>`<button data-a="detail" data-id="${p.id}" class="rank"><b>${String(i+1).padStart(2,'0')}</b><img loading="lazy" src="${uri(p.media[0])}"><div><strong>${esc(p.title)}</strong><div class="meter"><i style="width:${100*p.usage[0]/reliable[0].usage[0]}%"></i></div></div><span>${amount(p.usage[0])}</span></button>`).join('')||blank('还没有用量数据','重新扫描会尝试读取本机记录。')}</div>
 <div><div class="panel"><div class="panelHead"><h3>按会话更新月分组</h3></div><div class="bars">${m.map(([month,v])=>`<div title="${month} · ${amount(v)}"><i style="height:${v/max*94}%"></i><small>${month.slice(-2)}月</small></div>`).join('')}</div><p class="hint">整条会话计入最后更新月份，不代表逐月实际消耗。</p></div>
 <div class="panel"><div class="panelHead"><h3>记录来源</h3></div>
 ${[['日志分段',D.partCount],['唯一会话',D.recordCount],['项目内会话',count.length],['其中分支扣减',count.filter(t=>t.method==='fork').length],['单独估算',count.filter(t=>t.method==='estimated').length],['索引差异',count.filter(t=>t.conflict).length],['未分配到项目',un.length]].map(([k,v])=>`<div class="pair"><span>${k}</span><b>${v}</b></div>`).join('')}
 ${un.length?button('unassigned','list','查看未分配记录','secondary small full'):''}</div></div></div>`
}
function settings(){
 c.innerHTML=`<div class="pageIntro"><h2>本地资料库</h2><p>重扫会更新索引和封面，保留收藏、状态、自选入口与备注。</p></div>
 <div class="setup panel"><div class="panelHead">${ic('chat')}<h3>Codex 桌面端</h3>${button('newProject','plus','新建项目','primary small')}</div><p>${all.filter(p=>p.mainIds.length).length} 个项目关联主对话。单条直接打开，多条可选择。子任务和守护记录仅用于查看。</p>
 <p class="hint">左侧「指纹三题」开启时，回到对话或新建项目会自动发送三条消息。新项目使用独立目录。归档对话需先确认恢复。启动成果、在此新聊不发题。</p></div>
 <div class="setup panel"><div class="panelHead">${ic('folder')}<h3>扫描位置</h3>${button('add','plus','添加项目','secondary small')}</div>
 <p class="break">${esc(D.root)}</p>
 <p class="hint">自动发现日期目录、直接子项目和 Codex 会话中的本机工作目录。不会递归扫描整个用户主目录。</p>
 ${D.extra.map((x,i)=>`<div class="pair"><span class="break">${esc(x)}</span>${button('removeExtra','','取消单独索引','flat',`data-v="${i}"`)}</div>`).join('')}
 </div><div class="setup panel"><div class="panelHead">${ic('sync')}<h3>最近扫描</h3>${button('scan','sync','重新扫描','secondary small')}</div>
 <p>${date(D.last,true)}　·　${D.elapsed} 秒　·　${all.length} 个目录　·　${D.recordCount} 条会话</p>
 <p class="hint">项目图片或视频帧覆盖 ${all.filter(real).length} 个目录。其余项目采用生成封面。只读扫描不会运行项目。</p>
 ${D.warnings.map(x=>`<p class="amber">${esc(x)}</p>`).join('')}
 </div><div class="setup panel"><div class="panelHead">${ic('box')}<h3>索引与文档</h3></div><p class="break">${esc(D.storage)}</p>
 <p class="hint">资料库含本机路径、会话摘录和预览缓存。分享程序时请使用不含个人资料的便携包。</p>
 <div class="actions">${button('storage','folder','打开资料库','secondary small') }${button('docs','doc','交接文档','secondary small') }${button('method','info','用量说明','secondary small')}</div></div>
 <div class="foot">Codex 项目管理器　·　2.3　·　Windows x64</div>`
}
