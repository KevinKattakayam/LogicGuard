"""Reproduce frozen unsigned V2-A synthetic oracle-integrity study locally."""
from __future__ import annotations
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
import resource

from backend.app.contracts.models import TransitionContract
from backend.app.planner.synthesis import synthesize
from backend.app.experimental.oracle_assurance.worlds import run_world
from backend.app.experimental.oracle_assurance.metamorphic import (
    account_rename, unrelated_account, paid_retry, invalid_activation_commutation)
from backend.app.experimental.oracle_assurance.mutations import (
    SpecificationMutation, construct, shared_pool, select, discriminate)

FROZEN_SHA256='c9c366107ed6bd1e5e371aebfbb0202d65f0847f5c08b9c75ec91c9f23989bf8'
OPERATORS={
 'PENDING_POLICY_SUBSTITUTION':'pending',
 'APPROVED_RECHECK_SUBSTITUTION':'approved',
 'NEW_APPROVAL_LIMIT_PLUS_ONE':'new_policy.approval_limit_minor',
 'NEW_ACCOUNT_CAP_PLUS_ONE':'new_policy.aggregate_cap_minor',
 'REQUIRED_INVARIANT_OMISSION':'NO_DUPLICATE_PAYOUT',
 'UNSUPPORTED_OWNERSHIP_CLAUSE':'account_ownership',
}


def _contract(root: Path, config: dict) -> TransitionContract:
    base=TransitionContract.model_validate_json((root/'examples/approved_contract.json').read_text())
    if 'fixture' in config:return base
    data=base.model_dump(mode='json')
    for part,prefix in (('old_policy','old'),('new_policy','new')):
        data[part]['approval_limit_minor']=config[f'{prefix}_limit_minor']
        data[part]['aggregate_cap_minor']=config[f'{prefix}_cap_minor']
    for clause in data['clauses']:
        if clause['subject']=='pending':clause['rule']=config['pending']
        if clause['subject']=='approved':clause['rule']=config['approved']
    data['fixture_id']=config['id']+'-empty'
    data['approval']['approved_hash']=None
    draft=TransitionContract.model_validate_json(json.dumps(data))
    data['approval']['approved_hash']=draft.authority_hash()
    return TransitionContract.model_validate_json(json.dumps(data))


def _mutation(contract: TransitionContract, operator: str) -> SpecificationMutation:
    return SpecificationMutation(mutation_id=operator,original_contract_hash=contract.authority_hash(),
        clause_id=OPERATORS[operator],operator=operator,assumption='author-controlled single-clause change')


