import {createInterface} from 'node:readline'
const dir=process.env.AI_DIR||process.env.HOME+'/.local/share/lockedin-demo/ai'
const {getLlama,LlamaChatSession}=await import(dir+'/node_modules/node-llama-cpp/dist/index.js')
const llama=await getLlama({gpu:false,build:'never'})
const model=await llama.loadModel({modelPath:dir+'/qwen.gguf'})
const context=await model.createContext({contextSize:2048,threads:4})
const sequence=context.getSequence()
for await (const line of createInterface({input:process.stdin})){
 try{
 const {text,teams}=JSON.parse(line)
 const logical=/\b(jeśli|jeżeli|jesli|jezeli|gdy|lub)\b/i.test(text)
   || (/\b(oraz|i)\b/i.test(text) && (text.match(/u siebie|wyjeździe|wyjezdzie|gospodarz|wyjazd/gi)||[]).length>=2)
 const role={enum:['home','away']}
 const grammar=logical ? await llama.createGrammarForJsonSchema({type:'object',properties:{
   op:{enum:['implies','and','or','unknown']},left:{enum:teams},a:role,right:{enum:teams},b:role,round:{type:'integer'}
 }}) : await llama.createGrammarForJsonSchema({type:'object',properties:{kind:{enum:['home','away','tv','ban','security','separate','unknown']},clubs:{type:'array',items:{enum:teams},maxItems:4},round:{type:'integer'}}})
 await sequence.clearHistory()
 const session=new LlamaChatSession({contextSequence:sequence,systemPrompt:logical ? `Translate one Polish rule about TWO teams playing home or away in the SAME round. Teams: ${teams}. Output only JSON. Preserve team order. Jeśli/jeżeli/gdy = implies, i/oraz = and, lub = inclusive or. No round number means round 0 (every round). Use op unknown for other requests.
Jeśli Legia gra u siebie w 4. kolejce, to GKS gra na wyjeździe. => {"op":"implies","left":"Legia","a":"home","right":"GKS","b":"away","round":4}
W 9. kolejce Motor gra na wyjeździe i Lech gra u siebie => {"op":"and","left":"Motor","a":"away","right":"Lech","b":"home","round":9}
Lech gra u siebie lub Raków gra u siebie => {"op":"or","left":"Lech","a":"home","right":"Raków","b":"home","round":0}` : `Translate ONE Polish football scheduling request to JSON. Use ONLY these team names: ${teams}. round is the 1-based kolejka. First, opening = 1. No round for security or separate: use 1.
home = one team plays at home (u siebie, gospodarz). away = one team plays away (na wyjeździe, stadion zamknięty, nie może grać u siebie). tv = match fixed in a round [host,visitor]. ban = forbidden match in a round. security = two clubs cannot both host in any round. separate = two matches in different rounds [A,B,C,D]. unknown = unsupported, missing team or missing required round. Output JSON only.
Motor rozpoczyna sezon przed własną publicznością => {"kind":"home","clubs":["Motor"],"round":1}
Stadion Legii jest zamknięty w kolejce 7 => {"kind":"away","clubs":["Legia"],"round":7}
Lech podejmuje Legię w 15. kolejce => {"kind":"tv","clubs":["Lech","Legia"],"round":15}`})
 const started=performance.now()
 const r=await session.prompt(text+' /no_think',{grammar,temperature:0,maxTokens:90})
 console.error('Qwen · generowanie zakończone',Math.round(performance.now()-started),'ms')
 const parsed=grammar.parse(r)
 const {op,left,right,a,b,round}=parsed
 const rule=logical ? (op==='unknown'?{kind:'unknown'}:{kind:'logic',op,clubs:[left,right],roles:[a,b],round}) : parsed
 console.log('RESULT '+JSON.stringify(rule))
 session.dispose()
 }catch(e){console.error(e);console.log('RESULT {"kind":"unknown"}')}
}
