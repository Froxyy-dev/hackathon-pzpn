// Demonstracyjne preferencje są przypisane do par z wygenerowanej kolejki.
const slots=['Pt 18:00','Pt 20:30','Sob 12:15','Sob 14:45','Sob 17:30','Sob 20:15','Nd 12:15','Nd 14:45','Nd 17:30']
const windows=['Wieczór (od 17:30)','Przed 16:00','Piątek','Sobota','Niedziela','12:15',...slots]
const inWindow=(slot,w)=>w===slot||[
 +slot.split(' ')[1].slice(0,2)>=17,+slot.split(' ')[1].slice(0,2)<16,
 slot.startsWith('Pt'),slot.startsWith('Sob'),slot.startsWith('Nd'),slot.endsWith('12:15')
][windows.indexOf(w)]
let air,airResult,airError=''
let seasonKey, roundsCache=new Map()
function loadAir(round){
 if(seasonKey!==result||!air){roundsCache.clear();seasonKey=result}
 airError='';airResult=null
 if(roundsCache.has(round)){air=roundsCache.get(round);return}

 air=makeAir(round)
 roundsCache.set(round,air)
}
function makeAir(round){
 const pairs=(result||plan())[round-1].map(p=>p.join(' – '))
 const ordered=[]
 for(const team of ['Legia','Raków','Motor','Śląsk','Pogoń','Widzew','Cracovia','Lechia','Stal']){
   const match=pairs.find(p=>p.split(' – ').includes(team))
   if(!ordered.includes(match))ordered.push(match)
 }
 for(const p of pairs)if(!ordered.includes(p))ordered.push(p)
 const items=[
 [0,5,'exclude','Transmisje'],[1,5,'exclude','Transmisje'],
 [6,1,'require','Oświetlenie'],[3,2,'exclude','Stadion'],
 [8,11,'exclude','Stadion'],[4,6,'exclude','Dojazd'],
 [1,11,'high','Transmisje'],[0,0,'high','Transmisje'],
 [2,3,'prefer','Promocja'],[3,4,'prefer','Kibice'],
 [4,1,'prefer','Dojazd'],[5,7,'prefer','Transmisje'],
 [7,3,'prefer','Kibice'],[8,1,'prefer','Oświetlenie']
 ].map(([i,w,kind,source])=>({match:ordered[i],window:windows[w],kind,source}))
 return {round,pairs,pinned:items.slice(0,3),items:items.reverse(),top:ordered[0]}
}
const weights={prefer:1,high:4,priority:12}
function respects(rule,time){
 const hit=inWindow(time,rule.window)
 return rule.kind==='exclude'?!hit:hit
}
// Każdy stan opisuje zajęte pasma. Zachowujemy najlepszy przydział dla tego zbioru.
function assignTimes(){
 const outcome=solveAir(air)
 airError=outcome.error||'';airResult=outcome.error?null:outcome
 return !!airResult
}
function solveAir(air,original=null,available=slots,dateFor=t=>matchDate(air.round,t)){
 const active=air.items.filter(r=>!r.off)
 let states=new Map([[0,{score:0,allocation:[]}]])
 for(const match of air.pairs){
   const next=new Map()
   const constraints=active.filter(r=>r.match===match)
   available.forEach((time,i)=>{
     if(blackout(dateFor(time)))return
     const unmet=constraints.filter(r=>!respects(r,time))
     if(unmet.some(r=>!weights[r.kind]))return
     const loss=unmet.reduce((sum,r)=>sum+weights[r.kind],0)
     for(const [mask,state] of states){
       const bit=1<<i
       if(mask&bit)continue
       // Jeden punkt preferencji przeważa nad zmianą wszystkich dziewięciu godzin.
       const score=state.score-10*loss-(original&&original[match]!==time?1:0)
       if((next.get(mask|bit)?.score??-Infinity)<score)
         next.set(mask|bit,{score,allocation:[...state.allocation,time]})
     }
   })
   states=next
 }
 const solution=states.get((1<<available.length)-1)
 if(!solution){
   const dead=air.pairs.find(m=>!available.some(t=>active.every(r=>r.match!==m||weights[r.kind]||respects(r,t))))
   const error=dead?dead+' nie ma wolnego pasma. Zmień wykluczenia lub wymagania.':'Kilka meczów wymaga tych samych pasm. Zmień jeden z warunków na preferencję.'
   return {error}
 }
 const byMatch=Object.fromEntries(air.pairs.map((m,i)=>[m,solution.allocation[i]]))
 const soft=active.filter(r=>weights[r.kind]).sort((a,b)=>weights[b.kind]-weights[a.kind])
 const missed=soft.filter(r=>!respects(r,byMatch[r.match]))
 return {byMatch,soft,missed,hard:active.length-soft.length}
}
function prime(){
 if(!air)loadAir(result?cfg.round:15)
 if(s===3||!airResult)return '<div id="studio"></div>'
 const {byMatch,soft,missed,hard}=airResult
 const focus=soft[0]?.match||air.top
 const days=['Piątek','Sobota','Niedziela'].map((day,d)=>'<section><div class="day">'+day+' · '+dayLabel(leagueWeekends[air.round-1][d])+'</div>'+slots.filter(t=>t.startsWith(['Pt','Sob','Nd'][d])).map(time=>{
 const match=air.pairs.find(m=>byMatch[m]===time)
 return `<div class="game ${match===focus?'hot':''}"><small>${time.split(' ')[1]}</small>${match}</div>`
 }).join('')+'</section>').join('')
 const report=[...missed,...soft.filter(r=>!missed.includes(r))].map(r=>`<div class="airLine"><b>${r.match}</b>${badge(byMatch[r.match],missed.includes(r))}<small>${missed.includes(r)?'Poza preferencją':'Zgodnie z preferencją'} · ${r.window}</small></div>`).join('')
 return layout('Kolejka '+air.round+' / Symulacja transmisji',focus+' · '+byMatch[focus],'9 meczów w 9 pasmach',`<div class="calendar">${days}</div>`,`<div>${badge('Spełnione warunki obowiązkowe · '+hard+'/'+hard)}</div><h2>Preferencje · ${soft.length-missed.length} z ${soft.length}</h2><div class="airReport">${report||'Brak aktywnych preferencji'}</div><button class="secondary" onclick="go(3)">Zmień reguły godzin</button>`)
}
