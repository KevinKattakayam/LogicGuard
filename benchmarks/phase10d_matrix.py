"""Freeze pre-outcome applicability from approved contract semantics and fault mechanisms."""
import json
from pathlib import Path
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import require_authority
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from benchmarks.phase10c_feasibility import variant, increasing


def contracts():
    base=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    cases=[('development_checked_in',base),
           ('development_decreased_preserve',variant(base,'ACTIVE_POLICY','PRESERVE_APPROVAL')),
           ('development_increased_preserve',increasing(base)),
           ('development_creation_recheck',variant(base,'CREATION_POLICY','RECHECK_ON_PAYMENT'))]
    for n,(old_limit,old_cap,new_limit,new_cap) in enumerate(((900000,1800000,450000,1400000),
                                                               (350000,900000,600000,1200000))):
        for pending in ('ACTIVE_POLICY','CREATION_POLICY'):
            for approved in ('PRESERVE_APPROVAL','RECHECK_ON_PAYMENT'):
                c=variant(base,pending,approved)
                old=c.old_policy.model_copy(update={'approval_limit_minor':old_limit,'aggregate_cap_minor':old_cap})
                new=c.new_policy.model_copy(update={'approval_limit_minor':new_limit,'aggregate_cap_minor':new_cap})
                c=c.model_copy(update={'old_policy':old,'new_policy':new})
                c=c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})
                cases.append((f'heldout_{n}_{pending}_{approved}',c))
    for _,contract in cases:require_authority(contract)
    return tuple(cases)


def matrix():
    rows=[]
    for label,contract in contracts():
        for scenario in compile_scenarios(contract):
            name=scenario.obligation_id.rsplit(':',1)[-1]
            for candidate in ('correct','split_cap','split_retry'):
                if candidate=='split_cap' and name!='capacity_competition' or candidate=='split_retry' and name!='same_refund_retry':
                    status='UNSUPPORTED_BY_FAULT'
                else:status=scenario.status
                rows.append({'configuration':label,'contract_hash':contract.authority_hash(),
                             'obligation':name,'candidate':candidate,'applicability':status,
                             'generator_status':scenario.status,'reason':scenario.reason,
                             'setup_operations':len(scenario.setup),'probe_operations':len(scenario.probes),
                             'constraint':scenario.constraint})
    return {'schema_version':1,'protocol_sha256':'78aebb7624ac64da32e7f0b7400a724c67ba16171f287669bd7ff13894768a7b',
            'rows':rows}


if __name__=='__main__':
    output=Path('benchmarks/raw/phase10d_applicability.json')
    if output.exists():raise SystemExit('refusing to overwrite frozen applicability matrix')
    output.write_text(json.dumps(matrix(),sort_keys=True,indent=2)+'\n')
