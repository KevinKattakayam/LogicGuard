"""Offline paired evaluation of frozen Phase 11C proposals. No provider calls."""
import hashlib
import json
import sys
import time
from pathlib import Path

from backend.app.contracts.models import ContractApproval, TransitionContract
from backend.app.experimental.obligation_discovery.admission import admit_batch
from backend.app.experimental.obligation_discovery.alignment import align_proposal
from backend.app.experimental.obligation_discovery.models import ObligationProposal
from backend.app.intent.models import ChangeRequest, RequirementSource

DATASET_SHA256 = '3296a305c10a840d2a8ec65b76afbeb6530b3d979d1bd148becbbe662913d044'
PROTOCOL_SHA256 = '9799026a9f09c7278303c355ed412d72843357740bdf79eba862f87313b90a2e'


def _read_frozen(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f'frozen artifact hash mismatch: {path}')
    return raw


def evaluate():
    data = json.loads(_read_frozen('benchmarks/PHASE11C_ALIGNMENT_DATASET.json', DATASET_SHA256))
    _read_frozen('docs/PHASE11C_ALIGNMENT_PROTOCOL.md', PROTOCOL_SHA256)
    contract = TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    rows = []
    for case in data['cases']:
        name, source, raw = case['case_id'], case['source_text'], case['proposal']
        request = ChangeRequest(request_id='request-' + name,
            sources=(RequirementSource.from_text('source-' + name, 'requirement', 'v1', source),),
            draft_contract=contract.model_copy(update={'approval':ContractApproval(status='DRAFT')}))
        start = time.perf_counter_ns()
        try:
            proposal = ObligationProposal.model_validate_json(json.dumps(raw))
            structural = True
        except ValueError:
            proposal, structural = None, False
        structure_ns = time.perf_counter_ns() - start
        start = time.perf_counter_ns()
        grounded = structural
        if proposal is not None:
            try:
                for span in proposal.evidence:request.verify_span(span)
            except ValueError:
                grounded = False
        grounding_ns = time.perf_counter_ns() - start
        start = time.perf_counter_ns()
        admitted = admit_batch(request, contract, {'proposals':[raw]}).decisions[0]
        admission_ns = time.perf_counter_ns() - start
        start = time.perf_counter_ns()
        aligned = align_proposal(request, contract, proposal) if proposal is not None else None
        alignment_ns = time.perf_counter_ns() - start
        rows.append(dict(case_id=name, partition=case['partition'], mechanism=case['mechanism'],
            expected_alignment=case['expected_alignment'], structure_valid=structural,
            grounded=grounded, existing_admission=admitted.status,
            existing_reference_executions=admitted.reference_executions,
            alignment_code=aligned.code if aligned else 'REJECTED_STRUCTURE',
            alignment_reason=aligned.reason if aligned else 'invalid schema',
            alignment_matches_label=bool(aligned and aligned.code == case['expected_alignment']),
            combined_status=(aligned.code if aligned and aligned.code != 'ALIGNED' else admitted.status),
            timings_ns=dict(structure=structure_ns, grounding=grounding_ns,
                            admission=admission_ns, alignment=alignment_ns)))
    return dict(schema_version=1, dataset_sha256=DATASET_SHA256,
                protocol_sha256=PROTOCOL_SHA256, case_count=len(rows), rows=rows,
                note='Author-created offline paired evaluation; nanosecond timings are local wall clock, not provider cost')


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '-':
        print(json.dumps(evaluate(),indent=2,sort_keys=True))
        raise SystemExit(0)
    destination = Path(sys.argv[1]) if len(sys.argv) == 2 else Path('benchmarks/PHASE11C_ALIGNMENT_RESULTS.json')
    if destination.exists():raise SystemExit('refusing to overwrite existing evaluation')
    destination.write_text(json.dumps(evaluate(),indent=2,sort_keys=True) + '\n')
    print(destination)
