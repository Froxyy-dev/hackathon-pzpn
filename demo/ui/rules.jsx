import React,{useState} from 'react'
import {flushSync} from 'react-dom'
import {createRoot} from 'react-dom/client'
import * as Select from '@radix-ui/react-select'
import * as Switch from '@radix-ui/react-switch'
import './chat.jsx'
import {useReactTable,getCoreRowModel} from '@tanstack/react-table'
import {Search,Check,ChevronDown,LockKeyhole,Plus,Trash2,Pencil,Sparkles,SlidersHorizontal,CalendarDays,Sun,House,ShieldCheck,Tv,Users,MapPin,ArrowRightLeft,Ban,Clock3,Radio,Star,ChevronRight,RotateCcw} from 'lucide-react'

const timeTypes={priority:'Najwyższy priorytet',high:'Ważna preferencja',prefer:'Preferencja',require:'Wymagane pasmo',exclude:'Wykluczenie'}
const symbols={tv:Tv,home:House,away:MapPin,security:ShieldCheck,separate:ArrowRightLeft,ban:Ban,priority:Star,high:Radio,prefer:Clock3,exclude:Ban,require:Sun}
const category={logic:'Organizator',tv:'Telewizja',home:'Klub',away:'Stadion',security:'Bezpieczeństwo',separate:'Terminarz',ban:'Terminarz'}
const range=Array.from({length:34},(_,i)=>String(i+1))
let root,airEdit=-1,airDraft,previousAir
function resetAirForm(){
 previousAir=air;airEdit=-1;airDraft={match:air.top,kind:'priority',window:'Nd 17:30',source:'Transmisje'}
}
function Pick({label,values,value,change}){
 const options=Array.isArray(values)?values.map(x=>[x,x]):Object.entries(values)
 return <div className="pick"><span>{label}</span><Select.Root value={String(value)} onValueChange={change}>
 <Select.Trigger aria-label={label}><Select.Value/><ChevronDown/></Select.Trigger>
 <Select.Portal><Select.Content className="fly" position="popper" sideOffset={5} collisionPadding={10}><Select.Viewport>
 {options.map(([id,text])=><Select.Item key={id} value={id}><Select.ItemText>{text}</Select.ItemText><Select.ItemIndicator><Check/></Select.ItemIndicator></Select.Item>)}
 </Select.Viewport></Select.Content></Select.Portal></Select.Root></div>
}
function Editor({tv}){
 const [_,refresh]=useState(0)
 const edit=tv?airEdit:editing
 const form=tv?airDraft:draft
 const count={home:1,away:1,ban:2,tv:2,separate:4,security:2,logic:2}[form.kind]
 const update=patch=>{Object.assign(form,patch);refresh(n=>n+1)}
 function save(){
   if(!tv)return add(draft)
   if(air.items.some((x,i)=>i!==edit&&['kind','match','window'].every(k=>x[k]===form[k]))){airError='Ta reguła jest już na liście.';render();return}
   if(edit<0)air.items.push({...form})
   else air.items[edit]={...form,off:false}
   resetAirForm();airResult=null;airError='';render()
 }
 return <div className="editor">
 <h2>{edit>=0?'Edytuj regułę':'Nowa reguła'}</h2>
 <button className="chatHint" onClick={()=>window.toggleRuleChat(true)}><Sparkles/>Opisz regułę na czacie</button>
 {tv&&<Pick label="Spotkanie" values={air.pairs} value={form.match} change={match=>update({match})}/>}
 <Pick label={tv?'Znaczenie':'Rodzaj reguły'} values={tv?timeTypes:types} value={form.kind} change={kind=>update(kind==='logic'?{kind,op:'implies',roles:['home','away']}:{kind,round:form.round||1})}/>
 {tv?<><Pick label="Dzień lub godzina" values={windows} value={form.window} change={window=>update({window})}/>
 <Pick label="Zgłasza" values={['Transmisje','Stadion','Oświetlenie','Kibice','Dojazd','Promocja','Klub']} value={form.source} change={source=>update({source})}/>
 <small>{weights[form.kind]?'Wagi preferencji wynoszą 12, 4 i 1 pkt. Ta reguła daje '+weights[form.kind]+' pkt.':'Warunek obowiązkowy. Przy konflikcie zobaczysz, co zmienić.'}</small></>:<>
 <div className={count>1?'duo':''}>{form.clubs.slice(0,count).map((t,i)=><Pick key={i} label={count===1?'Klub':form.kind==='tv'?['Gospodarz','Gość'][i]:'Klub '+(i+1)} values={clubs} value={t} change={c=>{form.clubs[i]=c;update({})}}/>)}</div>
 {form.kind==='logic'&&<>
 <div className="duo">{form.roles.map((role,i)=><Pick key={i} label={'Rola '+(i+1)} values={{home:'U siebie',away:'Wyjazd'}} value={role} change={v=>update({roles:form.roles.map((x,j)=>j===i?v:x)})}/>)}</div>
 <Pick label="Operator" values={{implies:'⇒  Jeśli…, to…',and:'∧  Oba warunki',or:'∨  Co najmniej jeden'}} value={form.op} change={op=>update({op})}/>
 <code className="logicPreview">{formula(form)}</code></>}
 {['security','separate'].includes(form.kind)?<small>Reguła obejmuje cały sezon i rewanże.</small>:<Pick label="Kolejka" values={form.kind==='logic'?{0:'Każda kolejka',...Object.fromEntries(range.map(n=>[n,n]))}:range} value={form.round} change={n=>update({round:+n})}/>}
 </>}
 <button className="save" onClick={save}>{edit<0?<Plus/>:<Check/>}{edit<0?'Dodaj do listy':'Zapisz zmiany'}</button>
 {edit>=0&&<button onClick={()=>{if(tv)resetAirForm();else editing=-1;err=airError='';render()}}>Anuluj edycję</button>}
 </div>
}
const columns=[{accessorKey:'name'},{accessorKey:'group'},{accessorKey:'level'}]
function Library({tv}){
 const [q,search]=useState('')
 const [filter,choose]=useState('Wszystkie')
 const [_,refresh]=useState(0)
 const items=tv?air.items:rules
 const locked=tv?[]:base.map((name,i)=>({name,i:-i-1,group:'Liga',level:'Stała',kind:'fixed'}))
 const data=items.map((r,i)=>({...r,i,name:tv?r.match:desc(r),group:tv?r.source:category[r.kind],level:tv?timeTypes[r.kind]:'Obowiązkowa'})).reverse().concat(locked)
 // Zachowaj numery omawianych reguł także po dodaniu próśb z sali.
 const pinned=tv?air.pinned:initial().reverse().slice(0,3)
 const order=r=>{
   if(!tv&&r.i===-1)return 0
   const index=pinned.findIndex(x=>tv?x===items[r.i]:desc(x)===r.name)
   return index<0?100:index+1
 }
 data.sort((a,b)=>order(a)-order(b))
 const visible=data.filter(r=>(filter==='Wszystkie'||filter===r.group||filter===r.level)&&[r.name,r.group,r.level,r.window,types[r.kind]].join(' ').toLowerCase().includes(q.toLowerCase()))
 const table=useReactTable({data:visible,columns,autoResetPageIndex:false,getCoreRowModel:getCoreRowModel()})
 function invalidate(){
   if(!tv){result=null;air=null}
   airResult=null;err=airError='';refresh(n=>n+1)
 }
 function edit(i){
   collapsed=false; if(!tv)editRule(i)
   else{airEdit=i;airDraft={...items[i]};render()}
   requestAnimationFrame(()=>document.querySelector('.editor [role=combobox]')?.focus())
 }
 function remove(i){
   if(!confirm('Usunąć wybraną regułę?'))return
   if(!tv)return removeRule(i)
   items.splice(i,1);resetAirForm();invalidate();render()
 }
 return <div className="library">
 <div className="libTop"><h2>Reguły <span>{data.length}</span></h2>
 <label className="find"><Search/><input aria-label="Szukaj reguł" type="search" value={q} placeholder="Szukaj reguł…" onChange={e=>search(e.target.value)}/></label>
 <Pick label="Filtr reguł" value={filter} values={['Wszystkie',...new Set(data.flatMap(r=>[r.group,r.level]))]} change={choose}/><button className="paneToggle" onClick={()=>{collapsed=!collapsed;render()}}>{collapsed?<><Plus/>Nowa reguła</>:<>Ukryj formularz<ChevronRight/></>}</button></div>
 <div className="matrix" tabIndex={0} aria-label="Lista reguł">
 <table><thead><tr><th>{tv?'Spotkanie i pasmo':'Wymaganie'}</th><th>Źródło</th><th>Aktywne</th><th aria-label="Akcje"/></tr></thead>
 <tbody>{table.getRowModel().rows.map(({original:r})=>{
 const Glyph=symbols[r.kind]||ShieldCheck
 const number=visible.indexOf(r)+1
 const guide=!q&&filter==='Wszystkie'&&order(r)<100
 return <tr key={r.i} className={r.off?'off':(tv?airEdit:editing)===r.i&&r.i>=0?'selected':''}>
 <td><div className="subject"><span data-kind={r.kind} className={guide?'guideIndex':''}>{guide?number:<Glyph/>}</span><div><b>{r.name}</b><small>{tv?r.source==='Oświetlenie'&&r.kind==='require'?'Brak oświetlenia · '+r.window:r.level+' · '+r.window:r.kind==='logic'?formula(r):types[r.kind]||'Stała zasada rozgrywek'}</small></div></div></td>
 <td><span className="origin" data-kind={r.kind}>{r.group}</span></td>
 <td>{r.i<0?<LockKeyhole/>:<Switch.Root className="flip" aria-label={r.name+(r.window?' '+r.window:'')} checked={!r.off} onCheckedChange={on=>{items[r.i].off=!on;invalidate()}}><Switch.Thumb/></Switch.Root>}</td>
 <td>{r.i>=0&&<><button aria-label={'Edytuj '+r.name} title="Edytuj" onClick={()=>edit(r.i)}><Pencil/></button><button aria-label={'Usuń '+r.name} title="Usuń" onClick={()=>remove(r.i)}><Trash2/></button></>}</td></tr>
 })}</tbody></table>
 {!visible.length&&<p>Brak wyników. Zmień filtr lub wyszukiwane słowo.</p>}</div>
 <div className="summary"><span><Check/>Aktywne {data.filter(r=>!r.off).length} z {data.length}</span><span>{tv?'Jeden mecz na pasmo':'5 stałych zasad ligi'}</span></div>
 </div>
}
function Toggle({name,checked,change}){
 return <Switch.Root className="flip" aria-label={name} checked={checked} onCheckedChange={change}><Switch.Thumb/></Switch.Root>
}
function DataGrid({titles,children}){
 return <div className="matrix dataGrid" tabIndex={0}><table><thead><tr>{titles.map(t=><th key={t}>{t}</th>)}</tr></thead><tbody>{children}</tbody></table></div>
}
function RouteMap({rows,after}){
 return <svg className="routes" viewBox="0 0 760 680" role="img" aria-label="Trasy dojazdu arbitrów">
 {borders.map((d,i)=><path key={i} d={d} fill="#f3f5f8" stroke="#cdd4db" strokeWidth="1.5"/>)}
 {rows.map(r=>{
 const from=after?r.base:r.from
 if(!from)return null
 const [x,y]=coords(from),[a,b]=coords(homeCity[r.h])
 return <g key={r.h} stroke={after?'#08785f':'#db0021'}><title>{from} → {homeCity[r.h]}</title><path d={`M${x} ${y} Q${(a+x)/2+30} ${(b+y)/2} ${a} ${b}`} fill="none" strokeWidth="4"/><circle cx={x} cy={y} r={7} fill="white"/><rect x={a-6} y={b-6} width={12} height={12} fill="#191920"/></g>
 })}
 </svg>
}
function Referees(){
 const [,draw]=useState(0)
 const change=patch=>{Object.assign(refSettings,patch);draw(x=>x+1)}
 let all
 try{all=compareSeason()}catch(e){return <div className="studioTitle"><h2 role="alert">{e.message}</h2><button className="save" onClick={()=>change({limit:9})}>Zwiększ limit do 9</button></div>}
 const show=s===6, r=refSettings, rows=all.filter(x=>x.k===r.round)
 const sum=(list,key)=>list.reduce((n,x)=>n+x[key],0)
 const before=sum(all,'old'),after=sum(all,'km')
 const factor=vehicleFactors[r.vehicle]
 const emissions=km=>km*factor*(r.returnTrip?2:1)
 const tonnes=km=>(emissions(km)/1000).toLocaleString('pl-PL',{minimumFractionDigits:2,maximumFractionDigits:2})+' t CO₂e'
 const controls=[['city','Wyklucz miasto obu klubów','Warunek obowiązkowy'],['repeat','Unikaj tego samego klubu w kolejnych kolejkach','Silna preferencja'],['fair','Rozdziel mecze klubu między arbitrów','Preferuj rzadsze połączenia w sezonie']]
 return <><div className="studioTitle"><div><h1>{show?'Bilans dojazdów':'Obsady sędziowskie'}</h1><p>Ekstraklasa 2024/25 · 34 kolejki · 306 obsad według komunikatów PZPN</p></div>
 <div className="roundPick"><Pick label="Kolejka" values={range} value={r.round} change={v=>change({round:+v})}/></div></div>
 <div className="workbench analysisGrid"><div className="library">
 <div className="numbers"><div>Obsady PZPN<b>{fmt(before)} km</b></div>{show?<><div>Symulacja<b>{fmt(after)} km</b></div><div>Różnica w sezonie<b className="positive">{fmt(after-before)} km ({Math.round(100*(after-before)/before)}%)</b></div></>:<><div>Arbitrzy<b>{new Set(all.map(x=>x.ref)).size}</b></div><div>Trasy z danymi<b>303 / 306</b></div></>}</div>
 <div className="carbon">
 <div><strong>ESG · Emisje z dojazdów</strong><span>{tonnes(before)}{show?' → '+tonnes(after):''}</span>
 {show&&<b className="carbonDelta">{tonnes(Math.abs(before-after))} {before>=after?'mniej':'więcej'}</b>}</div>
 <small>Szacunek · 303 trasy · 1 auto na arbitra · {r.returnTrip?'tam i z powrotem':'w jedną stronę'} · <a target="_blank" rel="noopener" href="https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2025">{factor.toLocaleString('pl-PL',{maximumFractionDigits:5})} kg CO₂e/km · UK 2025 ↗</a></small>
 </div>
 <DataGrid titles={show?['Mecz · K'+r.round,'Przed','Po','Dystans','Zmiana']:['Mecz · K'+r.round,'Arbiter','Baza','Miasto klubu','Dystans']}>{rows.map(x=><tr key={x.h}><td><b>{x.h} – {x.a}</b></td><td>{x.ref}</td><td>{show?x.name:x.from||'Brak danych'}</td><td>{show?x.from?x.old+' → '+x.km+' km':'—':homeCity[x.h]}</td><td className={show&&x.km<x.old?'positive':''}>{x.from?(show?(x.km>x.old?'+':'')+(x.km-x.old):x.old)+' km':'—'}</td></tr>)}</DataGrid>
 <div className="summary">K{r.round} · {fmt(sum(rows,'old'))} km {show?' → '+fmt(sum(rows,'km'))+' km':''}
 <button onClick={()=>download('Obsady-sezon',[['Kolejka','Gospodarz','Gość','Przed','Baza','Po','Baza','Km przed','Km po','kg CO2e/km','Liczba odcinków','kg CO2e przed','kg CO2e po'],...all.map(x=>[x.k,x.h,x.a,x.ref,x.from,x.name,x.base,x.from?x.old:'',x.base?x.km:'',factor,r.returnTrip?2:1,x.from?emissions(x.old).toFixed(5):'',x.base?emissions(x.km).toFixed(5):''])])}>Pobierz porównanie CSV ↓</button></div></div>
 <div className="editor">{!show?<><h2>Zasady obsady</h2>{controls.map(([key,title,hint])=><div className="ruleOption" key={key}><div><b>{title}</b><small>{hint}</small></div><Toggle name={title} checked={r[key]} change={v=>change({[key]:v})}/></div>)}
 <Pick label="Samochód · emisje bezpośrednie" values={{average:'Średnia dla aut osobowych',petrol:'Benzyna',diesel:'Diesel',hybrid:'Hybryda'}} value={r.vehicle} change={vehicle=>change({vehicle})}/>
 <div className="ruleOption">Dolicz powrót do emisji<Toggle name="Dolicz powrót do emisji" checked={r.returnTrip} change={returnTrip=>change({returnTrip})}/></div>
 <Pick label="Maks. zmian na kolejkę" values={['2','4','6','9']} value={r.limit} change={v=>change({limit:+v})}/>
 <small>W każdej kolejce korzystamy z tej samej puli arbitrów. Każdy zachowuje liczbę spotkań w sezonie.</small></>:<>
 <h2>Trasy · K{r.round}</h2><div className="segmented">{['Przed','Po'].map((t,i)=><button key={t} aria-pressed={r.after===!!i} onClick={()=>change({after:!!i})}>{t}</button>)}</div>
 <RouteMap rows={rows} after={r.after}/><small>○ Baza arbitra　 ■ Miasto gospodarza</small><b>{all.filter(x=>x.ref!==x.name).length} zmienionych obsad w sezonie</b></>}</div></div>
 <div className="simulation">Szacunek w linii prostej, w jedną stronę. 303 trasy z podaną bazą. 3 bez bazy i 4 przełożone mecze pozostają bez zmian. <a href="sources.txt" target="_blank">Źródła PZPN ↗</a></div></>
}
function Monitor(){
 const [index,select]=useState(0)
 const [_,refresh]=useState(0)
 const [audience,setAudience]=useState({previous:'',current:''})
 const item=recommendations[index]
 function update(patch,i=index){Object.assign(recommendations[i],patch);refresh(x=>x+1)}
 function create(){select(recommendations.length);recommendations.push({club:'Lech',source:'Organizator',reason:'Własna preferencja',window:'Nd 17:30',start:21,end:34,active:true})}
 const report=s===8
 let rows
 try{rows=futureSchedule()}catch(e){return <h2 role="alert">{e.message}</h2>}
 const changed=rows.filter(x=>x.old!==x.time)
 const targets=rows.filter(x=>x.requests.length)
 const focus=rows.filter(x=>x.requests.length||x.old!==x.time).sort((a,b)=>a.k-b.k||b.requests.length-a.requests.length)
 return <><div className="studioTitle"><div><h1>{report?'Zmiany w terminarzu':'Forma i zainteresowanie'}</h1><p>Po 17 kolejkach · K18–20 zablokowane · K21–34 w planowaniu</p></div>
 {!report&&<button className="save" onClick={create}><Plus/>Dodaj regułę</button>}</div>
 {report?<div className="library">
 <div className="numbers"><div>Zmienione godziny<b>{changed.length} z {rows.length}</b></div><div>Mecze w wybranym paśmie<b>{targets.filter(x=>x.ok).length} z {targets.length}</b></div><div>Zmiany w K1–20<b className="positive">0</b></div></div>
 <DataGrid titles={['Kolejka','Spotkanie','Plan TV','Propozycja','Powód']}>{focus.map(x=><tr key={x.k+x.m}><td>K{x.k}</td><td><b>{x.m}</b></td><td>{x.old}</td><td className={x.ok&&x.requests.length?'positive':''}>{x.time}</td><td>{x.requests.map(r=>r.source).join(', ')||'Zwolnienie pasma'}{!x.ok?' · poza preferencją':''}</td></tr>)}</DataGrid>
 {!focus.length&&<p>Brak meczów spełniających wybrane kryteria.</p>}
 <div className="summary">Podgląd zmian · Bez publikacji<button onClick={()=>download('Pasma-K21-34',[['Kolejka','Mecz','Przed','Po'],...rows.map(x=>[x.k,x.m,x.old,x.time])])}>Pobierz {rows.length} spotkań CSV ↓</button></div></div>:
 <div className="workbench analysisGrid"><div className="library">
 <div className="libTop"><h2>Propozycje reguł</h2><small>Wyniki ligi do 2 grudnia 2024</small></div>
 <div className="scoreLine">{played.filter(g=>g.slice(1,3).includes(item.club)).slice(-4).map(([date,h,a,x,y])=><span key={date}><small>{date.slice(0,5)}</small>{h} <b>{x}–{y}</b> {a}</span>)}</div>
 <DataGrid titles={['Źródło i sygnał' ,'Klub','Zakres','Pasmo','Uwzględnij']}>{recommendations.map((x,i)=><tr key={i} className={i===index?'selected':''}>
 <td><button className="signal" onClick={()=>{select(i);setAudience({previous:'',current:''})}}><b>{x.source} <Pencil/></b><small>{x.reason}</small></button></td><td>{x.club}{x.rival?' – '+x.rival:''}</td><td>K{x.start}–{x.end}</td><td>{x.window}</td><td><Toggle name={x.source+' '+x.club} checked={x.active} change={v=>{select(i);update({active:v},i)}}/></td></tr>)}</DataGrid>
 <div className="summary">{recommendations.filter(x=>x.active).length} aktywne · {targets.length} spotkań objętych regułami<span><LockKeyhole/>K1–20 bez zmian</span></div></div>
 <div className="editor"><h2>{item.source}</h2>
 <details className="audience"><summary>Porównaj widownię · {item.club}</summary>
 <div className="duo">{['previous','current'].map((key,i)=><label className="pick" key={key}>{i?'Ostatni okres':'Poprzedni okres'}<input type="number" min="1" value={audience[key]} onChange={e=>setAudience({...audience,[key]:e.target.value})}/></label>)}</div>
 {+audience.previous>0&&+audience.current>0&&<button className="save" onClick={()=>{const pct=Math.round((audience.current/audience.previous-1)*100);recommendations.unshift({club:item.club,source:'Oglądalność',reason:'Zmiana widowni o '+pct+'%',window:'Wieczór (od 17:30)',start:21,end:25,active:false});select(0);setAudience({previous:'',current:''})}}>Dodaj propozycję · {Math.round((audience.current/audience.previous-1)*100)}%</button>}</details>
 {item.source==='Organizator'&&<label className="pick">Powód decyzji<input aria-label="Powód decyzji" value={item.reason} onChange={e=>update({reason:e.target.value})}/></label>}
 <div className="duo"><Pick label="Klub" values={clubs} value={item.club} change={club=>update({club,rival:'',source:'Organizator',reason:'Własna preferencja'})}/><Pick label="Rywal" values={['Dowolny',...clubs.filter(t=>t!==item.club)]} value={item.rival||'Dowolny'} change={v=>update({rival:v==='Dowolny'?'':v})}/></div>
 <Pick label="Preferowane pasmo" values={windows} value={item.window} change={window=>update({window})}/>
 <div className="duo"><Pick label="Od kolejki" values={range.slice(20)} value={item.start} change={v=>update({start:+v,end:Math.max(+v,item.end)})}/><Pick label="Do kolejki" values={range.slice(item.start-1)} value={item.end} change={v=>update({end:+v})}/></div>
 <div className="ruleOption">Tylko u siebie<Toggle name="Tylko u siebie" checked={!!item.home} change={home=>update({home})}/></div>
 <button className="save" onClick={()=>update({active:!item.active})}>{item.active?'Wyłącz regułę':'Uwzględnij regułę'}</button>
 </div></div>}
 <div className="simulation">Źródło formy · Football-Data, Ekstraklasa 2024/25. Preferencje dotyczą planu roboczego i respektują warunki TV.</div></>
}

