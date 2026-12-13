// Obsady z komunikatów, miasta klubów i baz podane w przybliżeniu.
const homeCity={Cracovia:'Kraków',GKS:'Katowice',Górnik:'Zabrze',Jagiellonia:'Białystok',Korona:'Kielce',Lech:'Poznań',Lechia:'Gdańsk',Legia:'Warszawa',Motor:'Lublin',Piast:'Gliwice',Pogoń:'Szczecin',Puszcza:'Niepołomice',Radomiak:'Radom',Raków:'Częstochowa',Stal:'Mielec',Widzew:'Łódź',Zagłębie:'Lubin',Śląsk:'Wrocław'}
const centers={Zabrze:[18.79,50.32],Kielce:[20.63,50.87],Gdańsk:[18.65,54.35],Gliwice:[18.67,50.29],Niepołomice:[20.22,50.04],Radom:[21.15,51.4],Częstochowa:[19.12,50.81],Lubin:[16.2,51.4],Wyszowate:[21.8,53.92],Opole:[17.93,50.67],'Piekary Śląskie':[18.95,50.38],Płock:[19.71,52.55],Słupsk:[17.03,54.46]}
function distance(city,team){
 if(!city)return 0
 const [a,b,x,y]=[...pos[city],...pos[homeCity[team]]].map(v=>v*Math.PI/180)
 return Math.round(6371*Math.acos(Math.min(1,Math.sin(b)*Math.sin(y)+Math.cos(b)*Math.cos(y)*Math.cos(x-a))))
}
const fmt=n=>n.toLocaleString('pl-PL')
// DESNZ 2025, Passenger vehicles, average car, kg CO2e / vehicle km.
const vehicleFactors={average:0.16725,petrol:0.16272,diesel:0.17304,hybrid:0.12825}
const refDefaults=()=>({vehicle:'average',returnTrip:false,city:true,repeat:true,fair:true,limit:9,round:1,after:true})
let refSettings=refDefaults()
// Te cztery spotkania miały osobne komunikaty z powodu przesuniętych terminów.
const postponed=['Śląsk/Radomiak','Motor/Jagiellonia','Pogoń/Motor','Widzew/Legia']
function compareSeason(){
 const {city,repeat,fair,limit}=refSettings
 const past=new Map(),rows=[]
 appointments.forEach((matches,k)=>{
   const costs=matches.map(([h,a],i)=>matches.map(([,,ref,from],j)=>{
     const fixed=([x,y,,base])=>!base||postponed.includes(x+'/'+y)
     if((fixed(matches[i])||fixed(matches[j]))&&i!==j)return Infinity
     if(city&&[homeCity[h],homeCity[a]].includes(from))return Infinity
     const history=past.get(ref)||[]
     const seen=history.filter(g=>g.teams.includes(h)||g.teams.includes(a))
     const penalty=(repeat&&seen.some(g=>g.k===k-1)?1000:0)+(fair?seen.length*45:0)
     return distance(from,h)+penalty
   }))
   // Ta sama pula sędziów w kolejce zachowuje ich liczbę spotkań w sezonie.
   let states=new Map([[0,{cost:0,order:[],mask:0,changes:0}]])
   for(const [i,row] of costs.entries()){
     const next=new Map()
     for(const st of states.values())for(const [j,value] of row.entries()){
       const changes=st.changes+(i!==j)
       if(!Number.isFinite(value)||changes>limit||st.mask&(1<<j))continue
       const mask=st.mask|(1<<j),key=mask*10+changes,cost=st.cost+value
       if(cost<(next.get(key)?.cost??Infinity))next.set(key,{mask,changes,cost,order:[...st.order,j]})
     }
     states=next
   }
   const best=[...states.values()].sort((a,b)=>a.cost-b.cost)[0]
   if(!best)throw Error('K'+(k+1)+' · Zwiększ limit zmian lub wyłącz ograniczenie miasta.')
   matches.forEach(([h,a,ref,from],i)=>{
     const [,,name,base]=matches[best.order[i]]
     if(!past.has(name))past.set(name,[])
     past.get(name).push({teams:[h,a],k})
     rows.push({k:k+1,h,a,ref,from,name,base,old:distance(from,h),km:distance(base,h)})
   })
 })
 return rows
}
// Punktem wyjścia są wyniki historyczne, a propozycje dotyczą bieżącego wariantu.
function streak(team){
 let wins=0
 for(const [,home,away,h,a] of [...played].reverse()){
   if(team!==home&&team!==away)continue
   if(team===home?h<=a:a<=h)break
   wins++
 }
 return wins
}
function signals(){
 return [
   ...clubs.map(club=>({club,wins:streak(club)})).filter(t=>t.wins>=3)
     .sort((a,b)=>b.wins-a.wins).map(({club,wins})=>({
       source:'Forma',reason:wins+' zwycięstwa z rzędu',club,window:'Sob 20:15',start:21,end:25,active:club==='Motor'
     })),
   ...[['Zagłębie','Śląsk','Derby Dolnego Śląska'],['Górnik','GKS','Derby na Śląsku']].map(([club,rival,reason])=>({
     source:'Rywalizacja',reason,club,rival,window:'Nd 17:30',start:21,end:34,active:false
   }))
 ]
}
let recommendations=signals()
function futureSchedule(){
 const rows=[]
 for(let k=21;k<=34;k++){
   const schedule=(seasonKey===result&&air&&roundsCache.get(k))||makeAir(k)
   const extra=[]
   for(const rule of recommendations){
     if(!rule.active||k<rule.start||k>rule.end)continue
     const match=schedule.pairs.find(m=>{
       const pair=m.split(' – ')
       return pair.includes(rule.club)&&(!rule.home||pair[0]===rule.club)&&(!rule.rival||pair.includes(rule.rival))
     })
     if(match)extra.push({match,kind:'priority',window:rule.window,source:rule.source})
   }
   const before=solveAir(schedule)
   const after=extra.length?solveAir({...schedule,items:[...schedule.items,...extra]},before.byMatch):before
   if(!before.byMatch||!after.byMatch)throw Error('K'+k+' · Sprawdź sprzeczne wymagania w pasmach TV.')
   for(const m of schedule.pairs){
     const requests=extra.filter(r=>r.match===m)
     const old=before.byMatch[m],time=after.byMatch[m]
     rows.push({k,m,old,time,requests,ok:requests.every(r=>respects(r,time))})
   }
 }
 return rows
}
