"""Reviewed, read-only capability inventory. No execution or release authority."""
import hashlib
import json
from pathlib import Path
from typing import Literal
from pydantic import model_validator
from backend.app.contracts.models import StrictModel
from backend.app.assurance.scopes import BASE, ENHANCED

ROOT = Path(__file__).resolve().parents[3]
EXTERNAL_CASE_INDEX = ROOT / 'external/v2e1r/E1_R1_EVIDENCE_INDEX.json'
EXTERNAL_SUPPLEMENT = ROOT / 'external/v2e1r/E1_R1_POST_EXECUTION_SUPPLEMENT.sha256'
FOUR_WORLD_ARTIFACT = ROOT / 'benchmarks/raw/v2c_corrected_exploratory.json'
MATCHED_DIR = ROOT / 'benchmarks/raw/logicguard-oarcda-matched-v1-corrected-20261215'
MATCHED_SUPPLEMENT = ROOT / 'benchmarks/raw/oarcda_supplement_20261215.json'


class Capability(StrictModel):
    id: str
    title: str
    phase: str
    access: Literal['AUTHORITATIVE_RUN', 'BOUNDED_LOCAL_EXPERIMENT',
                    'READ_ONLY_REPORT', 'LOCAL_CLI', 'HISTORICAL_RESULT']
    summary: str
    finding: str
    limitation: str
    document: str
    release_authority: bool = False


class CapabilityCatalog(StrictModel):
    schema_version: Literal[1] = 1
    authoritative: tuple[Capability, ...]
    experimental: tuple[Capability, ...]
    historical: tuple[Capability, ...]
    unsupported: tuple[str, ...]
    imported_evidence_release_eligible: Literal[False] = False
    experimental_evidence_release_eligible: Literal[False] = False

    @model_validator(mode='after')
    def authority_partition(self):
        if {x.id for x in self.authoritative}!={BASE,ENHANCED} or \
           any(x.access!='AUTHORITATIVE_RUN' or not x.release_authority for x in self.authoritative) or \
           any(x.release_authority or x.access=='AUTHORITATIVE_RUN' for x in
               self.experimental+self.historical):
            raise ValueError('capability catalog cannot promote research into release authority')
        return self


