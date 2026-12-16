"""Author-reasoned refund cases; expected values below are independent inputs."""
import json
from pathlib import Path
from benchmarks.run import fixture
from backend.app.contracts.models import TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.demo.service import RefundService


def operations(specs):
    return tuple(TypedOperation(kind=kind,operation_id=f'case-{i}',refund_id=refund,
        account_id=account,amount_minor=amount,actor_role='approver' if kind in ('APPROVE','REJECT') else None)
        for i,(kind,refund,account,amount) in enumerate(specs))


def sequence(*items):return items
def create(r,a,n):return ('CREATE',r,a,n)
def approve(r,a):return ('APPROVE',r,a,None)
def pay(r,a):return ('DISBURSE',r,a,None)
def activate():return ('ACTIVATE','sys','a1',None)


CASES=(
 ('pending_active', (1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',800),activate(),approve('r1','a1')),
  ('APPROVAL_LIMIT','PENDING',(),None)),
 ('pending_creation',(1000,500,2000,1200,'CREATION_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',800),activate(),approve('r1','a1')),
  ('APPROVED','APPROVED',(),'old')),
 ('preserved_approval',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',800),approve('r1','a1'),activate(),pay('r1','a1')),
  ('PAID','PAID',(('r1','a1',800),),'new')),
 ('payment_recheck',(1000,500,2000,1200,'ACTIVE_POLICY','RECHECK_ON_PAYMENT'),
  sequence(create('r1','a1',800),approve('r1','a1'),activate(),pay('r1','a1')),
  ('PAYMENT_RECHECK','APPROVED',(),'new')),
 ('historical_reduced_cap',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',1000),approve('r1','a1'),pay('r1','a1'),
           create('r2','a1',300),approve('r2','a1'),pay('r2','a1'),
           create('r3','a1',1),approve('r3','a1'),activate(),pay('r3','a1')),
  ('AGGREGATE_CAP','APPROVED',(('r1','a1',1000),('r2','a1',300)),'new')),
 ('approval_plus_cap',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',1000),approve('r1','a1'),pay('r1','a1'),
           create('r2','a1',300),approve('r2','a1'),activate(),pay('r2','a1')),
  ('AGGREGATE_CAP','APPROVED',(('r1','a1',1000),),'new')),
 ('cross_account',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',1000),approve('r1','a1'),pay('r1','a1'),
           create('r2','a1',200),approve('r2','a1'),pay('r2','a1'),
           create('r3','a2',500),approve('r3','a2'),activate(),pay('r3','a2')),
  ('PAID','PAID',(('r1','a1',1000),('r2','a1',200),('r3','a2',500)),'new')),
 ('retry_activation',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',500),approve('r1','a1'),pay('r1','a1'),activate(),('RETRY','r1','a1',None)),
  ('ALREADY_PAID','PAID',(('r1','a1',500),),'new')),
 ('rejected_terminal',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',100),('REJECT','r1','a1',None),activate(),approve('r1','a1')),
  ('INVALID_STATE','REJECTED',(),None)),
 ('policy_provenance',(1000,500,2000,1200,'ACTIVE_POLICY','PRESERVE_APPROVAL'),
  sequence(create('r1','a1',200),approve('r1','a1'),activate(),pay('r1','a1')),
  ('PAID','PAID',(('r1','a1',200),),'new')),
)


def main():
    rows=[]
    for name,(old_limit,new_limit,old_cap,new_cap,pending,approved),specs,manual in CASES:
        contract=fixture('review-'+name,old_limit,new_limit,old_cap,new_cap,pending,approved)
        reference,candidate=ReferenceModel(contract),RefundService(contract)
        ops=operations(specs)
        expected=actual=None
        for op in ops:
            expected,actual=reference.apply(op),candidate.execute(op)
        reason,status,ledger,governing=manual
        record=next((r for r in expected.records if r.refund_id==ops[-1].refund_id),None)
        assert (expected.reason,record.status if record else None,expected.ledger)==(reason,status,ledger),name
        assert expected==actual,name
        assert expected.active_policy==contract.new_policy.version
        if governing=='old':assert record.approval_policy==contract.old_policy.version
        if name=='policy_provenance':
            assert record.creation_policy==contract.old_policy.version
            assert record.approval_policy==contract.old_policy.version
            assert record.payout_policy==contract.new_policy.version
        rows.append({'id':name,'clauses':{'pending':pending,'approved':approved,'aggregate':'ACTIVE_CAP_NEW_PAYOUTS'},
            'policy_minor':{'old_limit':old_limit,'new_limit':new_limit,'old_cap':old_cap,'new_cap':new_cap},
            'operations':[o.model_dump(mode='json') for o in ops],
            'manual_expected':{'reason':reason,'status':status,'ledger':ledger,'governing':governing},
            'reference':expected.model_dump(mode='json'),'candidate':actual.model_dump(mode='json'),
            'author_review':'completed','external_review':'pending'})
    output=Path('benchmarks/raw/phase8b_oracle_review.json')
    output.write_text(json.dumps({'schema_version':1,'rows':rows},indent=2,ensure_ascii=False)+'\n')
    print(f'{len(rows)} manually expected cases matched reference and candidate; external review pending')


if __name__=='__main__':main()