def run() -> dict:
    root=Path(__file__).resolve().parents[1]
    path=root/'docs/V2A_FROZEN_PROTOCOL.json'
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=FROZEN_SHA256:
        raise ValueError('frozen V2-A protocol hash differs')
    protocol=json.loads(raw)
    start=perf_counter();worlds=[];replays=[];mutations=[];relations=[];cost={'world_seconds':0.0,'replay_seconds':0.0,'mutation_seconds':0.0,'relation_seconds':0.0}
    configs={item['id']:_contract(root,item) for item in protocol['configurations']}
    for config_id,contract in configs.items():
        plans=synthesize(contract)
        by_name={name:next(p for p in plans if p.obligation_id.endswith(':'+name))
                 for name in ('pending','retry','settled')}
        for spec in protocol['controlled_worlds']:
            world_id=spec['id']
            if world_id in ('F_ineffective','G_unsupported'):
                operator='NEW_ACCOUNT_CAP_PLUS_ONE' if world_id=='F_ineffective' else 'UNSUPPORTED_OWNERSHIP_CLAUSE'
                m=_mutation(contract,operator)
                result=discriminate(contract,m,(by_name['pending'],),history_budget=1,operation_budget=12,declared_pool_size=len(shared_pool(contract)))
                actual='SPECIFICATION_COVERAGE_GAP' if result.status=='NOT_DISTINGUISHED_WITHIN_BUDGET' and world_id=='F_ineffective' else 'UNRESOLVED'
                worlds.append({'configuration':config_id,'world':world_id,'expected':spec['expected'],
                               'actual':actual,'mutation_status':result.status,'histories':result.histories,'operations':result.operations})
                continue
            plan=by_name['retry'] if world_id=='D_shared' else by_name['settled'] if world_id=='E_observation' else by_name['pending']
            t=perf_counter()
            report=run_world(contract,plan,candidate=spec['candidate'],reference_fault=spec['reference_fault'],
                             observation_fault=spec['observation_fault'])
            cost['world_seconds']+=perf_counter()-t
            worlds.append({'configuration':config_id,'world':world_id,'expected':spec['expected'],
                           'actual':report.classification,'report':asdict(report),'histories':1,'operations':len(plan.operations)})
            if world_id!='A_correct':
                t=perf_counter()
                repeated=[run_world(contract,plan,candidate=spec['candidate'],reference_fault=spec['reference_fault'],
                                    observation_fault=spec['observation_fault']) for _ in range(protocol['selection']['replay_attempts'])]
                cost['replay_seconds']+=perf_counter()-t
                same=all((x.classification,x.reference_violations,x.candidate_violations,x.differential_indices)==
                         (report.classification,report.reference_violations,report.candidate_violations,report.differential_indices)
                         for x in repeated)
                replays.append({'configuration':config_id,'world':world_id,'attempts':len(repeated),'same_effect':same})
        if config_id=='dev_base':
            t=perf_counter();relations.extend({'configuration':config_id,'candidate':candidate,**asdict(result)} for candidate,result in (
                ('correct',account_rename(contract,by_name['pending'],'correct')),
                ('stale_pending',account_rename(contract,by_name['pending'],'stale_pending')),
                ('correct',paid_retry(contract,'correct')),
                ('retry_reset',paid_retry(contract,'retry_reset')),
                ('correct',invalid_activation_commutation(contract))))
            cost['relation_seconds']+=perf_counter()-t
        if config_id=='dev_small_cap':
            t=perf_counter();relations.extend({'configuration':config_id,'candidate':candidate,**asdict(unrelated_account(contract,candidate))}
                for candidate in ('correct','cross_account_cap'))
            cost['relation_seconds']+=perf_counter()-t
        if config_id in ('dev_base','heldout_numeric'):
            t=perf_counter();pool=shared_pool(contract)
            for operator in OPERATORS:
                m=_mutation(contract,operator);construction=construct(contract,m)
                if construction.status!='READY':
                    mutations.append({'configuration':config_id,'operator':operator,'construction':construction.status,
                                      'reason':construction.reason})
                    continue
                for method in protocol['selection']['methods']:
                    for seed in (protocol['selection']['seeds'] if method=='seeded_random_without_replacement' else [0]):
                        ordered=select(pool,m,method,seed)
                        for hb in protocol['selection']['history_budgets']:
                            for ob in protocol['selection']['operation_budgets']:
                                result=discriminate(contract,m,ordered,history_budget=hb,operation_budget=ob,
                                                    declared_pool_size=len(pool))
                                mutations.append({'configuration':config_id,'operator':operator,'method':method,
                                    'seed':seed,'history_budget':hb,'operation_budget':ob,'pool_size':len(pool),
                                    **asdict(result)})
            cost['mutation_seconds']+=perf_counter()-t
    return {'schema_version':2,'scope':'UNSIGNED_V2A_EXPERIMENT','starting_commit':'6b63abfc7efc8457a1bc58327c4d718a35079362',
            'evidence_correction_of_sha256':'98dc25feea7a759bf7c939c3f75320bdef8e18bf92841f571019b73078121218',
            'evidence_correction_reason':'Retains typed operations and observations omitted from the original frozen-run summary; original results remain unchanged.',
            'protocol_sha256':FROZEN_SHA256,'configurations':list(configs), 'worlds':worlds,'replays':replays,
            'relations':relations,'mutation_discrimination':mutations,'cost_seconds':cost,
            'total_seconds':perf_counter()-start,'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            'limitations':['same-author synthetic requirements, faults, properties and held-out values',
                           'properties share approved contract values and author interpretation',
                           'controlled reference fault is an output-level mutation, not a production ReferenceModel defect',
                           'single process, bounded sequential histories; no independent external review',
                           'experimental findings are unsigned and cannot authorize V1 release']}


def main():
    result=run()
    print(json.dumps(result,sort_keys=True,indent=2))

if __name__=='__main__':main()
