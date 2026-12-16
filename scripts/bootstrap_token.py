"""Create a random local bootstrap token file outside the repository."""
import argparse
import os
from pathlib import Path
from secrets import token_urlsafe


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    args=parser.parse_args()
    path=args.path.resolve()
    root=Path(__file__).resolve().parents[1]
    if path.is_relative_to(root):raise ValueError('bootstrap token must be outside the repository')
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w') as handle:handle.write(token_urlsafe(48)+'\n')
    print(f'token file created at {path}; mode 0600')

if __name__=='__main__':main()
