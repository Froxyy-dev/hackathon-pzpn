const toolPages = [
 ['matrix','Macierz dom–wyjazd','calendar-days'],
 ['games','Terminarz i wybory TV','tv'],
 ['report','Raport sprzeczności','calendar-sync'],
 ['import','Własna liga · JSON','arrow-right']
]

function toolsMenu(){
 return `<button type="button" class="tool" aria-label="Narzędzia" id="toolsToggle" popovertarget="toolsMenu">
   ${icon('calendar-days',17)}<span>Narzędzia</span>${icon('chevron-down',13)}
 </button>
 <div popover id="toolsMenu">${toolPages.map(([id,label,glyph])=>
   `<a href="${id==='import'?'/classic':'/operator.html#'+id}" onclick="openTool(event,this)">${icon(glyph,18)}${label}</a>`
 ).join('')}</div>`
}

// Narzędzia pracują na osobnej kopii. Nie zmieniają sceny ani stanu prezentera.
function seasonSnapshot(){
 return structuredClone({rules:activeSeason(),rounds:result,clubs})
}
function openTool(event,link){
 if(event.ctrlKey||event.metaKey||event.shiftKey)return
 event.preventDefault()
 document.getElementById('toolsMenu').hidePopover()
 const modal=document.createElement('dialog')
 modal.id='operatorWindow'
 const frame=document.createElement('iframe')
 frame.title=link.textContent
 frame.src=link.href
 modal.append(frame)
 document.body.append(modal)
 modal.addEventListener('close',()=>modal.remove(),{once:true})
 modal.showModal()
}
document.addEventListener('beforetoggle',e=>{
 if(e.target.id!=='toolsMenu'||e.newState!=='open')return
 const b=document.getElementById('toolsToggle').getBoundingClientRect()
 e.target.style.left=Math.max(10,Math.min(innerWidth-300,b.left))+'px'
 e.target.style.bottom=(innerHeight-b.top+8)+'px'
},true)
