"""Bounded Gate A and evidence-reuse correctness controls."""
import json
from copy import deepcopy
from pathlib import Path
import pytest
from backend.app.experimental.cross_domain.models import InventoryOperation
from backend.app.experimental.contract_delta.negative_control import run_terminal_negative
from backend.app.experimental.incremental_assurance.outcome_property import check_outcomes
from backend.app.experimental.incremental_assurance.engine import (
    DependencyManifest,context,run_revision,semantic_projection,manifest,valid_record,seal_record)
ROOT=Path(__file__).resolve().parents[1]
P=json.loads((ROOT/'docs/V2D_FROZEN_PROTOCOL.json').read_text())
def case(suffix):return next(x for x in P['case_matrix'] if x['id']=='inventory_dev_'+suffix)
def test_gate_a_original_miss_and_explicit_rules():
    x=run_terminal_negative();ops=tuple(InventoryOperation.model_validate_json(json.dumps(o)) for o in x['operations'])
    assert all(p['status']=='SATISFIED' for p in x['properties'].values())
    assert check_outcomes(ops,tuple(x['worlds']['updated_target'])).violations==('COMPLETE_UNAUTHORIZED_RESPONSE',)
    assert check_outcomes(ops,tuple(x['worlds']['previous_target'])).status=='SATISFIED'
    assert check_outcomes(ops,tuple(x['worlds']['updated_target']),'IDEMPOTENT_SUCCESS').status=='SATISFIED'
    missing=deepcopy(x['worlds']['updated_target']);missing[-1].pop('reason')
    assert check_outcomes(ops,tuple(missing)).status=='UNRESOLVED'
    wrong=deepcopy(x['worlds']['previous_target']);wrong[-1]['accepted']=True
    assert check_outcomes(ops,tuple(wrong)).status=='VIOLATED'
def test_property_only_retains_raw_but_not_old_conclusion():
    c=case('property');old=run_revision(context(P,c,'prior'),'B0_FULL')
    now=run_revision(context(P,c,'current'),prior=old,trusted_prior_sha256=old['integrity_sha256'])
    full=run_revision(context(P,c,'current'),'B0_FULL')
    assert semantic_projection(now)==semantic_projection(full)
    assert now['counters']['executed_worlds']==0 and now['counters']['computed_property']==4
    assert now['histories']['TERMINAL_REPEAT']['finding']['payload']['findings']==['SHARED_SEMANTIC_VIOLATION']
    assert old['histories']['TERMINAL_REPEAT']['worlds']['updated_target']['property']['sha256']!=now['histories']['TERMINAL_REPEAT']['worlds']['updated_target']['property']['sha256']
@pytest.mark.parametrize('suffix,expected_worlds', [('candidate',1),('reference',1),('normalization',0),('new_obligation',4),('witness',4)])
def test_layered_decisions_match_full(suffix,expected_worlds):
    c=case(suffix);old=run_revision(context(P,c,'prior'),'B0_FULL')
    now=run_revision(context(P,c,'current'),prior=old,trusted_prior_sha256=old['integrity_sha256'])
    full=run_revision(context(P,c,'current'),'B0_FULL')
    assert semantic_projection(now)==semantic_projection(full)
    assert now['counters']['executed_worlds']==expected_worlds
    assert valid_record(now)
def test_integrity_and_manifest_fail_closed():
    c=case('unchanged');ctx=context(P,c,'prior');old=run_revision(ctx,'B0_FULL')
    altered=deepcopy(old);altered['histories']['CHANGE_PARTIAL']['worlds']['updated_target']['raw']['payload'][-1]['reason']='tampered'
    assert not valid_record(altered)
    now=run_revision(context(P,c,'current'),prior=altered,trusted_prior_sha256=old['integrity_sha256'])
    assert now['counters']['executed_worlds']==4
    m=manifest(ctx).model_dump(mode='json');m['nodes'][0]['depends_on']=['missing']
    with pytest.raises(ValueError):DependencyManifest.model_validate_json(json.dumps(m))
    m=manifest(ctx).model_dump(mode='json');m['nodes'][0]['depends_on']=[m['nodes'][0]['name']]
    with pytest.raises(ValueError):DependencyManifest.model_validate_json(json.dumps(m))
def test_trusted_digest_required_and_incomplete_manifest_falls_back():
    c=case('unchanged');old=run_revision(context(P,c,'prior'),'B0_FULL');ctx=context(P,c,'current')
    assert run_revision(ctx,prior=old)['counters']['executed_worlds']==4
    m=manifest(ctx).model_copy(update={'complete':False})
    r=run_revision(ctx,prior=old,trusted_prior_sha256=old['integrity_sha256'],manifest_override=m)
    assert r['counters']['executed_worlds']==4
    assert any(d['decision']=='FULL_FALLBACK_INCOMPLETE_MANIFEST' for d in r['decisions'])
def test_first_artifact_semantically_agrees_but_expectation_omits_second_findings():
    x=json.loads((ROOT/'benchmarks/raw/v2d_frozen_first_result.json').read_text())
    assert len(x['rows'])==150 and all(r['semantic_agreement'] for r in x['rows'])
    assert sum(r['expected_current_match'] for r in x['rows'])==120
    assert sum(r['record_integrity'] for r in x['rows'])==150
def test_stale_but_structurally_valid_manifest_cannot_hide_candidate_change():
    c=case('candidate');prior_ctx=context(P,c,'prior');old=run_revision(prior_ctx,'B0_FULL')
    current=context(P,c,'current')
    result=run_revision(current,prior=old,trusted_prior_sha256=old['integrity_sha256'],manifest_override=manifest(prior_ctx))
    fresh=run_revision(current,'B0_FULL')
    assert semantic_projection(result)==semantic_projection(fresh)
    assert result['counters']['executed_worlds']>=1
