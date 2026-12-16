"""Trusted interpretation of version 3 scoped evidence.

The signature authenticates the producer. This module separately checks that
the claimed compound coverage follows from the included business effects.
"""
import json
from backend.app.contracts.models import Observation, TypedOperation
from backend.app.planner.synthesis import Plan
from backend.app.planner.interactions import synthesize_interactions
from backend.app.planner.analysis import compile_obligations
from backend.app.reference.model import ReferenceModel
from backend.app.security.manifest import digest
from backend.app.verification.engine import RunResult, semantic_fingerprint
from backend.app.verification.interactions import compound_evidence_valid
from .scopes import BASE, ENHANCED, SCOPES


def _observations(raw):
    return tuple(Observation.model_validate_json(json.dumps(x)) for x in raw)


def _checked_result(contract, obligation, raw):
    plan = obligation.plan
    if plan is None or raw is None or raw.get('status') != 'COMPLETE':
        raise ValueError('missing complete interaction execution')
    if raw.get('operations_executed') != len(plan.operations):
        raise ValueError('interaction operation count mismatch')
    expected, actual = _observations(raw['expected']), _observations(raw['actual'])
    if len(expected) != len(plan.operations) or len(actual) != len(expected):
        raise ValueError('interaction observations missing')
    model = ReferenceModel(contract)
    if expected != tuple(model.apply(op) for op in plan.operations):
        raise ValueError('interaction reference observations disagree with oracle')
    differences = []
    execution_rules = next(o.rule_ids for o in compile_obligations(contract)
                           if o.id == plan.obligation_id)
    for i, (left, right) in enumerate(zip(expected, actual)):
        if left != right:
            differences.append((i, semantic_fingerprint(plan, i, left, right, execution_rules)))
    stored = raw.get('discrepancies', [])
    if [(d.get('operation_index'), d.get('fingerprint')) for d in stored] != differences:
        raise ValueError('interaction discrepancies disagree with raw effects')
    return RunResult('COMPLETE', expected, actual, (), len(plan.operations), 0), differences


def _validate_replay(contract, obligation, original, target, replay, candidate):
    if not replay or replay.get('status') != 'CONFIRMED' or replay.get('candidate_id') != candidate or \
            replay.get('target_fingerprint') != target or replay.get('required_confirmations', 0) < 2 or \
            len(replay.get('attempts', [])) < replay['required_confirmations']:
        raise ValueError('confirmed interaction replay missing')
    if replay['original'] != original:
        raise ValueError('interaction replay original mismatch')
    for attempt in replay['attempts']:
        _, differences = _checked_result(contract, obligation, attempt)
        if target not in (fingerprint for _, fingerprint in differences):
            raise ValueError('interaction replay did not reproduce violation')


