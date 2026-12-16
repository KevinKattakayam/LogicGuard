"""Generate a local Ed25519 keypair outside the repository."""
import argparse
from pathlib import Path
from backend.app.security.attestation import generate_keypair


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--private',type=Path,required=True)
    parser.add_argument('--public',type=Path,required=True)
    args=parser.parse_args()
    ident=generate_keypair(args.private,args.public)
    print(f'key_id={ident}')
    print(f'private={args.private} (mode 0600)')
    print(f'public={args.public}')

if __name__=='__main__':main()