CATALOG = CapabilityCatalog(
    authoritative=(
        Capability(id=BASE,title='Base transition assurance',phase='V1',access='AUTHORITATIVE_RUN',
            summary='Approved two-policy refund contract, base obligations, replay and scoped gate.',
            finding='PASS, HOLD and BLOCK are computed from measured local evidence.',
            limitation='Bounded synthetic refund semantics; a PASS is not universal correctness.',
            document='docs/RELEASE_ASSURANCE_GATE.md',release_authority=True),
        Capability(id=ENHANCED,title='Enhanced interaction assurance',phase='V1',access='AUTHORITATIVE_RUN',
            summary='Base obligations plus applicable required compound interactions.',
            finding='Required interaction evidence contributes to the signed scoped verdict.',
            limitation='Only supported compound obligations and the approved contract grammar.',
            document='docs/INTERACTION_DIRECTED_VERIFICATION.md',release_authority=True),
    ),
    experimental=(
        Capability(id='subscription_reference',title='Subscription policy comparison',phase='V6',access='BOUNDED_LOCAL_EXPERIMENT',
            summary='Seven fixed synthetic membership histories compare old and proposed grace policies.',
            finding='Reference-only outcomes show preserved and changed entitlement decisions under explicit interpretations.',
            limitation='No subscription candidate, approval, replay, signed evidence or authoritative release verdict; independent semantic review pending.',
            document='docs/V6_SUBSCRIPTION_EXPERIMENT.md'),
        Capability(id='oscar_e1_r1',title='Authentic Oscar allocation case',phase='V2-E1-R1',access='READ_ONLY_REPORT',
            summary='Owner-run, pinned Oscar source comparison for repeated cancellation across a shared stock record.',
            finding='One author-derived conservation violation candidate was observed twice on pre-#4260 revision A; B and later fresh-order controls conformed.',
            limitation='Two replays are one scenario, not two defects. No paid-status shop workflow, #4315 migration test or LogicGuard detection result.',
            document='docs/V2E1_R1_PUBLICATION_SUMMARY.md'),
        Capability(id='interaction_lab',title='On-demand interaction probes',phase='7',access='BOUNDED_LOCAL_EXPERIMENT',
            summary='Authenticated bounded probe on an approved revision; use the Interaction Lab for execution.',
            finding='Unsigned exploratory outcome, separate from enhanced scoped verification.',
            limitation='Its result cannot replace a signed enhanced run.',
            document='docs/INTERACTION_DIRECTED_VERIFICATION.md'),
        Capability(id='concurrent',title='Concurrent contract assurance',phase='9–10D',access='LOCAL_CLI',
            summary='Controlled synthetic overlapping operations and bounded history checking.',
            finding='Two authored concurrent fault mechanisms were evaluated; full-budget conflict priority showed no detection advantage.',
            limitation='Local instrumentation and authored mutants; no concurrent release scope.',
            document='docs/PHASE10D_COMPARATIVE_EVALUATION.md'),
        Capability(id='ai_discovery',title='AI-guided obligation discovery',phase='11A–11B',access='READ_ONLY_REPORT',
            summary='Declarative proposals pass grounding, semantic admission, reachability and human-review checks.',
            finding='One live model was evaluated on 14 synthetic cases; author review found a false semantic admission.',
            limitation='Private provider responses are not served; no automatic approval or live requests here.',
            document='docs/PHASE11B_LIVE_EVALUATION.md'),
        Capability(id='alignment',title='Source-to-contract alignment',phase='11C',access='LOCAL_CLI',
            summary='Bounded typed source-frame check for a small supported requirement fragment.',
            finding='It flagged the observed transfer-to-refund substitution in the retained local evaluation.',
            limitation='Many natural-language interpretations abstain; not general entailment.',
            document='docs/PHASE11C_ALIGNMENT_RESEARCH.md'),
        Capability(id='adapter',title='Independent application adapter',phase='12',access='LOCAL_CLI',
            summary='Strict typed mapping to a second synthetic in-memory refund target.',
            finding='Correct controls matched through in-process ASGI transport.',
            limitation='Real loopback HTTP was blocked in the validation environment.',
            document='docs/PHASE12_RESEARCH_REPORT.md'),
        Capability(id='correction',title='Corrective recommendation verification',phase='13',access='LOCAL_CLI',
            summary='Predeclared local correction variants checked against original, nearby and interaction witnesses.',
            finding='Witness-only retained 7/10 flawed pairs; both broader suites rejected 10/10 in the authored matrix.',
            limitation='No automatic patch generation; directed ordering showed no robust efficiency advantage.',
            document='docs/PHASE13_RESEARCH_RESULTS.md'),
        Capability(id='multi_policy',title='Multi-version policy and rollback',phase='14',access='LOCAL_CLI',
            summary='Three immutable policy identities, explicit activation history and configuration rollback.',
            finding='Fixed selection detected 10/10 authored fault/configuration pairs under the primary bound; directed detected 8/10.',
            limitation='Only policy-configuration rollback on synthetic sequential histories.',
            document='docs/PHASE14_RESEARCH_RESULTS.md'),
    ),
    historical=(
        Capability(id='original_ctdws',title='Original transition study',phase='2–3',access='HISTORICAL_RESULT',
            summary='Author-created repeated transition fault evaluations.',
            finding='Phase 3 sensitivity: CTDWS and all-cut each detected 54/54 applicable repeated cases.',
            limitation='Initial operation counts exclude replay and diagnosis; no independent defects.',
            document='docs/FINAL_RESULTS.md'),
        Capability(id='compound_study',title='Compound interaction study',phase='7',access='HISTORICAL_RESULT',
            summary='Author-created matched and larger-budget compound fault evaluations.',
            finding='Matched budget: interaction CTDWS 18/18; larger budget: all-cut also 18/18.',
            limitation='Different fault population from the original transition study.',
            document='docs/ADVERSARIAL_BENCHMARKS.md'),
    ),
    unsupported=(
        'Arbitrary application discovery or unrestricted target execution',
        'Experimental evidence promotion to V1 signed release authority',
        'Container isolation for the host-user subprocess worker',
        'Independent external oracle or general natural-language correctness proof',
    ),
)


def public_catalog() -> dict:
    return CATALOG.model_dump(mode='json')


def public_external_case() -> dict:
    """Fixed, inspection-only record; missing private artifacts are reported, not invented."""
    data = json.loads(EXTERNAL_CASE_INDEX.read_text())
    if data.get('schema_version') != 1 or data.get('case_id') != 'OSCAR_E1_R1_FRESH_ORDER' or data.get('release_authority') is not False:
        raise ValueError('invalid external case index')
    root = Path(data['evidence_root'])
    def matches(path: Path, expected: str) -> bool:
        return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected
    retained = {
        'admission_summary': matches(root / data['admission_summary'], data['admission_summary_sha256']),
        'execution_summary': matches(root / data['execution_summary'], data['execution_summary_sha256']),
        'frozen_protocol': matches(ROOT / data['frozen_protocol'], data['frozen_protocol_sha256']),
    }
    supplement_ok = True
    for line in EXTERNAL_SUPPLEMENT.read_text().splitlines():
        expected, relative = line.split('  ', 1)
        path = (root.parent.parent / relative).resolve()
        if not path.is_relative_to(root.parent.parent.resolve()) or not matches(path, expected):
            supplement_ok = False
    retained['post_execution_supplement'] = supplement_ok
    return {**data, 'local_digest_checks': retained,
            'local_digest_note': 'Content hashes are local integrity checks, not authenticated execution or release evidence.'}


