import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import demo from './sample.json'
import './style.css'
const tabs=['ホーム','購入履歴','詳細分析','レース情報','AI情報']
const money=(n:number)=>'¥'+n.toLocaleString('ja-JP')
const diff=(n:number)=>(n>0?'+':n<0?'−':'')+money(Math.abs(n))
const pct=(v:number|null)=>v==null?'—':v+'%'
const date=(n:number)=>new Date(n*1000).toLocaleString('ja-JP',{timeZone:'Asia/Tokyo',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})
const labels={WIN:'単勝',PLACE:'複勝',BRACKET_QUINELLA:'枠連',TRIO:'三連複',TRIFECTA:'三連単',QUINELLA:'馬連',EXACTA:'馬単',WIDE:'ワイド',NORMAL:'通常',AXIS_1:'1頭軸',AXIS_2:'2頭軸',FORMATION:'フォーメーション'}
function Chart({history}){
 const [last,set]=useState(0)
 const points=[{value:10000},...history.slice(-last)]
 if(last && history.length>last)points[0]=history[history.length-last-1]
 const vals=points.map(p=>p.value),lo=Math.min(...vals)-100,hi=Math.max(...vals)+100
 const y=v=>165-145*(v-lo)/(hi-lo),x=i=>70+610*i/Math.max(1,vals.length-1)
 const line=vals.map((v,i)=>x(i)+','+y(v)).join(' ')
 return <section><div className="row"><h2>資金推移</h2><select aria-label="表示期間" value={last} onChange={e=>set(+e.target.value)}><option value="0">全期間</option><option value="10">直近10取引</option></select></div>
 <svg viewBox="0 0 700 202" width="100%" role="img" aria-label="仮想残高の推移"><defs><linearGradient id="fill" x2="0" y2="1"><stop stopColor="#16b992" stopOpacity=".28"/><stop offset="1" stopColor="#16b992" stopOpacity="0"/></linearGradient></defs>
 {[hi,(hi+lo)/2,lo].map(v=><g key={v}><path d={'M70 '+y(v)+'h610'} stroke="#d8e3df" strokeDasharray="4 4"/><text y={y(v)+4} x="0">{money(v)}</text></g>)}
 {history.length?<><polygon points={'70,165 '+line+' 680,165'} fill="url(#fill)"/><polyline points={line} fill="none" stroke="#008666" strokeWidth="3"/>{points.map((p,i)=><circle key={i} cx={x(i)} cy={y(p.value)} r="3.5" fill="#087960"><title>{p.created?date(p.created):'開始'} {money(p.value)}</title></circle>)}<text x="70" y="194">{points[0].created?date(points[0].created):'開始時'}</text><text x="680" y="194" textAnchor="end">{date(points.at(-1).created)}</text></>:<><path d="M70 92.5H680" stroke="#008666" strokeWidth="2"/><text x="375" textAnchor="middle" y="72">初期資金で待機中</text></>}
 </svg></section>
}
function App(){
 const [tab,T]=useState(0),[sample,S]=useState(location.protocol==='file:'||location.hash==='#demo'),[live,L]=useState<any>(),[err,E]=useState(false),[group,G]=useState('course')
 useEffect(()=>{
 if(location.protocol==='file:')return
 async function refresh(){
 try{
 const url=location.hostname.endsWith('github.io')?'https://raw.githubusercontent.com/Enokida-R/AI-Virtual-Racing/main/data.json':'./data.json'
 const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error()
 L(await r.json());E(false)
 }catch{E(true)}}
 refresh();let timer=setInterval(refresh,300000);return()=>clearInterval(timer)
 },[])
 const data=sample?demo:live
 const s=data?.stats
 const bets=data?.bets.map(b=>{let r=data.races.find(x=>x.id===b.race);return {...r,...b,net:b.details[0].state?b.details.reduce((n,d)=>n+d.paid+d.refund,0)-b.total:null}})||[]
 const groups=[...new Set(bets.map(b=>b[group]))]
 return <><header><div className="wrap row"><strong><i>♞</i> AI Virtual Racing</strong><button disabled={location.protocol==='file:'} onClick={()=>S(!sample)}>{sample?'運用成績に戻る':'デモを見る'}</button></div></header>
 <main className="wrap"><nav>{tabs.map((t,i)=><button key={t} className={tab===i?'active':''} onClick={()=>T(i)}>{t}</button>)}</nav>
 <div className="row"><h1>{tab?tabs[tab]:'運用サマリー'}</h1><small>{sample?'デモ表示中 ・ 全て架空のデータ':live?'更新 '+date(live.updated)+' JST':'仮想資金のみ'}</small></div>
 {!sample&&err&&<p>最新情報を取得できません。通信状態を確認してください。</p>}
 {data?.errors?.length>0&&<p>公式情報の取得に一部失敗しました。次回の更新で再試行します。</p>}
 {data&&<>
 {!tab&&<><div className="metrics">{[['現在残高',money(s.balance)],['確定収支',diff(s.profit)],['回収率',pct(s.roi)],['的中率（点別）',pct(s.hit)]].map(([t,v])=><section key={t}><small>{t}</small><b>{v}</b></section>)}</div>
 <div className="grid"><Chart history={data.history}/><section className="aside"><small>STRATEGY　/　01</small><h2>近走モデル v1</h2><p>各競馬場の11Rを対象に、直近4走の着順から1頭を選びます。</p><div className="row">単勝・1点 <b>¥100</b></div><button onClick={()=>T(4)}>予想方針を見る　→</button></section></div></>}
 {tab===4&&<section><h2>近走モデル v1</h2><p>無料で動くルールベースの予想です。着順を取得できた直近最大4走を対象に、20 ÷（着順＋1）を新しい順に4、3、2、1の重みで合算し、10で割ります。同点なら馬番の小さい方を選びます。全馬の成績が不明な場合は見送ります。</p><p>購入単位の的中率　{pct(s.betHit)}　／　返還　{money(s.refund)}　／　確定収支　{diff(s.profit)}</p></section>}
 {tab===2&&<section><div className="row"><h2>確定成績</h2><select value={group} onChange={e=>G(e.target.value)}>{Object.entries({course:'競馬場',kind:'券種',method:'購入方法',distance:'距離',grade:'グレード'}).map(([k,v])=><option key={k} value={k}>{v}別</option>)}</select></div>
 {groups.map((g:any)=>{const a=bets.filter(b=>b[group]===g&&b.net!=null),n=a.reduce((n,b)=>n+b.net,0),u=a.reduce((n,b)=>n+b.total,0);return <p key={g} className="row"><b>{labels[g]||g}{group==='distance'?'m':''}</b> {a.length}件　{diff(n)}　回収率 {pct(u?Math.round(1000*(u+n)/u)/10:null)}</p>})}
 {!groups.length&&<p>精算後に成績を表示します。</p>}</section>}
 {tab===3&&<section><h2>開催・結果</h2>{data.races.map(r=><p key={r.id}>{date(r.start)}　{r.course}{r.num}R　{r.name}　{r.surface}{r.distance}m　{r.status}　{bets.some(b=>b.race===r.id)?'予想済み':'見送り'}　{r.source&&<a href={r.source}>公式結果 ↗</a>}</p>)}{!data.races.length&&<p>登録済みのレースはありません。</p>}</section>}
 {[0,1,4].includes(tab)&&<section><div className="row"><h2>{tab===4?'予想根拠':tab?'仮想馬券':'最近の購入'}</h2>{!tab&&<button onClick={()=>T(1)}>すべて見る →</button>}</div>
 {!bets.length&&<p>初回の予想を待っています。開催当日に対象レースを確認します。</p>}
 {bets.slice(0,tab?undefined:5).map(b=><details key={b.id} open={tab===4}><summary><span>{date(b.start)}</span><b>{b.course} {b.num}R</b><span>{labels[b.kind]}　{b.details.length===1?b.details[0].pick+'番':b.details.length+'点'}</span><span>{money(b.total)}</span><em>{b.net==null?'未精算':b.details.some(d=>d.paid)?'的中':b.details.every(d=>d.refund)?'返還':'不的中'}</em><b>{b.net==null?'—':diff(b.net)}</b></summary>
 <p>{b.name} ・ {labels[b.method]} ・ 購入 {date(b.created)} ・ 発走 {date(b.start)} JST</p><p>{b.reason}</p>{b.details.map(d=><p key={d.id}>{d.pick}　{money(d.amount)}　{d.state||'未精算'}　{d.state&&money(d.paid+d.refund)}</p>)}</details>)}</section>}
 </>}<footer>仮想資金のみ ｜ 初期残高 ¥10,000 ｜ 時刻は日本時間<br/>収支・回収率は精算済みのみ。回収率には返還を含み、的中率から返還を除きます。<br/><a href="https://github.com/Enokida-R/AI-Virtual-Racing">コードと運用記録 ↗</a></footer></main></>
}
createRoot(document.getElementById('root')!).render(<App/>)