def validate_scoped_evidence(contract, bundle):
    scope = bundle['scope']
    ident = scope.get('id')
    if ident not in SCOPES or scope != {'id': ident, 'version': SCOPES[ident].version}:
        raise ValueError('invalid scope identity')
    gate = bundle['scoped_gate']
    if (gate.get('scope_id') != ident or gate.get('scope_version') != scope['version'] or
        gate.get('contract_hash') != contract.authority_hash() or
        gate.get('candidate_id') != bundle['candidate_id'] or
        gate.get('fixture_id') != contract.fixture_id or
        gate.get('base') != bundle['gate'] or
        gate.get('operation_budget') != bundle['gate']['operation_budget']):
        raise ValueError('scoped gate binding mismatch')
    manifest = bundle['candidate_manifest']
    if (manifest.get('candidate_name') != bundle['candidate_id'] or
        manifest.get('content_hash') != digest({k:v for k,v in manifest.items() if k != 'content_hash'}) or
        manifest.get('reference_id') != bundle['reference_id'] or
        manifest.get('adapter_id') != 'sqlite-local-v1'):
        raise ValueError('candidate manifest binding mismatch')
    interaction = bundle['interaction']
    if ident == BASE:
        if interaction is not None or gate.get('interaction') is not None:
            raise ValueError('base scope contains enhanced interaction claim')
        interaction_decision = 'PASS'
        blocking = set(bundle['gate']['blocking'])
        unresolved = bool(bundle['gate']['unresolved'])
    else:
        if not isinstance(interaction, dict) or gate.get('interaction') != interaction:
            raise ValueError('missing required enhanced interaction evidence')
        obligations = synthesize_interactions(contract)
        entries = interaction.get('entries', [])
        if len(entries) != len(obligations):
            raise ValueError('missing mandatory interaction obligation')
        interaction_blocking = set()
        interaction_unresolved = False
        for obligation, entry in zip(obligations, entries):
            if entry.get('obligation') != json.loads(json.dumps(_plain_obligation(obligation),sort_keys=True)):
                raise ValueError('interaction obligation or plan differs from approved contract')
            status = entry.get('status')
            if obligation.status == 'INAPPLICABLE':
                if status != 'INAPPLICABLE' or entry.get('result') is not None:
                    raise ValueError('invalid inapplicability claim')
                continue
            if status == 'UNRESOLVED':
                interaction_unresolved = True
                continue
            result, differences = _checked_result(contract, obligation, entry.get('result'))
            if not compound_evidence_valid(contract, obligation, result):
                raise ValueError('interaction compound predicate absent')
            if status == 'SATISFIED':
                if differences or entry.get('replay') is not None:
                    raise ValueError('satisfied interaction has discrepancy')
            elif status == 'VIOLATED':
                final_index = len(obligation.plan.operations)-1
                if len(differences) != 1 or differences[0][0] != final_index:
                    raise ValueError('interaction violation is not the final compound probe')
                target = differences[0][1]
                _validate_replay(contract, obligation, entry['result'], target,
                                 entry.get('replay'), bundle['candidate_id'])
                reduction = entry.get('reduction')
                diagnosis = entry.get('diagnosis')
                if (not reduction or reduction.get('original') != entry['obligation']['plan'] or
                    reduction.get('final_replay', {}).get('status') != 'CONFIRMED' or
                    reduction['final_replay'].get('target_fingerprint') != target or
                    not diagnosis or not diagnosis.get('experiments')):
                    raise ValueError('interaction reduction or diagnosis evidence missing')
                reduced = reduction['reduced']
                reduced_ops = tuple(TypedOperation.model_validate_json(json.dumps(op))
                                    for op in reduced['operations'])
                if (reduced['obligation_id'] != obligation.plan.obligation_id or
                    len(reduced_ops) > len(obligation.plan.operations) or
                    not 0 < reduced['activation_index'] < len(reduced_ops)-1 or
                    reduced_ops[reduced['activation_index']].kind != 'ACTIVATE'):
                    raise ValueError('invalid reduced interaction witness')
                replay = reduction['final_replay']
                if replay.get('required_confirmations', 0) < 2 or len(replay.get('attempts', [])) < 2:
                    raise ValueError('reduced witness replay incomplete')
                for attempt in [replay['original'], *replay['attempts']]:
                    model = ReferenceModel(contract)
                    expected = tuple(model.apply(op) for op in reduced_ops)
                    actual = _observations(attempt['actual'])
                    if attempt['status'] != 'COMPLETE' or _observations(attempt['expected']) != expected or \
                            len(actual) != len(expected):
                        raise ValueError('reduced witness effects incomplete')
                    rules = next(o.rule_ids for o in compile_obligations(contract)
                                 if o.id == obligation.plan.obligation_id)
                    fingerprints = {semantic_fingerprint(Plan(reduced['trace_id'],reduced['obligation_id'],
                        reduced_ops,reduced['activation_index'],reduced['reason']),i,left,right,rules)
                        for i,(left,right) in enumerate(zip(expected,actual)) if left != right}
                    if target not in fingerprints:
                        raise ValueError('reduced witness did not reproduce target')
                interaction_blocking.add(target)
            else:
                raise ValueError('invalid interaction execution status')
        if set(interaction.get('blocking', [])) != interaction_blocking or \
                set(interaction.get('unresolved', [])) != {
                    entry['obligation']['id'] for entry in entries if entry['status'] == 'UNRESOLVED'}:
            raise ValueError('interaction coverage totals mismatch')
        interaction_decision = 'BLOCK' if interaction_blocking else 'HOLD' if interaction_unresolved else 'PASS'
        if interaction.get('decision') != interaction_decision:
            raise ValueError('interaction verdict mismatch')
        blocking = set(bundle['gate']['blocking']) | interaction_blocking
        unresolved = bool(bundle['gate']['unresolved']) or interaction_unresolved
    decision = 'BLOCK' if blocking else 'HOLD' if unresolved or bundle['gate']['decision'] != 'PASS' else 'PASS'
    if gate.get('decision') != decision or set(gate.get('blocking', [])) != blocking:
        raise ValueError('scoped verdict not supported by evidence')
    if decision == 'PASS' and (bundle['gate']['decision'] != 'PASS' or interaction_decision != 'PASS'):
        raise ValueError('scoped PASS lacks mandatory evidence')


def _plain_obligation(value):
    from .bundle import _plain
    return _plain(value)
