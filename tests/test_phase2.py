import ast
import inspect
import pytest
from hypothesis import given, strategies as st
from benchmarks.run import fixture, method_plans
from backend.app.contracts.models import Status, Observation, ContractApproval
from backend.app.planner.analysis import analyze, compile_obligations
from backend.app.planner.boundaries import boundary_values, aggregate_crossing
from backend.app.planner.reachability import find_prefix, state_key, replay_state
from backend.app.planner.synthesis import synthesize
from backend.app.verification.engine import execute, preserve_witness, compare, compare_evidence
from backend.app.verification.baselines import all_interior_cuts, seeded_random_cuts


def c(**kw):
    return fixture("test", kw.get("old_limit",1000000), kw.get("new_limit",500000),
        kw.get("old_cap",2000000), kw.get("new_cap",1200000), kw.get("pending","ACTIVE_POLICY"),
        kw.get("approved","PRESERVE_APPROVAL"))


def plans(contract):
    return {name: next(p for p in synthesize(contract) if p.obligation_id.endswith(':'+name))
            for name in {p.obligation_id.rsplit(':',1)[-1] for p in synthesize(contract)}}


def test_change_and_obligations():
    contract=c()
    changes={x.field:x for x in analyze(contract)}
    assert changes["approval_limit_minor"].direction == "DECREASE"
    assert changes["aggregate_cap_minor"].direction == "DECREASE"
    obligations=compile_obligations(contract)
    assert len(obligations)==9 and all(o.contract_hash==contract.authority_hash() for o in obligations)
    assert any(o.id.endswith(':retry') and o.reason=="unchanged protected behaviour" for o in obligations)
    assert {x.field:x.direction for x in analyze(c(old_limit=500000,new_limit=1000000))}["approval_limit_minor"] == "INCREASE"


def test_authorization_change_is_reviewed_and_probed():
    base=c()
    altered=base.model_copy(update={"new_policy": base.new_policy.model_copy(update={"approver_roles":("senior",)}),
                                    "approval":ContractApproval(status="DRAFT")})
    contract=altered.model_copy(update={"approval":ContractApproval(status="APPROVED",approver_id="reviewer",approved_hash=altered.authority_hash())})
    assert next(x for x in analyze(contract) if x.field=="approver_roles").review_required
    probes=[p for p in synthesize(contract) if p.obligation_id.endswith(':authorization')]
    assert len(probes)==2
    assert all(execute(contract,p).status=="COMPLETE" and not execute(contract,p).discrepancies for p in probes)


def test_reachability_and_budget():
    contract=c()
    for status,depth in ((Status.PENDING,1),(Status.APPROVED,2),(Status.PAID,3),(Status.REJECTED,2)):
        result=find_prefix(contract,lambda m,s=status: any(r.status==s for r in m.records.values()),
                           depth=depth,max_states=500,amounts=(1,),accounts=("a1",))
        assert result.status=="REACHED"
        assert replay_state(contract,result.prefix).records["r1"].status==status
    exhausted=find_prefix(contract,lambda m:False,depth=4,max_states=1,amounts=(1,))
    assert exhausted.status=="UNRESOLVED" and "budget" in exhausted.reason
    two=find_prefix(contract,lambda m:len(m.records)==2 and {r.account_id for r in m.records.values()}=={"a1","a2"},
                    depth=2,max_states=500,amounts=(1,),accounts=("a1","a2"))
    assert two.status=="REACHED"
    model=replay_state(contract,two.prefix)
    assert state_key(model) != state_key(replay_state(contract,two.prefix[:1]))


def test_boundaries_and_aggregate_arithmetic():
    vals=boundary_values(c())
    assert 499999 in vals and 500001 in vals and 1000001 in vals and 750000 in vals
    assert all(isinstance(x,int) and x>0 for x in vals)
    result=aggregate_crossing(10,4,max_records=3,max_operations=9)
    assert result.minimum_transactions==3 and sum(result.amounts)==11
    assert aggregate_crossing(10,4,max_records=2).status=="UNRESOLVED"
    assert aggregate_crossing(10,4,settled=12).amounts==(1,)


@given(st.integers(min_value=1,max_value=10000),st.integers(min_value=1,max_value=10000),st.integers(min_value=0,max_value=10000))
def test_aggregate_property(cap,limit,settled):
    result=aggregate_crossing(cap,limit,settled,max_records=20000,max_operations=60000)
    assert result.status=="READY"
    assert all(0<x<=limit for x in result.amounts)
    assert settled+sum(result.amounts)>cap
    if settled<=cap:
        assert settled+sum(result.amounts[:-1])<=cap


@pytest.mark.parametrize("fault,obligation",[("stale_pending","pending"),("revoke_approval","prior_approval"),
    ("retry_reset","retry"),("reopen_rejected","rejected"),("stale_cap","aggregate")])
def test_distinct_faults_and_replay(fault,obligation):
    contract=c()
    plan=plans(contract)[obligation]
    assert execute(contract,plan).discrepancies==()
    result=execute(contract,plan,fault)
    assert result.status=="COMPLETE" and result.discrepancies
    d=result.discrepancies[0]
    assert d.fixture_id==contract.fixture_id and d.operation_type==plan.operations[d.operation_index].kind
    witness=preserve_witness(contract,plan,fault)
    assert witness and witness.replay_confirmed
    assert witness.contract_hash==contract.authority_hash()


def test_limit_increase_and_creation_semantics():
    for contract in (c(old_limit=500000,new_limit=1000000),c(pending="CREATION_POLICY")):
        for plan in synthesize(contract):
            assert 0<plan.activation_index<len(plan.operations)-1
            assert execute(contract,plan).discrepancies==()
    creation=c(pending="CREATION_POLICY")
    assert execute(creation,plans(creation)["pending"]).expected[-1].reason=="APPROVED"


def test_baseline_same_base_and_seed():
    contract=c()
    p=plans(contract)["prior_approval"]
    cuts=all_interior_cuts(contract,p)
    assert len(cuts)==len(p.operations)-2
    base=tuple(x.kind for x in p.operations if x.kind!="ACTIVATE")
    for cut in cuts:
        assert tuple(x.kind for x in cut.operations if x.kind!="ACTIVATE")==base
    assert seeded_random_cuts(contract,(p,),17,5)==seeded_random_cuts(contract,(p,),17,5)
    assert method_plans(contract,(p,),"ctdws",17)==(p,)


def test_no_over_normalization_or_missing_evidence():
    contract=c()
    p=plans(contract)["retry"]
    r=execute(contract,p)
    altered=r.actual[-1].model_copy(update={"ledger": (("r1","a2",1),)})
    d=compare(r.expected[-1],altered,p,len(p.operations)-1,contract)
    assert d and d.ledger_difference and "ledger" in d.affected_fields
    assert compare(r.expected[-1],None,p,len(p.operations)-1,contract) is None
    assert compare_evidence(r.expected[-1],None,p,len(p.operations)-1,contract).status == "MISSING_OBSERVATION"
    other=c(old_limit=900000)
    assert execute(other,p).status == "INCOMPATIBLE_EXECUTION"


def test_independence_imports():
    for module,forbidden in (("backend.app.reference.model","backend.app.demo"),
                             ("backend.app.demo.service","backend.app.reference")):
        tree=ast.parse(inspect.getsource(__import__(module,fromlist=['*'])))
        assert all(not n.module.startswith(forbidden) for n in ast.walk(tree) if isinstance(n,ast.ImportFrom) and n.module)
