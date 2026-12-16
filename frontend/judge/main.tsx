import {useState} from 'react'
import {createRoot} from 'react-dom/client'
import '../src/style.css'
import '../src/product.css'

const money = (rupees: number) => new Intl.NumberFormat('en-IN', {style:'currency',currency:'INR',maximumFractionDigits:0}).format(rupees)

function JudgeDemo(){
 const [amount,setAmount]=useState(7500)
 const previous=10000, proposed=4300
 return <main className="public-main">
   <div className="heading"><div><span className="eyebrow">LogicGuard · Public judge demonstration</span><h1>Review a refund policy transition</h1><p>A refund created before activation can be reviewed using either approval limit, depending on the agreed policy.</p></div></div>
   <section className="panel" aria-labelledby="sim-title">
    <div className="panel-title"><h2 id="sim-title">Compare approval limits</h2><span className="badge">Reference simulation only</span></div>
    <label htmlFor="refund-amount">Synthetic refund amount <strong>{money(amount)}</strong></label>
    <input id="refund-amount" type="range" min={100} max={15000} step={100} value={amount} onChange={event=>setAmount(Number(event.target.value))}/>
    <div className="two-col" aria-live="polite">
      <div><h3>Previous policy · {money(previous)}</h3><p>{amount<=previous?'Within approval limit':'Above approval limit'}</p></div>
      <div><h3>Proposed policy · {money(proposed)}</h3><p>{amount<=proposed?'Within approval limit':'Above approval limit'}</p></div>
    </div>
    <p className="muted">This fixed example compares one threshold. It does not execute a candidate or evaluate permissions, payout caps, or release eligibility.</p>
   </section>
   <section className="panel" aria-labelledby="retained-title">
    <div className="panel-title"><h2 id="retained-title">Retained synthetic verification</h2><span className="badge">Previously validated V10 run</span></div>
    <p>These outcomes were recorded during the accepted local Chromium journey. This page shows a summary with no run identities, signed payloads, or local configuration.</p>
    <div className="table-scroll" role="region" aria-label="Retained verdicts" tabIndex={0}><table>
     <thead><tr><th scope="col">Scenario</th><th scope="col">Verdict</th><th scope="col">Recorded outcome</th></tr></thead>
     <tbody>
      <tr><td>Correct synthetic candidate</td><td><span className="badge pass">PASS</span></td><td>Bounded obligations satisfied.</td></tr>
      <tr><td>Stale pending policy</td><td><span className="badge block">BLOCK</span></td><td>Confirmed semantic violation.</td></tr>
      <tr><td>Unresolved intent</td><td><span className="badge hold">HOLD</span></td><td>Required assurance evidence was incomplete.</td></tr>
     </tbody></table></div>
   </section>
   <footer><p className="muted">The local edition supports approval, execution, replay and evidence inspection. This demonstration is static and has no connection to the local verification service.</p></footer>
 </main>
}
createRoot(document.getElementById('root')!).render(<JudgeDemo/>)
