"""Separate post-outcome terminal negative control; no frozen-result overwrite."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json,resource
from backend.app.experimental.contract_delta.negative_control import run_terminal_negative
ROOT=Path(__file__).resolve().parents[1]

def run():
    path=ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V5.json';raw=path.read_bytes();digest=sha256(raw).hexdigest()
    if digest!=(ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V5.sha256').read_text().split()[0]:raise ValueError('negative-control amendment hash differs')
    start=perf_counter();first=run_terminal_negative();again=[run_terminal_negative() for _ in range(2)]
    signature=lambda x:(x['old_final_accepted'],x['new_final_accepted'],x['new_reference_target_agree'],
                        x['properties'],x['worlds']['updated_target'][-1])
    return {'schema_version':1,'status':'POST_OUTCOME_EXPLORATORY','amendment_sha256':digest,
        'original':first,'replay_attempts':2,'replay_confirmed':all(signature(x)==signature(first) for x in again),
        'total_seconds':perf_counter()-start,'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
