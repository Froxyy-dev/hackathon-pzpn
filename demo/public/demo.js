const stages=['Zaplanuj sezon','Generuj terminarz','Ustaw reguły godzin','Generuj godziny','Porównaj obsady','Porównaj cały sezon','Po 17 kolejkach','Przelicz kolejki 21–34','Otwórz zmianę terminu','Sprawdź konsekwencje','Podsumuj','Od początku']
const tabs={1:'Sezon',3:'Pasma TV',5:'Sędziowie',7:'Forma',9:'Zmiana terminu'}
const app=document.querySelector('#app')
const pos={Białystok:[23.16,53.13],Wrocław:[17.04,51.11],Katowice:[19.02,50.26],Szczecin:[14.55,53.43],Warszawa:[21.01,52.23],Kraków:[19.94,50.06],Poznań:[16.93,52.41],Lublin:[22.57,51.25],Mielec:[21.42,50.29],Wejherowo:[18.23,54.60],Toruń:[18.61,53.01],Olsztyn:[20.48,53.78],Bytom:[18.92,50.35],Bydgoszcz:[18.01,53.12],Kluczbork:[18.22,50.97],Łódź:[19.46,51.76]}
Object.assign(pos,centers)
const cities=Object.keys(pos), bases=['Wejherowo','Toruń','Warszawa','Olsztyn','Bytom','Bydgoszcz','Wrocław','Kluczbork','Lublin']
const coords=name=>[(pos[name][0]-13)*62,(55.4-pos[name][1])*100]
let s=0
function go(n){if(busy)return;
 if(n===3&&s===2&&air?.round!==cfg.round)loadAir(cfg.round);
 if(n===4){if(!air)loadAir(15);if(!assignTimes()){location.hash='3';render();return}}
 if(n===2&&s===1)return generate();location.hash=String(Math.max(0,Math.min(11,n)))}