let collapsed=false
function Studio(){
 if(s===5||s===6)return <Referees/>
 if(s===7||s===8)return <Monitor/>
 const tv=s===3
 if((err||airError||editing>=0)&&collapsed)collapsed=false
 if(tv&&previousAir!==air)resetAirForm()
 const message=tv?airError:err
 return <><div className="studioTitle">
 <div><h1>{tv?'Godziny transmisji':'Plan sezonu'}</h1><p>{tv?(result?'Pary z wygenerowanego sezonu':'Przykładowe pary')+' · '+weekendLabel(air.round)+' · 9 spotkań · 9 pasm':'Ekstraklasa · 18 klubów · 34 kolejki · 306 spotkań'}</p></div>
 <div className="calendarActions"><button className="calendarLink" onClick={openCalendar}><CalendarDays/>Kalendarz · 4 przerwy</button>{tv?<div className="roundPick"><Pick label="Kolejka" values={range} value={air.round} change={v=>{loadAir(+v);render()}}/></div>:<div className="path"><span><CalendarDays/>Kolejki</span><ChevronRight/><span><Clock3/>Godziny</span></div>}</div>
 </div>
 <fieldset disabled={busy} className={'workbench '+(collapsed?'wide':'')}><Library tv={tv}/>{!collapsed&&<Editor tv={tv}/>}</fieldset>
 {message&&<div role="alert" className="err">{message}</div>}
 <div className="simulation">Symulacja · Wymagania klubów, stadionów i nadawcy są przykładowe.</div></>
}
window.mountStudio=()=>{root=createRoot(document.getElementById('studio'));flushSync(()=>root.render(<Studio/>))}
window.unmountStudio=()=>{root?.unmount();root=null}
