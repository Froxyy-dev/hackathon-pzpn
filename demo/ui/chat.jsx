import React,{useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Sparkles,ArrowUp,X,Check,MessageCirclePlus} from 'lucide-react'

const names={1:'Plan sezonu',3:'Pasma TV',5:'Sędziowie',7:'Forma'}
const context=()=>s<3?1:s<5?3:s<7?5:s<9?7:1
const plain=t=>t.toLowerCase().replaceAll('ł','l').normalize('NFD').replace(/[\u0300-\u036f]/g,'')
const aliases={Motor:'motor',Śląsk:'slask',Legia:'legi',Lech:'lech(?!i)',Lechia:'lechi',Pogoń:'pogon',Raków:'rakow',Cracovia:'cracov',Zagłębie:'zaglebi',Jagiellonia:'jagiellon',Górnik:'gornik',Puszcza:'puszcz',Korona:'koron'}
function teamsIn(t){
 return clubs.map(team=>[team,t.search(new RegExp('\\b'+(aliases[team]||plain(team))))]).filter(([,i])=>i>=0).sort((a,b)=>a[1]-b[1]).map(([team])=>team)
}
function slotFor(t){
 if(/bez oswietlenia|brak oswietlenia|nie ma oswietlenia|przed 16|za dnia/.test(t))return windows[1]
 const day=/piat/.test(t)?2:/sobot/.test(t)?3:/niedziel/.test(t)?4:0
 const time=t.match(/\b(\d{1,2})[:.](\d\d)\b/)
 if(time){
   const hits=slots.filter(x=>(!day||inWindow(x,windows[day]))&&x.endsWith(time[1]+':'+time[2]))
   if(hits.length===1)return hits[0]
   if(!day&&time[0]==='12:15')return '12:15'
   throw Error('Nie widzę takiego pasma. Podaj dzień i godzinę, np. sobota 20:15 albo niedziela 17:30.')
 }
 if(day&&/wiecz/.test(t))return ['','','Pt 20:30','Sob 20:15','Nd 17:30'][day]
 if(day)return windows[day]
 if(/wiecz/.test(t))return windows[0]
 throw Error('Jakie pasmo wybrać? Dopisz dzień, godzinę albo „wieczorem”.')
}
const roundOf=t=>Number(t.match(/(?:kolej\w*\s*(?:nr\.?\s*)?|\bk\s*)(\d+)/)?.[1]||t.match(/(\d+)\.?\s*kolej/)?.[1]||(/otwar|rozpocz|pierwsz|inaugur/.test(t)?1:0))
function ideas(tab){
 const top=air?.top||makeAir(result?cfg.round:15).top
 return {1:['Motor ma rozpocząć sezon u siebie','Stadion Legii jest zamknięty w 4. kolejce','Jeśli Motor gra u siebie w 1. kolejce, to Lech gra na wyjeździe.'],3:[top+' najlepiej w niedzielę o 17:30',top+' nie może grać w piątek'],5:['Maksymalnie 4 zmiany na kolejkę','Wyklucz sędziów z miasta obu klubów'],7:['Motor w soboty o 20:15 od 21 do 26 kolejki','Śląsk u siebie w niedzielę od 21 do 34 kolejki']}[tab]
}
async function interpret(text,tab,useModel){
 const t=plain(text),teams=teamsIn(t),k=roundOf(t)
 if(tab===5){
   const limit=Number(t.match(/\b(\d+)\b/)?.[1])
   if(limit&&/zmian/.test(t)){
     if(![2,4,6,9].includes(limit))throw Error('Wybierz limit 2, 4, 6 lub 9 zmian w kolejce.')
     return {label:'Maksymalnie '+limit+([2,4].includes(limit)?' zmiany':' zmian')+' w każdej kolejce',data:{limit}}
   }
   const key=/miast|lokaln/.test(t)?'city':/kolejn|pod rzad|po sobie/.test(t)?'repeat':/rozloz|rozdziel|rownomier|sprawiedli/.test(t)?'fair':null
   if(!key)throw Error('Mogę zmienić limit zmian, wykluczenie miasta klubów lub preferencje rotacji sędziów.')
   const enabled=!/wylacz|pozwol|dopus[czt]|zezwol|nie wyklucz/.test(t)
   return {label:(enabled?'Włącz · ':'Wyłącz · ')+({city:'Wykluczenie miasta obu klubów',repeat:'Unikaj tego samego klubu w kolejnych kolejkach',fair:'Rozdziel mecze klubu między arbitrów'})[key],data:{[key]:enabled}}
 }
 if(!teams.length)throw Error('Którego klubu dotyczy prośba? Podaj jego nazwę, np. Motor Lublin.')
 if(tab===1){
   if(/\d:\d|wiecz|sobot|niedziel|piat/.test(t))throw Error('To brzmi jak wybór pasma. Wybierz „Pasma TV” w czacie i wyślij ponownie.')
   if(k>34)throw Error('Wybierz kolejkę od 1 do 34.')
   if(!useModel&&(/\b(jesli|jezeli|gdy|lub)\b/.test(t)||(t.match(/u siebie|wyjezdzie|gospodarz|wyjazd/g)||[]).length>=2&&teams.length===2))throw Error('Włącz model lub wybierz formułę logiczną w formularzu.')
   if(useModel){
     const {provider,...rule}=await post('/ai',{text})
     if(rule.kind==='logic'&&(teams.length!==2||!rule.clubs.every(c=>teams.includes(c))))throw Error('Podaj dokładnie dwa kluby i rolę każdego z nich.')
     return {data:rule,label:desc(rule),detail:types[rule.kind]+' · '+provider+(result?' · Wymaga ponownego ułożenia sezonu.':'')}
   }
   let rule
   const home=/u siebie|gospodarz|wlasn.*publiczn/.test(t)
   const away=/wyjaz|zamkn|remont|niedostep|nie .*u siebie/.test(t)
   if(teams.length===4&&/rozdziel|roznych|osobn/.test(t))rule=input('separate',teams)
   else if(teams.length===2&&/jednoczes|rownoczes/.test(t)&&home)rule=input('security',teams)
   else if(teams.length===1&&k&&(home||away))rule=input(away?'away':'home',teams,k)
   else if(teams.length===2&&k)rule=input(/zakaz|nie |poza/.test(t)?'ban':'tv',teams,k)
   else if(!k&&teams.length===1&&!/kolej/.test(t))throw Error('Dopisz numer kolejki i podaj, czy klub ma grać u siebie, czy na wyjeździe.')
   else throw Error('Włącz model lub dopisz rodzaj reguły i kolejkę.')
   return {data:rule,label:desc(rule),detail:types[rule.kind]+(result?' · Po zmianie trzeba wygenerować sezon ponownie.':'')}
 }
 if(teams.length>2)throw Error('Podaj jeden mecz na raz.')
 const slot=slotFor(t)
 if(tab===3){
   const round=k||air?.round||(result?cfg.round:15)
   if(round<1||round>34)throw Error('Wybierz kolejkę od 1 do 34.')
   const list=makeAir(round).pairs
   const match=list.find(m=>teams.every(c=>m.split(' – ').includes(c)))
   if(!match)throw Error('Ta para nie gra w K'+round+'. Podaj inną kolejkę lub nazwę jednego klubu.')
   const light=/bez oswietlenia|brak oswietlenia|nie ma oswietlenia/.test(t)
   const kind=light?'require':/wyklucz|nie |zakaz|poza|zabron/.test(t)?'exclude':/musi|tylko|wymag|koniecznie/.test(t)?'require':'priority'
   return {data:{match,window:slot,kind,source:light?'Oświetlenie':'Transmisje'},round,season:result,label:match+' · '+slot,detail:'K'+round+' · '+({exclude:'Wykluczenie',require:'Wymagane pasmo',priority:'Najwyższy priorytet'})[kind]}
 }
 if(/wyklucz|nie |zakaz|musi/.test(t))throw Error('Forma obsługuje preferowane pasma. Warunki obowiązkowe dodaj w module Pasma TV.')
 const nums=t.replace(/\d+[:.]\d\d/g,'').match(/\d+/g)?.map(Number)||[]
 const start=nums[0]||21,end=nums[1]||(!/od |konca/.test(t)&&nums.length?start:34)
 if(start<21||end>34||start>end)throw Error('Kolejki 1–20 są zamknięte. Podaj zakres od 21 do 34.')
 const home=/u siebie|gospodarz/.test(t)
 return {data:{club:teams[0],rival:teams[1],window:slot,home,start,end,active:true,source:'Organizator',reason:text},label:teams.join(' – ')+(home?' u siebie':'')+' · '+slot,detail:'Preferencja · K'+start+'–'+end}
}
function applyRule({tab,data,round,season}){
 if(busy)throw Error('Poczekaj na zakończenie generowania.')
 if(tab===1){
   if(editing>=0)throw Error('Najpierw zapisz lub anuluj edycję formularza.')
   const duplicate=rules.find(r=>desc(r)===desc(data))
   if(duplicate&&!duplicate.off)throw Error('Ta reguła jest już aktywna.')
   if(duplicate)duplicate.off=false
   else rules.push(data)
   result=air=airResult=null;err=''
 }else if(tab===3){
   if(season!==result)throw Error('Terminarz się zmienił. Wyślij prośbę ponownie.')
   const schedule=air&&seasonKey===result?roundsCache.get(round)||makeAir(round):makeAir(round)
   const duplicate=schedule.items.find(r=>['match','window','kind'].every(key=>r[key]===data[key]))
   if(duplicate&&!duplicate.off)throw Error('Ta reguła jest już aktywna.')
   loadAir(round)
   if(duplicate)duplicate.off=false
   else air.items.push(data)
 }else if(tab===5)Object.assign(refSettings,data)
 else{
   const duplicate=recommendations.find(r=>['club','window','rival','home','start','end'].every(key=>(r[key]||false)===(data[key]||false)))
   if(duplicate)duplicate.active=true
   else recommendations.unshift(data)
 }
 if(s===tab)render()
 else go(tab)
}
function Chat({step}){
 const [open,setOpen]=useState(()=>new URLSearchParams(location.search).has("chat")),[tab,setTab]=useState(context)
 const [provider,setProvider]=useState('Model AI')
 useEffect(()=>{
   if(!open||tab!==1)return
   const refresh=()=>post('/provider',{}).then(d=>{setProvider(d.provider);if(!d.provider)enableModel(false)}).catch(()=>setProvider('Model AI'))
   refresh()
   window.addEventListener('focus',refresh)
   return ()=>window.removeEventListener('focus',refresh)
 },[open,tab])
 const [useModel,enableModel]=useState(true)
 const [history,setHistory]=useState([]),[proposal,setProposal]=useState(null)
 const [draft,setDraft]=useState(''),[loading,setLoading]=useState(false)
 const inputRef=useRef(null),log=useRef(null),version=useRef(0)
 const append=m=>setHistory(h=>[...h,m])
 const firstPlan=useRef(true)
 useEffect(()=>{
   setTab(context())
   if(step===0){firstPlan.current=true;version.current++;setLoading(false);setProposal(null);setHistory([]);setDraft('')}
   if(step===1&&firstPlan.current){
     firstPlan.current=false
     if(matchMedia('(min-width:1180px)').matches)setOpen(true)
   }
 },[step])
 useEffect(()=>{
   window.toggleRuleChat=(force)=>setOpen(v=>force??!v)
   document.body.classList.toggle('chatOpen',open)
   document.querySelector('#chatToggle')?.setAttribute('aria-expanded',String(open))
   },[open,step])
 useEffect(()=>{
   if(!open)return
   if(matchMedia('(max-width:1179px)').matches)document.getElementById('ruleChat').scrollIntoView({block:'start'})
   if(matchMedia('(pointer:fine)').matches)inputRef.current?.focus({preventScroll:true})
 },[open])
 useEffect(()=>{if(log.current)log.current.scrollTop=log.current.scrollHeight},[open,history,loading,proposal,tab])
 async function send(text){
   if(!text.trim()||loading)return
   const id=++version.current
   setDraft('');setProposal(null);setLoading(true);append({user:true,text})
   try{const p=await interpret(text.trim(),tab,useModel);if(version.current===id)setProposal({...p,tab,text})}
   catch(e){if(version.current===id){append({text:e.message});setDraft(text)}}
   finally{if(version.current===id)setLoading(false)}
 }
 function confirm(){
   try{applyRule(proposal);append({text:'Zapisano · '+proposal.label});setProposal(null)}
   catch(e){append({text:e.message});setProposal(null)}
 }
 function close(){setOpen(false);document.querySelector('#chatToggle')?.focus()}
 if(!open)return null
 return <section className="conversation" aria-label="Czat reguł" onKeyDown={e=>{if(e.key==='Escape')close();e.stopPropagation()}}>
 <div className="chatTitle"><Sparkles/>Asystent reguł<button title="Nowa rozmowa" aria-label="Nowa rozmowa" onClick={()=>{version.current++;setLoading(false);setProposal(null);setHistory([]);setDraft('')}}><MessageCirclePlus/></button><button aria-label="Zamknij czat" onClick={close}><X/></button></div>
 <div className="chatTabs">{Object.entries(names).map(([id,title])=><button key={id} aria-pressed={tab===+id} onClick={()=>setTab(+id)}>{title}</button>)}</div>
 {tab===1&&<label className="modelToggle"><input type="checkbox" checked={useModel} disabled={loading||!provider} onChange={e=>enableModel(e.target.checked)}/>{useModel?provider:'Szybki parser · bez modelu'}</label>}
 <div className="chatLog" ref={log} aria-live="polite">
 {!history.length&&<div className="chatHello"><h2>Co uwzględnić w planie?</h2>Opisz jedną zasadę własnymi słowami. Zanim ją zapiszę, pokażę Ci, jak ją rozumiem.</div>}
 {history.map((m,i)=><div key={i} className={m.user?'mine':'answer'}>{m.text}</div>)}
 {loading&&<p>Odczytuję prośbę… <button onClick={()=>{version.current++;setLoading(false);setDraft(history.at(-1).text)}}>Anuluj</button></p>}
 {proposal&&<div className="chatCard"><small>{names[proposal.tab]}</small><b>{proposal.label}</b>{proposal.tab===1&&<code className="logicPreview">{formula(proposal.data)}</code>}<span>{proposal.detail}</span>
 <button className="save" onClick={confirm}><Check/>Potwierdź i zapisz</button>
 <div><button onClick={()=>{setDraft(proposal.text);setTab(proposal.tab);setProposal(null);inputRef.current.focus()}}>Popraw</button><button onClick={()=>setProposal(null)}>Odrzuć</button></div></div>}
 </div>
 {!loading&&!proposal&&<div className="chatIdeas">{ideas(tab).map(t=><button key={t} onClick={()=>send(t)}>{t}</button>)}</div>}
 <form onSubmit={e=>{e.preventDefault();send(draft)}}><textarea aria-label="Wiadomość do asystenta" ref={inputRef} maxLength={320} placeholder="Opisz regułę…" rows={2} value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send(draft)}}}/><button disabled={loading||!draft.trim()} aria-label="Wyślij"><ArrowUp/></button></form>
 </section>
}
let root
window.syncChat=()=>{
 root??=createRoot(document.querySelector('#ruleChat'))
 root.render(<Chat step={s}/>)
}
