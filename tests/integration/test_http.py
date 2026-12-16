"""Real loopback HTTP integration; run with network permission."""
import json
import socket
import subprocess
import sys
import time
from urllib.request import Request, urlopen
import pytest


@pytest.mark.http
def test_real_fastapi_http_boundary():
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
    except PermissionError:
        pytest.skip("sandbox denies loopback sockets; run integration test with network permission")
    process = subprocess.Popen([sys.executable,"-m","scripts.run_demo","examples/approved_contract.json",
        "--test-mode","--port",str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        for _ in range(30):
            if process.poll() is not None:
                pytest.fail("API process exited during startup")
            try:
                with urlopen(f"http://127.0.0.1:{port}/openapi.json",timeout=0.5) as response:
                    assert response.status==200
                break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("API did not start before timeout")
        op={"kind":"CREATE","operation_id":"http-1","account_id":"a1","refund_id":"r1","amount_minor":800000}
        request=Request(f"http://127.0.0.1:{port}/operations",data=json.dumps(op).encode(),
                        headers={"Content-Type":"application/json"},method="POST")
        with urlopen(request,timeout=2) as response:
            body=json.load(response)
            assert response.status==200 and body["reason"]=="CREATED"
            assert body["records"][0]["amount_minor"]==800000
    finally:
        process.terminate()
        try:
            process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=3)
