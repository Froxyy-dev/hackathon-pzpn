// Plan przed korektą z 27.09.2024. Wybór nowego terminu jest decyzją użytkownika.
const announced={
 'Korona – Piast':'Pt 18:00','Lechia – Legia':'Pt 20:30',
 'Motor – Widzew':'Sob 14:45','Zagłębie – Jagiellonia':'Sob 17:30','Cracovia – Lech':'Sob 20:15',
 'Radomiak – Puszcza':'Nd 12:15','Górnik – Stal':'Nd 14:45','Raków – Pogoń':'Nd 17:30',
 'GKS – Śląsk':'Pon 19:00'
}
const moveGame='GKS – Śląsk'
const replacementSlots=['Nd 12:15','Nd 14:45','Nd 17:30','Sob 20:15']
const fixtureDate=time=>plusDays('2024-10-18',['Pt','Sob','Nd','Pon'].indexOf(time.split(' ')[0]))
const showTime=time=>time.split(' ')[0]+' '+fixtureDate(time).slice(8)+'.10 · '+time.split(' ')[1]
function repairReport(target){
 const pairs=Object.keys(announced)
 const items=[{match:moveGame,kind:'require',window:target}]
 const solution=solveAir({pairs,items,round:12},announced,Object.values(announced),fixtureDate)
 if(solution.error)throw Error(solution.error)
 const changes=pairs.filter(m=>announced[m]!==solution.byMatch[m]).map(m=>[m,announced[m],solution.byMatch[m]])
 return {changes,affected:[...new Set(changes.flatMap(([m])=>m.split(' – ')))]}
}
function crisis(){
 const after=s===10,target=cfg.target
 const {changes,affected}=repairReport(target)
 const list=changes.slice().sort(([a],[b])=>Number(b===moveGame)-Number(a===moveGame))
 const table=`<div class="timetable label"><span>Spotkanie</span><span>Przed</span><span>${after?'Po zmianie':'Status'}</span></div>`+list.map(([m,t,u])=>`<div class="timetable"><b>${m}</b><span>${showTime(t)}</span><div>${after?badge(showTime(u)):badge(m===moveGame?'Do przeniesienia':'Zajęte pasmo',true)}</div></div>`).join('')+
 '<div class="timetable"><b>Śląsk – Stal</b><span>Śr 23.10</span><small>Bez zmian</small></div><p><small>Osobny zapis 12. kolejki 2024/25 · jeden mecz na pasmo</small></p>'
 const report=`<div class="label">Raport zmian</div><h2>${changes.length} spotkania · ${affected.length} kluby</h2><div class="info">${affected.join('<br>')}</div><p>${9-changes.length} pozostałych spotkań zachowuje godziny.</p><button class="secondary" onclick="csv()">Pobierz raport CSV ↓</button>`
 const choice=`<h2>Kiedy ma zagrać GKS ze Śląskiem?</h2><p>Śląsk ma w środę zaległy mecz ze Stalą. Wybierz wcześniejszy termin.</p><div class="options repairOptions">${replacementSlots.map(t=>`<button aria-pressed="${t===target}" onclick="set('target','${t}')">${showTime(t)}</button>`).join('')}</div><small>${target==='Nd 12:15'?'Termin z komunikatu Ekstraklasy z 27 września 2024 r.':'Własny wariant zmiany'}</small>`
 return layout('12. kolejka  /  Korekta terminu',after?'Kogo trzeba powiadomić?':'Śląsk gra w poniedziałek i środę','Październik 2024',table,after?report:choice)
}
function csv(){
 const {changes}=repairReport(cfg.target)
 download('Zmiana-terminu',[['Mecz','Przed','Po'],...changes.map(([m,t,u])=>[m,...[t,u].map(v=>fixtureDate(v)+' '+v.split(' ')[1])])])
}
