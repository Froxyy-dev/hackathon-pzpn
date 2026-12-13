// Jednokierunkowa synchronizacja dwóch okien tego samego lokalnego serwera.
function presenterCue(){
 const chat=document.querySelector('.conversation')
 const issue=document.querySelector('.err,.chatLog .answer:last-child')
 if(issue&&!issue.textContent.startsWith('Zapisano'))return issue.textContent
 if(busy)return 'Trwa układanie sezonu. Poczekaj na wyniki.'
 if(document.querySelector('dialog[open]:not(#operatorWindow)'))return 'Wskaż czerwony komunikat przy dacie. Naciśnij Esc.'
 if(s===1){
   const has=(kind,club,k)=>activeSeason().some(r=>r.kind===kind&&r.clubs[0]===club&&r.round===k)
   if(!has('away','Legia',4))return 'Wiersze 1–4 → w formularzu kliknij „Dodaj do listy” (Legia, K4).'
   if(!has('home','Motor',1)){
     if(!chat)return 'Kliknij „Czat reguł” na dolnym pasku.'
     if(chat.querySelector('.chatCard'))return 'Sprawdź „Motor u siebie · K1”. Kliknij „Potwierdź i zapisz”.'
     if(chat.querySelector('.chatLog p'))return 'Trwa interpretacja. Gdy zabraknie czasu, anuluj i wyłącz model.'
     return 'Kliknij „Motor ma rozpocząć sezon u siebie” w czacie.'
   }
   if(chat&&!activeSeason().some(r=>r.kind==='logic')){
     if(chat.querySelector('.chatCard'))return 'Wskaż strzałkę ⇒ między Motorem a Lechem. Potwierdź po sprawdzeniu obu ról.'
     return 'Kliknij „Jeśli Motor gra u siebie…” i pokaż wzór pod zdaniem.'
   }
   if(chat)return 'Zamknij czat krzyżykiem. Pokaż dodane reguły.'
 }
 if(s===2){
   if(cfg.round!==15)return 'Wskaż Motor w K1. W pasku kolejek kliknij 15.'
   if(!window.calendarShown)return 'Wskaż Lech – Legia i Jagiellonia – Raków. Otwórz kalendarz.'
 }
 if(s===3&&!air.items.some(x=>x.kind==='priority'&&x.match===air.top&&!x.off))return 'Wskaż kolejno 1, 2 i 3. W formularzu kliknij „Dodaj do listy”.'
 if(s===4)return document.querySelector('aside h2')?.textContent+' · Wskaż główne pasma w sobotę i niedzielę.'
 if(s===6||s===8)return [...document.querySelectorAll('.numbers>div')].map(e=>e.firstChild.textContent+' '+e.querySelector('b').textContent).join('  ·  ')+(s===6?' · Szacowane emisje '+document.querySelector('.carbonDelta')?.textContent:'')
 if(s===10)return 'Pokaż listę klubów i pobierz raport CSV. Potem kliknij „Podsumuj”.'
 return ''
}
let sent=''
function syncPresenter(){
 const now=JSON.stringify({stage:s,cue:presenterCue()})
 if(now!==sent){
   sent=now
   try{localStorage.setItem('league-presenter',now)}catch{}
 }
}
new MutationObserver(syncPresenter).observe(document.body,{childList:true,subtree:true,characterData:true})
syncPresenter()
