"""Scripted-provider ablations on a pre-labelled synthetic dataset; no live AI."""
import hashlib
import json
import argparse
import platform
import resource
import time
from collections import Counter
from pathlib import Path
from pydantic import ValidationError
from backend.app.contracts.models import TransitionContract, ContractApproval
from backend.app.intent.models import ChangeRequest,RequirementSource
from backend.app.intent.analysis import analyze_offline
from backend.app.intent.provider import TestProvider
from backend.app.planner.analysis import compile_obligations
from backend.app.planner.interactions import synthesize_interactions
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.experimental.obligation_discovery.models import ObligationProposal
from backend.app.experimental.obligation_discovery.admission import admit_batch

DATASET_HASH='eac3a43e404d27ab8436faae4e3e34981ed8d6ad96d40fbabd2a0402331a6ac8'


def request_for(contract,entry):
    draft=contract.model_copy(update={'approval':ContractApproval(status='DRAFT')})
    source=RequirementSource.from_text('source-'+entry['case_id'],'requirement','v1',entry['source_text'])
    return ChangeRequest(request_id='request-'+entry['case_id'],sources=(source,),draft_contract=draft)


def run():
    path=Path('benchmarks/PHASE11A_DATASET.json')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=DATASET_HASH:
        raise ValueError('frozen pre-output dataset hash differs')
    data=json.loads(path.read_text())
    contract=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    begin=time.perf_counter();rows=[]
    deterministic={'base':len(compile_obligations(contract)),
                   'interaction':len(synthesize_interactions(contract)),
                   'concurrent':len(compile_scenarios(contract))}
    for entry in data['cases']:
        request=request_for(contract,entry);raw=TestProvider(entry['scripted_response']).propose_obligations(request,contract)
        basic=[]
        for item in raw['proposals']:
            try:
                p=ObligationProposal.model_validate_json(json.dumps(item))
                structural=True
                try:
                    for span in p.evidence:request.verify_span(span)
                    grounded=True
                except ValueError:grounded=False
            except (ValidationError,ValueError,TypeError):structural=False;grounded=False
            basic.append({'structural':structural,'grounded':grounded})
        start=time.perf_counter()
        report=admit_batch(request,contract,raw,provider_id='deterministic-test-v1',mode='SCRIPTED')
        elapsed=time.perf_counter()-start
        statuses=[x.status for x in report.decisions]
        offline=analyze_offline(request)
        rows.append({'case_id':entry['case_id'],'partition':entry['partition'],
                     'source_hash':request.sources[0].content_hash,'raw_proposals':raw,
                     'ordinary_structured_output_count':len(raw['proposals']),
                     'structural_count':sum(x['structural'] for x in basic),
                     'grounded_count':sum(x['grounded'] for x in basic),
                     'expected_statuses':entry['expected_statuses'],'actual_statuses':statuses,
                     'status_match':statuses==entry['expected_statuses'],
                     'expected_probe_reason':entry['expected_probe_reason'],
                     'expected_reason_mismatch_rubric':entry['expected_reason_mismatch'],
                     'offline_intent_status':offline.status,
                     'admission_seconds':elapsed,
                     'decisions':[x.model_dump(mode='json') for x in report.decisions]})
    return {'schema_version':1,'study':'SCRIPTED_PROVIDER_ONLY_NO_LIVE_LLM',
            'dataset_sha256':DATASET_HASH,'deterministic_obligation_counts':deterministic,
            'rows':rows,'status_matches':sum(x['status_match'] for x in rows),
            'total_cases':len(rows),'raw_proposals':sum(x['ordinary_structured_output_count'] for x in rows),
            'grounded_proposals':sum(x['grounded_count'] for x in rows),
            'decision_counts':dict(Counter(y for x in rows for y in x['actual_statuses'])),
            'elapsed_seconds':time.perf_counter()-begin,
            'environment':{'python':platform.python_version(),'platform':platform.platform(),
                           'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,
        default=Path('benchmarks/raw/phase11a_scripted_evaluation.json'))
    args=parser.parse_args();output=args.output
    if output.exists():raise SystemExit('refusing to overwrite scripted evaluation artifact')
    output.write_text(json.dumps(run(),indent=2,sort_keys=True)+'\n');print(output)
