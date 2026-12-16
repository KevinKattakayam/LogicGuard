import json
import subprocess
import sys
from pathlib import Path


def call(*args):
    return subprocess.run([sys.executable,'-m','scripts.logicguard',*args],
                          capture_output=True,text=True,timeout=15)


def test_cli_pass_block_hold_and_bundle(tmp_path):
    contract='examples/approved_contract.json'
    assert call('validate',contract).returncode==0
    good=call('verify',contract,'--json')
    assert good.returncode==0 and json.loads(good.stdout)['decision']=='PASS'
    bad=call('verify',contract,'--candidate','stale_pending','--demo-fault')
    assert bad.returncode==3 and json.loads(bad.stdout)['decision']=='BLOCK'
    hold=call('verify',contract,'--trace-budget','0')
    assert hold.returncode==2 and json.loads(hold.stdout)['decision']=='HOLD'
    path=tmp_path/'bundle.json'
    assert call('export',contract,'--output',str(path)).returncode==0
    assert call('inspect',str(path)).returncode==0
    assert call('verify',contract,'--candidate','stale_pending').returncode==4
