// Daty cywilne w Polsce, bez konwersji do strefy czasowej przeglądarki.
const nationalWindows=[
 ['2024-09-02','2024-09-10'],
 ['2024-10-07','2024-10-15'],
 ['2024-11-11','2024-11-19'],
 ['2025-03-17','2025-03-25']
]
const blackout=date=>nationalWindows.find(([start,end])=>date>=start&&date<=end)
const plusDays=(date,n)=>new Date(Date.parse(date)+n*86400000).toISOString().slice(0,10)
const dayLabel=(date,year=false)=>new Intl.DateTimeFormat('pl-PL',{day:'numeric',month:'short',year:year?'numeric':undefined,timeZone:'UTC'}).format(new Date(date))
function interval([a,b]){
 return (a.slice(0,7)===b.slice(0,7)?Number(a.slice(-2)):dayLabel(a))+'–'+dayLabel(b)
}
// Pasma piątek–niedziela to uproszczenie demo. Zimową pauzę wyznacza restart ligi.
function buildWeekends(){
 const output=[]
 for(const [first,count] of [['2024-07-19',18],['2025-01-31',16]]){
   let friday=first
   for(let i=0;i<count;friday=plusDays(friday,7)){
     const dates=[friday,plusDays(friday,1),plusDays(friday,2)]
     if(dates.some(blackout))continue
     output.push(dates)
     i++
   }
 }
 return output
}
const leagueWeekends=buildWeekends()
const weekendLabel=k=>interval([leagueWeekends[k-1][0],leagueWeekends[k-1][2]])
const matchDate=(k,slot)=>leagueWeekends[k-1][['Pt','Sob','Nd'].indexOf(slot.split(' ')[0])]
const breakAfter=k=>nationalWindows.find(([start])=>start===plusDays(leagueWeekends[k-1][2],1))
function checkCalendarDate(date){
 const status=document.querySelector('#dateStatus')
 if(!date){status.textContent='Wybierz dzień do sprawdzenia.';return}
 const pause=blackout(date)
 const k=leagueWeekends.findIndex(days=>days.includes(date))
 status.className=pause?'blocked':''
 status.textContent=pause?dayLabel(date,true)+' · termin zablokowany · '+interval(pause)+' · przerwa reprezentacyjna':k<0?'Poza weekendami ligowymi w tym wariancie.':'Kolejka '+(k+1)+' · poza przerwą reprezentacyjną'
}
function openCalendar(){
 if(s===2)window.calendarShown=true
 const dialog=document.createElement('dialog')
 dialog.className='seasonDialog'
 dialog.setAttribute('aria-labelledby','seasonLabel')
 const initial=breakAfter(s===3?air.round:cfg.round)||nationalWindows[0]
 const half=start=>leagueWeekends.slice(start-1,start===1?18:34).map((dates,i)=>{
   const k=i+start,pause=breakAfter(k)
   return '<div class="dateRow"><b>K'+k+'</b>'+weekendLabel(k)+'</div>'+(pause?'<button class="pauseRow" data-day="'+pause[0]+'">'+icon('lock-keyhole',14)+interval(pause)+' · Reprezentacja</button>':'')
 }).join('')
 dialog.innerHTML=`<div class="bar"><h2 id="seasonLabel">Kalendarz sezonu 2024/25</h2><button aria-label="Zamknij kalendarz" class="tool">${icon('x')}</button></div>
 <p>34 weekendy ligowe · 4 przerwy reprezentacyjne</p>
 <div class="dateTest"><label>Sprawdź datę<input type="date" min="2024-07-19" max="2025-05-25" value="${plusDays(initial[0],5)}"></label><strong id="dateStatus" role="status"></strong></div>
 <div class="halfYears"><section><h3>Jesień 2024</h3>${half(1)}</section><section><h3>Wiosna 2025</h3>${half(19)}</section></div>
 <small>W symulacji liga nie gra w oknach FIFA. Pasma TV od piątku do niedzieli są przykładowe. <a href="calendar-sources.txt" target="_blank">Źródła ↗</a></small>`
 document.body.append(dialog)
 const input=dialog.querySelector('input')
 dialog.querySelector('.tool').onclick=()=>dialog.close()
 dialog.onclose=()=>dialog.remove()
 input.oninput=()=>checkCalendarDate(input.value)
 dialog.querySelectorAll('.pauseRow').forEach(button=>button.onclick=()=>{
   input.value=plusDays(button.dataset.day,5)
   checkCalendarDate(input.value)
   dialog.scrollTop=0
 })
 checkCalendarDate(input.value)
 dialog.showModal()
}
