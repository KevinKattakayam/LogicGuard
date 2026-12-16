"""Run the synthetic refund API with an approved contract file."""
import argparse
from pathlib import Path
import uvicorn
from backend.app.contracts.models import TransitionContract
from backend.app.demo.service import create_app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("contract", type=Path)
    parser.add_argument("--db", default=":memory:")
    parser.add_argument("--test-mode", action="store_true", help="enable activation and reset for isolated local testing")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    contract = TransitionContract.model_validate_json(args.contract.read_text())
    uvicorn.run(create_app(contract, args.db, args.test_mode), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
