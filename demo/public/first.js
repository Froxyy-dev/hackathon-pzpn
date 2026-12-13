const clubs=[...new Set(scheduleBank[1][0].flat())].sort((a,b)=>a.localeCompare(b,'pl'))
const types={logic:'Formuła logiczna',tv:'Wybór telewizji',home:'Mecz u siebie',away:'Niedostępny stadion',ban:'Zakaz spotkania',security:'Zakaz gry u siebie w tej samej kolejce',separate:'Rozdzielenie dwóch meczów'}
const input=(kind,clubs,round=1)=>({kind,clubs,round})
const initial=()=>[
 input('separate',['Górnik','GKS','Zagłębie','Śląsk']),
 input('tv',['Lech','Legia'],15),input('tv',['Jagiellonia','Raków'],15),
 input('home',['GKS'],1),input('away',['Lechia'],1),
 input('separate',['Lech','Legia','Górnik','GKS']),
 input('away',['Pogoń'],2),input('home',['Widzew'],4),
 input('ban',['Śląsk','Zagłębie'],1),input('away',['Górnik'],6),
 input('home',['Korona'],9),input('ban',['Lech','Jagiellonia'],3),
 input('home',['Raków'],7),input('away',['Cracovia'],10)
].reverse()
const activeSeason=()=>rules.filter(r=>!r.off)
let rules=initial(), result=null, busy=false, err='',draft=input('away',['Legia','Lech','Zagłębie','Śląsk'],4)
const logo='<span class="locked"><svg width="37" height="33" viewBox="0 0 42 32" fill="currentColor" aria-hidden="true"><path d="M12 1h9L9 31H0zm13 0h9l-8 21h15l-4 9H13z"/></svg>LockedIn</span>'
const league='<span class="league"><i></i> Ekstraklasa <em>/</em> 2024–25</span>'
function cover(title,description,lines,closing=false){
 return `<div class="${closing?'slide':'opening'} cover">
 <section class="poster">${logo}<div><h1>${title}</h1><p>${description}</p></div>${league}</section>
 <section class="decisions">${lines.map(([g,name,text])=>`<article><div>${icon(g,25)}</div><div><h2>${name}</h2><p>${text}</p></div></article>`).join('')}</section>
 </div>`
}
function business(){
 return cover('Terminarz kształtuje wartość rozgrywek.','To, kiedy grają zespoły, wpływa na widownię, koszty organizacji i szanse klubów na dotarcie do kibiców.',[
 ['tv','Transmisje','Rozdzielamy dwa hity, aby kibice mogli obejrzeć oba.'],
 ['route','Sędziowie','Skracamy dojazdy, szacujemy emisje i dbamy o równy podział meczów.'],
 ['sun','Stadiony','Na boiskach bez oświetlenia planujemy mecze za dnia.'],
 ['trophy','Rozwój ligi','Dajemy beniaminkowi szansę na debiut przed własną publicznością.'],
 ['calendar-sync','Zmiany w sezonie','Gdy stadion zostaje zamknięty, szukamy nowego terminu dla jak najmniejszej liczby spotkań.']
 ])
}
function desc({kind,clubs:[a,b,c,d],round:k,roles,op}){
 if(kind==='logic'){
   const [x,y]=[a,b].map((club,i)=>club+(roles[i]==='home'?' u siebie':' na wyjeździe'))
   return (op==='implies'?'Jeśli '+x+', to '+y:x+(op==='and'?' i ':' lub ')+y)+(k?' · K'+k:' · każda kolejka')
 }
 return {tv:a+' – '+b+' · K'+k,home:a+' u siebie · K'+k,away:a+' na wyjeździe · K'+k,ban:a+' – '+b+' poza K'+k,security:a+' i '+b+' nie goszczą jednocześnie',separate:a+' – '+b+' oraz '+c+' – '+d+' w różnych kolejkach'}[kind]
}
function formula({kind,clubs:[a,b,c,d],round:k,roles,op}){
 if(kind==='logic'){
   const operator={implies:' ⇒ ',and:' ∧ ',or:' ∨ '}[op]
   return (k?'':'∀ k  ')+[a,b].map((club,i)=>(roles[i]==='home'?'dom':'wyjazd')+'('+club+', '+(k||'k')+')').join(operator)
 }
 return {tv:'mecz('+a+', '+b+', '+k+') = 1 ∧ dom('+a+', '+k+') = 1',home:'dom('+a+', '+k+') = 1',away:'dom('+a+', '+k+') = 0',ban:'mecz('+a+', '+b+', '+k+') = 0',security:'∀ k  dom('+a+', k) + dom('+b+', k) ≤ 1',separate:'∀ k  mecz('+a+', '+b+', k) + mecz('+c+', '+d+', k) ≤ 1'}[kind]
}
function add(r){
 const n={tv:2,ban:2,home:1,away:1,security:2,logic:2,separate:4}[r.kind]
 const item=input(r.kind,r.clubs.slice(0,n),r.round)
 if(r.kind==='logic')Object.assign(item,{op:r.op,roles:[...r.roles]})
 if(new Set(item.clubs).size!==n)err='Wybierz różne drużyny.'
 else if(rules.some((q,i)=>i!==editing&&desc(q)===desc(item)))err='Ta reguła jest już na liście.'
 else{if(editing>=0)rules[editing]=item;else rules.push(item);air=null;airResult=null;editing=-1;err='';result=null;}
 render()
}
function removeRule(i){
 if(editing===i)editing=-1
 else if(editing>i)editing--
 air=null;airResult=null;rules.splice(i,1);result=null;err='';render()
}
async function post(path,payload){
 const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
 if(!response.ok)throw Error('Sprawdź połączenie z lokalnym serwerem.')
 const data=await response.json()
 if(data.error)throw Error(data.error)
 return data
}
async function generate(){
 if(busy)return
 if(editing>=0){err='Zapisz lub anuluj edycję reguły.';render();return}
 busy=true;err='';render()
 try{
  if(leagueWeekends.length!==34||leagueWeekends.flat().some(blackout))throw Error('Kalendarz zawiera niedostępne terminy.')
  const rules=activeSeason(); result=(await post('/plan',{rules})).rounds;air=null;airResult=null;roundsCache.clear()
  cfg.round=rules.at(-1)?.round||1
  if(rules.at(-1)?.kind==='separate')cfg.round=rules.find(r=>r.kind==='tv')?.round||1
  busy=false;if(s===1)location.hash='2'
 }catch(e){err=e.message;busy=false;render()}
}
let editing=-1
const base=['Zakaz gry w przerwach reprezentacyjnych','Każdy klub gra raz w kolejce','Każda para rozgrywa dwa mecze','Najwyżej 3 mecze z rzędu u siebie lub na wyjeździe','Po 17 kolejkach rewanż ze zmianą gospodarza']
function editRule(i){
 const item=rules[i];editing=i;err=''
 draft=input(item.kind,[...item.clubs,...clubs.filter(t=>!item.clubs.includes(t))].slice(0,4),item.round)
 if(item.kind==='logic')Object.assign(draft,{op:item.op,roles:[...item.roles]})
 render()
 document.querySelector('.compose select')?.focus({preventScroll:true})
}
function resultScreen(){
 const rules=activeSeason().reverse()
 const r=cfg.round
 function matches(p,rule){
   if(rule.kind==='logic')return (!rule.round||rule.round===r)&&rule.clubs.some(x=>p.includes(x))
   if(['tv','home','away'].includes(rule.kind))return rule.round===r&&rule.clubs.every(x=>p.includes(x))
   return rule.kind==='separate'&&[rule.clubs.slice(0,2),rule.clubs.slice(2)].some(pair=>pair.every(x=>p.includes(x)))
 }
 function jump(rule){
   const numbers=rule.kind==='separate'?rule.clubs.filter((_,i)=>i%2===0).map((_,i)=>1+result.findIndex(g=>g.some(p=>rule.clubs.slice(i*2,i*2+2).every(t=>p.includes(t))))):rule.kind==='security'||!rule.round?[]:[rule.round]
   return numbers.map(x=>'<button class="jump" onclick="set(\'round\','+x+')">K'+x+'</button>').join('')
 }
 const rail=result.map((_,i)=>'<button class="'+(breakAfter(i+1)?'beforePause':'')+'" title="'+weekendLabel(i+1)+(breakAfter(i+1)?' · potem przerwa reprezentacyjna':'')+'" aria-label="Kolejka '+(i+1)+'" aria-pressed="'+(i===r-1)+'" onclick="set(\'round\','+(i+1)+')">'+(i+1)+'</button>').join('')
 const rows=result[r-1].map(p=>{
   const focus=rules.filter(rule=>matches(p,rule))
   return `<div class="fixture ${focus.length?'chosen':''}"><b>${p[0]}</b><span>–</span><b>${p[1]}</b>${focus.length?'<small>'+icon('check',14)+' '+(focus.some(t=>t.kind==='tv')?'TV':'Reguła')+'</small>':''}</div>`
 }).join('')
 const check=rules.map(x=>'<div class="check">'+icon('check',15)+'<div>'+desc(x)+'</div><div class="links">'+jump(x)+'</div></div>').join('')
 return layout('Ekstraklasa  /  Sezon 2024–25','Terminarz rozgrywek','18 klubów　 /　34 kolejki　 /　306 spotkań',`<div class="bar"><h2>Kolejka ${r} · ${weekendLabel(r)}</h2><button class="calendarLink" onclick="openCalendar()">${icon("calendar-days",16)} Kalendarz · 4 przerwy</button></div><div class="strip">${rail}</div><div class="fixtures">${rows}</div>`,`<div>${badge(icon('check-check',16)+' Sprawdzono '+(base.length+rules.length)+' z '+(base.length+rules.length))}</div><h2>Spełnione wymagania</h2><div class="verified checks">${base.map(x=>'<div class="check">'+icon('check',15)+x+'</div>').join('')}${check}</div><button class="secondary" onclick="download('Terminarz',[['Kolejka','Od','Do','Gospodarz','Gość'],...result.flatMap((g,i)=>g.map(p=>[i+1,leagueWeekends[i][0],leagueWeekends[i][2],...p]))])">${icon('download')} Pobierz cały sezon CSV</button><small>${breakAfter(r)?'Po tej kolejce reprezentacja gra w oknie '+interval(breakAfter(r))+'. Liga wraca '+dayLabel(leagueWeekends[r][0])+'.':'Czerwone znaczniki wskazują ostatnie kolejki przed przerwami reprezentacyjnymi.'}</small>`)
}
