import type {Details,Finding,Operation} from './types'

type StepObservation={accepted:boolean;reason:string;records:unknown[];ledger:unknown[]}

function observation(value:unknown):StepObservation|null{
 if(!value||typeof value!=='object')return null
 const item=value as Record<string,unknown>
 if(typeof item.accepted!=='boolean'||typeof item.reason!=='string'||!Array.isArray(item.records)||!Array.isArray(item.ledger))return null
 return {accepted:item.accepted,reason:item.reason,records:item.records,ledger:item.ledger}
}

function state(value:unknown):string{
 const item=observation(value)
 if(!item)return 'Observation missing'
 const records=item.records.map(record=>{
  if(!record||typeof record!=='object')return 'Invalid record'
  const row=record as Record<string,unknown>
  return `${String(row.account_id??'?')}/${String(row.refund_id??'?')}: ${String(row.status??'status missing')}`
 })
 return `${records.length?records.join(', '):'No refund records'} · ${item.ledger.length} ledger ${item.ledger.length===1?'entry':'entries'}`
}

function decision(value:unknown):string{
 const item=observation(value)
 return item?`${item.accepted?'Allowed':'Denied'} · ${item.reason}`:'Observation missing'
}

function sameOperation(left:Operation,right:Operation):boolean{
 return left.operation_id===right.operation_id&&left.kind===right.kind&&
  left.account_id===right.account_id&&left.refund_id===right.refund_id&&left.amount_minor===right.amount_minor&&
  left.actor_role===right.actor_role
}

export function SemanticEvidenceTimeline({finding,details}:{finding:Finding;details:Details}){
 const execution=details.executions.find(entry=>entry.plan.activation_index===finding.activation_index&&
  entry.plan.operations.length===finding.operations.length&&
  entry.plan.operations.every((operation,index)=>sameOperation(operation,finding.operations[index])))
 if(!execution)return <p className="muted">Step observations are unavailable for this finding; the final observations remain above.</p>
 const expected=Array.isArray(execution.result.expected)?execution.result.expected:[]
 const actual=Array.isArray(execution.result.actual)?execution.result.actual:[]
 return <details className="semantic-evidence">
  <summary>Step-by-step state and decisions</summary>
  <p className="muted">Before-state for each later step comes from the previous recorded observation. The initial fixture state is identified by the bundle, but is not repeated in these step observations.</p>
  <div className="table-scroll"><table><thead><tr><th>Step</th><th>Before · reference / candidate</th><th>Expected decision</th><th>Observed decision</th><th>After · reference / candidate</th></tr></thead><tbody>
   {finding.operations.map((operation,index)=><tr key={operation.operation_id} className={index===finding.discrepancy.operation_index?'semantic-difference':''}>
    <th scope="row">{index+1}. {operation.kind}{index===finding.activation_index?' · activation':''}</th>
    <td>{index===0?'Initial fixture state not repeated':<>{state(expected[index-1])}<br/>{state(actual[index-1])}</>}</td>
    <td>{decision(expected[index])}</td><td>{decision(actual[index])}</td>
    <td>{state(expected[index])}<br/>{state(actual[index])}</td>
   </tr>)}
  </tbody></table></div>
  <details><summary>Raw per-step observations</summary><pre className="raw">{JSON.stringify({expected,actual},null,2)}</pre></details>
 </details>
}
