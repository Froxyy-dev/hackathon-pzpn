const el=id=>document.getElementById(id)
const saved=window.parent!==window&&parent.seasonSnapshot ? parent.seasonSnapshot() : {rules:initial(),rounds:null}
let draftRules,planRows,issues,loading=false,error='',club='',week=15
let page=['games','report'].includes(location.hash.slice(1))?location.hash.slice(1):'matrix'
el('brand').innerHTML=logo
function exitTools(){
 if(parent!==window)parent.document.getElementById('operatorWindow').close()
 else location.assign('/')
}
el('back').onclick=exitTools
document.addEventListener('keydown',e=>{if(e.key==='Escape')exitTools()})
function resetTools(){
 draftRules=structuredClone(saved.rules)
 planRows=saved.rounds
 issues=null
 error=''
 if(planRows)draw()
 else recalculate()
}
el('restore').onclick=resetTools
async function recalculate(){
 if(loading)return
 loading=true
 planRows=issues=null
 error=''
 draw()
 try{
  const data=await post('/plan',{rules:draftRules,diagnose:true})
  planRows=data.rounds
  issues=data.conflict
  if(issues)page='report'
 }catch(e){error=e.message}
 finally{loading=false;draw()}
}
function matrix(){
 const rows=clubs.filter(c=>!club||c===club).map(team=>{
  let last='',count=0
  const cells=planRows.map((games,i)=>{
   const [host,guest]=games.find(pair=>pair.includes(team))
   const role=host===team?'D':'W'
   const same=last===role
   if(same)count++
   last=role
   return `<td class="${role} ${same?'repeat':''}" title="K${i+1} · ${host} – ${guest}"><button data-week="${i+1}" aria-label="Kolejka ${i+1} · ${host} – ${guest}">${role}</button></td>`
  }).join('')
  return `<tr><th scope="row">${team}</th>${cells}<td>${count}</td></tr>`
 }).join('')
 return `<div class="legend"><label>Klub <select id="team"><option value="">Wszystkie kluby</option>${options(clubs,club)}</select></label>
 <span><b class="D">D</b> Dom</span><span><b class="W">W</b> Wyjazd</span><span><b class="repeat">P</b> Kolejny mecz w tej samej roli</span></div>
 <section class="matrix"><table><thead><tr><th>Klub</th>${planRows.map((_,i)=>'<th>'+(i+1)+'</th>').join('')}<th title="Liczba powtórzeń roli">P</th></tr></thead><tbody>${rows}</tbody></table></section>
 <p>Kliknij pole, żeby przejść do spotkań z wybranej kolejki.</p>`
}
function options(values,value){
 return values.map(v=>`<option ${v===value?'selected':''}>${v}</option>`).join('')
}
function television(k,home,away){
 return draftRules.some(r=>r.kind==='tv'&&r.round===k&&r.clubs[0]===home&&r.clubs[1]===away)
}
function games(){
 const picks=draftRules.map((r,i)=>r.kind==='tv'?ruleRow(i):'').join('')
 const matches=planRows[week-1].map(([h,a])=>`<div class="match"><strong>${h}</strong><span>${television(week,h,a)?'<b class="tv">TV</b>':'–'}</span><strong>${a}</strong></div>`).join('')
 return `<div class="columns"><section>
 <div class="row"><h2>Kolejka ${week}</h2><select id="week" aria-label="Kolejka">${options(planRows.map((_,i)=>i+1),week)}</select></div>${matches}</section>
 <div><section><h2>Dodaj wybór telewizji</h2>
 <form id="tv"><label>Gospodarz<select id="host">${options(clubs,'Lech')}</select></label>
 <label>Gość<select id="guest">${options(clubs,'Legia')}</select></label>
 <label>Kolejka<select id="target">${options(planRows.map((_,i)=>i+1),week)}</select></label>
 <button class="primary">Dodaj i przelicz</button></form>
 <p role="alert" id="notice"></p></section><section><h2>Wybrane transmisje</h2>${picks||'<p>Brak wyborów TV.</p>'}</section></div></div>`
}
function ruleRow(i){
 return `<div class="row"><strong>${desc(draftRules[i])}</strong><button data-remove="${i}">Usuń i przelicz</button></div>`
}
function reason(){
 const assignments=new Map()
 for(const i of issues){
  const r=draftRules[i]
  if(!['tv','home','away'].includes(r.kind))continue
  for(const [j,team] of r.clubs.entries()){
   const key=team+'-'+r.round
   const home=r.kind==='tv'?j===0:r.kind==='home'
   if(assignments.has(key)){
    if(assignments.get(key)!==home)return `${team} ma zagrać w kolejce ${r.round} jednocześnie u siebie i na wyjeździe.`
    if(r.kind==='tv'&&issues.some(k=>k!==i&&draftRules[k].kind==='tv'&&draftRules[k].round===r.round&&draftRules[k].clubs.includes(team)))return `${team} ma dwa spotkania w kolejce ${r.round}. Klub może zagrać tylko raz w kolejce.`
   }
   assignments.set(key,home)
  }
 }
 return 'Poniższych reguł nie da się spełnić jednocześnie z zasadami ligi. Usuń jedną z nich i sprawdź wynik ponownie.'
}
function report(){
 if(issues)return `<section class="report"><h2 class="danger">Sprzeczne wymagania</h2><p>${reason()}</p>${issues.map(ruleRow).join('')}</section>`
 return `<section class="report"><h2 class="ok">Plan spełnia wszystkie aktywne reguły</h2>
 <p>Sprawdzono ${draftRules.length} wymagań organizatora i podstawowe zasady ligi dla 306 spotkań.</p>
 <div class="row"><div><strong>Próba konfliktu</strong><p>Przypisz Motorowi dom i wyjazd w pierwszej kolejce.</p></div>
 <button id="simulate">Pokaż sprzeczność</button></div></section>`
}
function navigate(id){
 page=id
 draw()
}
function draw(){
 history.replaceState(null,'','#'+page)
 for(const b of document.querySelectorAll('[data-page]'))b.setAttribute('aria-pressed',String(b.dataset.page===page))
 document.querySelector('h1').textContent={matrix:'Macierz dom–wyjazd',games:'Terminarz i wybory TV',report:'Raport sprzeczności'}[page]
 el('subtitle').textContent='Ekstraklasa 2024/25 · 18 klubów · 34 kolejki · Zmiany dotyczą tylko kopii sezonu.'
 el('restore').disabled=loading
 el('export').disabled=!planRows
 el('body').innerHTML=loading?'<section>Sprawdzam reguły i układam sezon…</section>':
  error?'<section id="problem"></section>':issues&&page!=='report'?'<section>Brak poprawnego planu. <button data-page="report">Zobacz konflikt</button></section>':
  page==='report'?report():page==='matrix'?matrix():games()
 if(error)el('problem').textContent=error
 if(el('team'))el('team').onchange=e=>{club=e.target.value;draw()}
 if(el('week'))el('week').onchange=e=>{week=Number(e.target.value);draw()}
 if(el('simulate'))el('simulate').onclick=()=>{
  for(const kind of ['home','away']){
   const rule=input(kind,['Motor'],1)
   if(!draftRules.some(r=>desc(r)===desc(rule)))draftRules.push(rule)
  }
  recalculate()
 }
 if(el('tv'))el('tv').onsubmit=e=>{
  e.preventDefault()
  const a=el('host').value,b=el('guest').value,k=Number(el('target').value)
  const rule=input('tv',[a,b],k)
  if(a===b){el('notice').textContent='Wybierz dwa różne kluby.';return}
  if(draftRules.some(r=>desc(r)===desc(rule))){el('notice').textContent='Ten wybór jest już na liście.';return}
  week=k
  draftRules.push(rule)
  recalculate()
 }
}
document.addEventListener('click',e=>{
 const action=e.target.closest('button')
 if(!action)return
 const {page,week:round,remove}=action.dataset
 if(page)navigate(page)
 if(round){week=Number(round);navigate('games')}
 if(remove!==undefined&&!loading){draftRules.splice(Number(remove),1);recalculate()}
})
el('export').onclick=()=>{
 const rows=[['Kolejka','Gospodarz','Gość','Transmisja'],...planRows.flatMap((list,i)=>list.map(([h,a])=>[i+1,h,a,television(i+1,h,a)?'TV':'']))]
 const a=document.createElement('a')
 a.download='Terminarz-sezonu.csv'
 a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(row=>row.join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}))
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
resetTools()