def public_four_world_examples() -> dict:
    """Project retained author-created examples; never recompute a release verdict."""
    raw = FOUR_WORLD_ARTIFACT.read_bytes()
    artifact = json.loads(raw)
    if artifact.get('schema_version') != 2 or artifact.get('scope') != 'UNSIGNED_V2C_EXPERIMENT':
        raise ValueError('unsupported four-world research artifact')
    selected = {'refund_expected', 'refund_shared', 'refund_reference_output',
                'refund_observation'}
    worlds = ('previous_reference', 'previous_target', 'updated_reference', 'updated_target')
    cases = []
    for case in artifact['cases']:
        if case['configuration'] != 'refund_dev' or case['case_id'] not in selected:
            continue
        cases.append({
            'case_id': case['case_id'], 'configuration': case['configuration'],
            'findings': case['findings'], 'operations': case['operations'],
            'coverage': case['coverage'],
            'worlds': {name: {'final_observation': case['worlds'][name][-1],
                              'property': case['properties_v2'][name]} for name in worlds},
        })
    if {case['case_id'] for case in cases} != selected:
        raise ValueError('four-world examples missing from retained artifact')
    return {'schema_version': 1, 'release_authority': False,
            'origin': 'Retained same-author V2-C corrected exploratory artifact',
            'source_artifact': 'benchmarks/raw/v2c_corrected_exploratory.json',
            'source_sha256': hashlib.sha256(raw).hexdigest(), 'cases': cases,
            'limitation': 'Selected author-created examples, not a matched seven-method benchmark or independent policy oracle.'}


def public_matched_research() -> dict:
    """Summarize retained corrected comparison after checking its local digests."""
    expected = {}
    for line in (MATCHED_DIR / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split('  ', 1)
        if name not in {'primary.json', 'comparison.json'} or name in expected:
            raise ValueError('invalid matched research digest manifest')
        expected[name] = digest
    if set(expected) != {'primary.json', 'comparison.json'}:
        raise ValueError('incomplete matched research digest manifest')
    for name, digest in expected.items():
        if hashlib.sha256((MATCHED_DIR / name).read_bytes()).hexdigest() != digest:
            raise ValueError('matched research artifact digest mismatch')
    comparison = json.loads((MATCHED_DIR / 'comparison.json').read_text())
    protocol_hash = hashlib.sha256((ROOT / 'benchmarks/OARCDA_MATCHED_PROTOCOL.json').read_bytes()).hexdigest()
    if comparison.get('schema_version') != 1 or comparison.get('scope') != 'UNSIGNED_SYNTHETIC_RESEARCH_ONLY' or comparison.get('protocol_sha256') != protocol_hash or comparison.get('primary_sha256') != expected['primary.json']:
        raise ValueError('matched research protocol binding mismatch')
    supplement_raw = MATCHED_SUPPLEMENT.read_bytes()
    supplement = json.loads(supplement_raw)
    if supplement.get('scope') != 'UNSIGNED_SYNTHETIC_SUPPLEMENT':
        raise ValueError('unsupported matched supplement')
    sources = ('benchmarks/raw/v2c_terminal_negative_exploratory.json',
               'benchmarks/raw/v2c_spec_discrimination.json')
    if set(supplement.get('sources_sha256', {})) != set(sources) or any(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != supplement['sources_sha256'][name]
            for name in sources):
        raise ValueError('matched supplement source identity mismatch')
    return {'schema_version': 1, 'release_authority': False,
            'origin': 'Same-author synthetic refund and inventory cases',
            'protocol_sha256': protocol_hash, 'primary_sha256': expected['primary.json'],
            'comparison_sha256': expected['comparison.json'],
            'supplement_sha256': hashlib.sha256(supplement_raw).hexdigest(),
            'selection': comparison['experiment_a']['summary'],
            'oracles': comparison['experiment_b']['summary'],
            'target_fault_rows': comparison['experiment_b']['target_fault_rows'],
            'correct_target_rows': comparison['experiment_b']['correct_target_rows'],
            'response_ablation': supplement['response_ablation'],
            'specification_mutation_budget_3': supplement['specification_mutation_budget_3'],
            'limitations': comparison['limitations'] + supplement['limitations'] + [
                'The first completed result and post-outcome correction remain retained separately.',
                'The Hypothesis baseline schedules a finite pool; it does not generate new business histories.',
                'These unsigned research classifications cannot authorize a release.']}
