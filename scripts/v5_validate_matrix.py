"""Run the frozen, author-created V5 engineering matrix without target execution."""
from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from time import perf_counter_ns

from backend.app.orchestration.evidence_review import evidence_applicability,compare_release_evidence
from backend.app.orchestration.review import run_review,traceability_graph
from backend.app.orchestration.simulator import explore_decision_boundaries
from tests.test_v4_simulator import change as policy_change
from tests.test_v5_evidence import fixture

ROOT=Path(__file__).resolve().parents[1]
PROTOCOL=ROOT/'benchmarks/V5_ENGINEERING_MATRIX.json'
CHECKSUM=ROOT/'benchmarks/V5_ENGINEERING_MATRIX.sha256'


def evaluate(case:dict)->dict:
    ident=case['id']
    if ident.startswith('B'):
        result=explore_decision_boundaries(policy_change(case['old_limit_minor'],case['new_limit_minor']),'ACTIVE_POLICY')
        rows=result['rows']
        amounts=[row['amount_minor'] for row in rows]
        lower=min(case['old_limit_minor'],case['new_limit_minor'])
        upper=max(case['old_limit_minor'],case['new_limit_minor'])
        expected=[lower<amount<=upper for amount in amounts] if lower!=upper else [False for _ in amounts]
        changed=[row['cases'][0]['outcome_changed'] for row in rows]
        passed=(amounts==case['amounts_minor'] and changed==expected and
                result['release_authority'] is False and result['reference_world_executions']<=24)
        return {'passed':passed,'amounts_minor':amounts,'fresh_changed':changed,
                'expected_fresh_changed':expected,'reference_world_executions':result['reference_world_executions']}
    current,item=fixture()
    if ident=='E1':
        state=evidence_applicability(current,item)
        return {'passed':state['state']=='BOUND_TO_CURRENT_APPROVED_REVISION','state':state['state']}
    if ident=='E2':
        item['revision']=1
        state=evidence_applicability(current,item)
        return {'passed':state['state']=='BOUND_TO_PREVIOUS_REVISION','state':state['state']}
    if ident=='E3':
        item['manifest']=None
        state=evidence_applicability(current,item)
        return {'passed':state['state']=='EVIDENCE_IDENTITY_UNAVAILABLE','state':state['state']}
    if ident=='E4':
        item['report']['satisfied']=[{'obligation':'pending','subcase':'below','status':'SATISFIED','reason':'retained report','trace_ids':['t1']}]
        review=run_review(current,item)
        graph=traceability_graph(current,item,review,{'content_hash':'bundle','executions':[
            {'plan':{'trace_id':'t1'},'result':{'expected':[{'accepted':True}],'actual':[None]}}]})
        row=next(row for row in graph['rows'] if row['obligation']=='pending' and row['subcase']=='below')
        return {'passed':row['evidence_state']=='MISSING_OBSERVATION' and graph['recorded_observation_rows']==0,
                'gate_status':row['status'],'evidence_state':row['evidence_state']}
    other=deepcopy(item);other['id']='run-2'
    if ident=='E6':other['report']['contract_hash']='different-contract'
    def project(run):
        review=run_review(current,run)
        return review,traceability_graph(current,run,review,None)
    left_review,left_graph=project(item)
    right_review,right_graph=project(other)
    comparison=compare_release_evidence(item,other,left_review,right_review,left_graph,right_graph)
    expected=ident=='E5'
    return {'passed':comparison['semantic_subcase_comparable'] is expected and comparison['release_authority'] is False,
            'semantic_subcase_comparable':comparison['semantic_subcase_comparable'],
            'subcase_difference_count':len(comparison['subcase_differences'])}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path,help='New JSON result path; existing files are never replaced')
    args=parser.parse_args()
    raw=PROTOCOL.read_bytes()
    expected=CHECKSUM.read_text().split()[0]
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=expected:raise SystemExit('Frozen V5 protocol checksum mismatch')
    if args.output.exists():raise SystemExit('Output already exists')
    protocol=json.loads(raw)
    rows=[]
    for case in protocol['cases']:
        start=perf_counter_ns()
        outcome=evaluate(case)
        rows.append({'id':case['id'],'class':case['class'],**outcome,
                     'elapsed_ms':round((perf_counter_ns()-start)/1_000_000,3)})
    result={'kind':'AUTHOR_CREATED_V5_ENGINEERING_RESULT','protocol_sha256':digest,
            'release_authority':False,'case_count':len(rows),
            'passed_count':sum(row['passed'] for row in rows),'cases':rows,
            'limitation':'Synthetic author-created engineering checks, not external semantic validation or release evidence.'}
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed_count':result['passed_count'],'case_count':result['case_count'],
                      'output':str(args.output)}))
    if result['passed_count']!=len(rows):raise SystemExit(1)


if __name__=='__main__':main()
