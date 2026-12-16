"""Isolated experimental obligation-discovery CLI; no V1 release authority."""
import argparse
import json
from pathlib import Path
from backend.app.contracts.models import TransitionContract
from backend.app.intent.models import ChangeRequest
from backend.app.intent.provider import OfflineProvider,TestProvider,APIProvider,ProviderError
from backend.app.planner.analysis import compile_obligations
from backend.app.planner.interactions import synthesize_interactions
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.experimental.obligation_discovery.admission import admit_batch


def main(argv=None):
    parser=argparse.ArgumentParser(description='Experimental, unsigned semantic obligation discovery')
    parser.add_argument('request',type=Path)
    parser.add_argument('approved_contract',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--offline',action='store_true',help='no model proposals; deterministic baseline only')
    mode.add_argument('--scripted-response',type=Path,help='bounded local synthetic provider response')
    mode.add_argument('--live',action='store_true',help='one explicitly owner-authorized external request')
    parser.add_argument('--owner-approved',action='store_true',help='required in addition to external owner authorization for --live')
    args=parser.parse_args(argv)
    request=ChangeRequest.model_validate_json(args.request.read_text())
    contract=TransitionContract.model_validate_json(args.approved_contract.read_text())
    if args.offline:
        provider=OfflineProvider();raw=provider.propose_obligations(request,contract);label='OFFLINE_EMPTY'
    elif args.scripted_response:
        raw=json.loads(args.scripted_response.read_text())
        provider=TestProvider(raw);raw=provider.propose_obligations(request,contract);label='SCRIPTED'
    else:
        if not args.owner_approved:
            parser.error('--live requires explicit owner authorization and --owner-approved')
        provider=APIProvider(allow_live=True,retries=0)
        raw=provider.propose_obligations(request,contract);label='LIVE_AUTHORIZED'
    report=admit_batch(request,contract,raw,provider_id=provider.provider_id,mode=label)
    output={'report':report.model_dump(mode='json'),
            'existing_obligations':{
                'base':[x.id for x in compile_obligations(contract)],
                'interaction':[x.id for x in synthesize_interactions(contract)],
                'concurrent':[x.obligation_id for x in compile_scenarios(contract)]}}
    print(json.dumps(output,sort_keys=True,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
