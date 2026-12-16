"""Measure witness construction separately from selector planning and execution."""
import json
import platform
import resource
import time
from pathlib import Path
from benchmarks.phase10d_matrix import contracts
from benchmarks.phase10d_compare import require_frozen_inputs
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.planner.synthesis import synthesize


def run(repetitions=3):
    if not 1<=repetitions<=5:raise ValueError('planning repetition bound')
    require_frozen_inputs();rows=[]
    for label,contract in contracts():
        for method,planner in (('concurrent_witness_pool',compile_scenarios),('sequential_ctdws',synthesize)):
            for repetition in range(repetitions):
                start=time.perf_counter();plans=planner(contract);elapsed=time.perf_counter()-start
                rows.append({'configuration':label,'method':method,'repetition':repetition,
                             'items':len(plans),'seconds':elapsed})
    return {'schema_version':1,'rows':rows,
            'environment':{'python':platform.python_version(),'platform':platform.platform(),
                           'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


if __name__=='__main__':
    output=Path('benchmarks/raw/phase10d_planning.json')
    if output.exists():raise SystemExit('refusing to overwrite existing artifact')
    output.write_text(json.dumps(run(),sort_keys=True,indent=2)+'\n');print(output)
