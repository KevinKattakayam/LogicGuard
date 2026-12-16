"""Bounded reduction and compatible-world diagnosis; separate from detection cost."""
import argparse
import json
import platform
import resource
import time
from pathlib import Path
from benchmarks.phase10d_matrix import contracts
from benchmarks.phase10d_compare import require_frozen_inputs
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.experimental.concurrent.execute import execute_scenario
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.counterfactual import minimize_witness,diagnose,violation_kind


def run():
    require_frozen_inputs();start=time.perf_counter();rows=[]
    for label,contract in contracts():
        if not label.startswith('development_'):continue
        scenarios={x.obligation_id.rsplit(':',1)[-1]:x for x in compile_scenarios(contract)}
        for name,fault in (('capacity_competition','split_cap'),('same_refund_retry','split_retry')):
            scenario=scenarios[name]
            if scenario.status!='READY':continue
            original=execute_scenario(contract,scenario,fault=fault,run_id=f'{label}-{fault}-diagnosis')
            result=check_history(contract,original)
            reduction=minimize_witness(contract,scenario,original,fault=fault,max_attempts=12)
            intervention=diagnose(contract,scenario,original,fault=fault)
            rows.append({'configuration':label,'fault':fault,'obligation':name,
                         'contract_hash':contract.authority_hash(),'original_status':result.status,
                         'violation_kind':violation_kind(contract,scenario,original),
                         'original_history':original.model_dump(mode='json'),
                         'reduction':{'status':reduction.status,'original_setup':reduction.original_setup,
                                      'reduced_setup':reduction.reduced_setup,'attempts':reduction.attempts,
                                      'candidate_operations':reduction.candidate_operations,
                                      'seconds':reduction.seconds,'replay_status':reduction.replay_status,
                                      'reduced_setup_operations':[x.model_dump(mode='json') for x in reduction.scenario.setup]},
                         'diagnosis':intervention})
    return {'schema_version':1,'phase':'10D exploratory reduction and diagnosis',
            'rows':rows,'elapsed_seconds':time.perf_counter()-start,
            'environment':{'python':platform.python_version(),'platform':platform.platform(),
                           'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    output=Path(args.output)
    if output.exists():raise SystemExit('refusing to overwrite existing artifact')
    output.write_text(json.dumps(run(),sort_keys=True,indent=2)+'\n')
    print(output)
