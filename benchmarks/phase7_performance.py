"""Small bounded local scaling probes; no production scalability inference."""
import json
import statistics
from pathlib import Path
from time import perf_counter
from benchmarks.run import fixture
from backend.app.planner.reachability import find_prefix
from backend.app.verification.interactions import evaluate_interactions


def run():
    contract=fixture('performance-probe',1000000,500000,2500000,1200000)
    rows=[]
    for accounts in (('a1',),('a1','a2')):
        for depth in (2,3,4):
            samples=[]
            for _ in range(3):
                start=perf_counter()
                result=find_prefix(contract,lambda m:False,depth=depth,max_states=300,
                    amounts=(1,500000),accounts=accounts)
                samples.append(perf_counter()-start)
            rows.append({'kind':'reachability','accounts':len(accounts),'depth':depth,
                         'max_states':300,'status':result.status,'explored':result.explored,
                         'seconds_samples':samples,'seconds_median':statistics.median(samples)})
    for budget in (0,1,3):
        samples=[]
        for _ in range(3):
            start=perf_counter();report=evaluate_interactions(contract,'correct',trace_budget=budget)
            samples.append(perf_counter()-start)
        rows.append({'kind':'interaction_verification','trace_budget':budget,
                     'decision':report.decision,'executed_traces':report.executed_traces,
                     'business_operations':report.business_operations,
                     'reference_executions':report.reference_executions,
                     'unresolved':len(report.unresolved),'seconds_samples':samples,
                     'seconds_median':statistics.median(samples)})
    return {'schema_version':1,'repetitions':3,'rows':rows,
            'limitations':['single local process','synthetic refund grammar','no process-isolated peak memory measurement']}


if __name__=='__main__':
    result=run();path=Path('benchmarks/raw/phase7_performance.json')
    path.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    for row in result['rows']:
        print(row['kind'],row.get('accounts'),row.get('depth'),row.get('trace_budget'),
              row.get('decision',row.get('status')),row['seconds_median'])