function badge(t,bad=false){return '<span class="'+(bad?'warn':'ok')+'">'+t+'</span>'}
function row(l,r){return '<div class="row"><b>'+l+'</b><span>'+r+'</span></div>'}
function layout(tag,title,note,left,right,style=''){
return `<main><div class="heading"><div><div class="label">${tag}</div><h1>${title}</h1></div><div>${note}</div></div><div class="grid"><section class="panel ${style}">${left}</section><aside>${right}</aside></div></main>`}
const brand=logo
const defaults=()=>({derby:true,home:true,round:9,target:'Nd 12:15'})
let cfg=defaults()
function slide(){
 return cover('Liga decyduje, jak zmienia się sezon.','Od pierwszej kolejki po nagłą zmianę terminu organizator zachowuje kontrolę nad planem.',[
 ['calendar-check-2','306 spotkań','Liga ustala zasady, a potem sprawdza każdą kolejkę.'],
 ['radio','Widownia','Hit kolejki trafia do głównego pasma. Forma beniaminka może zmienić kolejny wybór.'],
 ['route','Koszty obsady','Liga sprawdza dystans dojazdów w całym sezonie bez zmiany liczby spotkań każdego arbitra.'],
 ['calendar-sync','2 spotkania, 4 kluby','Po zmianie terminu organizator ma gotową listę klubów do powiadomienia.']
 ],true)
}
function set(key,v){cfg[key]=v;render()}
function plan(){
 const autumn=scheduleBank[+cfg.derby].map(r=>r.map(p=>!cfg.home&&p[0]==='Motor'&&p[1]==='Raków'?[...p].reverse():p))
 return autumn.concat(autumn.map(r=>r.map(([a,b])=>[b,a])))
}
function download(name,rows){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}));a.download=name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
const sceneTitles=['Wprowadzenie','Plan sezonu','Terminarz','Preferencje TV','Przydział godzin','Obsada sędziów','Zmiana obsady','Forma drużyn','Aktualizacja pasma','Zmiana terminu','Raport','Podsumowanie']
function toolbar(){
 const nav=Object.entries(tabs).map(([k,t])=>'<button class="'+(k==(s<=2?1:s<=4?3:s<=6?5:s<=8?7:9)?'current':'')+'" onclick="go('+k+')">'+icon(({1:'calendar-days',3:'tv',5:'whistle',7:'activity',9:'calendar-sync'})[k],17)+t+'</button>').join('')
 return `<header><button aria-label="Wprowadzenie" onclick="go(0)">${logo}</button><nav>${nav}</nav>${league}</header>`
}
function controls(){
 return `<footer><div class="timeline" aria-hidden="true" style="width:${(s+1)/12*100}%"></div><div class="actions"><button class="tool" aria-label="Resetuj demo" title="Od początku (R)" onclick="go(0)">${icon('rotate-ccw')}</button><label class="jumpTo">${String(s+1).padStart(2,'0')} / 12 ${icon('chevron-down',13)}<select aria-label="Przejdź do ekranu" onchange="go(+this.value)">${sceneTitles.map((t,i)=>'<option value="'+i+'" '+(i===s?'selected':'')+(i===2&&!result?' disabled':'')+'>'+(i+1)+' · '+t+'</option>').join('')}</select></label><button class="tool" id="chatToggle" aria-controls="ruleChat" aria-label="Czat reguł" aria-expanded="${document.body.classList.contains('chatOpen')}" onclick="toggleRuleChat()">${icon('sparkles',17)}<span>Czat reguł</span><kbd>C</kbd></button>${toolsMenu()}</div><div class="actions">${s?'<button class="secondary" onclick="go('+(s-1)+')">'+icon('arrow-left',16)+'<span>Wstecz</span></button>':''}<button class="primary" ${busy?'disabled':''} onclick="go(${(s+1)%12})">${busy?icon('loader-circle')+'Układam sezon…':stages[s]+icon('arrow-right',19)}</button></div></footer>`
}
function render(){
 const prior=s
 s=Number(location.hash.slice(1));if(!stages[s])s=0
 if(s===4&&!airResult){location.replace('#3');return}
 if(s===0){window.calendarShown=false;window.toggleRuleChat?.(false);refSettings=refDefaults();recommendations=signals();air=null;airResult=null;editing=-1;draft=input("away",["Legia","Lech","Zagłębie","Śląsk"],4);cfg=defaults();rules=initial();err='';result=null}
 if(s===2&&!result){location.replace("#1");return}
 const dark=s===0||s===11
 const top=toolbar()
 app.dataset.stage=s
  app.className=dark?'dark':''
 window.unmountStudio?.();
 app.innerHTML=(s===0?business():s===11?slide():top+(s===1?'<div id="studio"></div>':s===2?resultScreen():s<=4?prime():s<=8?'<div id="studio"></div>':crisis()))+controls()
 if(document.querySelector("#studio"))window.mountStudio()
 window.syncChat()
 if(err)app.querySelector('.err')?.scrollIntoView({block:'center'})
 if(prior!==s)app.querySelector('main, .slide, #studio, .opening').classList.add('new')
 try{localStorage.setItem('kolejka-screen',s)}catch{}
 if(prior!==s)window.scrollTo(0,0)
}
addEventListener('hashchange',render)
onkeydown=e=>{
 if(document.querySelector("dialog[open], #toolsMenu:popover-open")||e.defaultPrevented||e.target.closest("input,textarea,select,[role=listbox],[role=combobox],[role=tablist],[role=switch]"))return
 if(!e.ctrlKey&&!e.metaKey&&!e.altKey&&e.key.toLowerCase()==='c'){toggleRuleChat();return}
 if(e.key==='Escape')toggleRuleChat(false)
 if(e.key===" "&&e.target.matches("button"))return
 if(e.ctrlKey||e.altKey||e.metaKey)return
 if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();go(s+1)}
 if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(s-1)}
 if(e.key.toLowerCase()==='r')go(0)
 if(e.key.toLowerCase()==='f')document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()
}
render()

if(new URLSearchParams(location.search).has('kalendarz'))openCalendar()