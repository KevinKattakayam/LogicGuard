"""Run local LogicGuard workspace on loopback."""
import argparse
import uvicorn
from backend.app.orchestration.api import create_app


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--db',default='logicguard-app.db')
    p.add_argument('--port',type=int,default=8000)
    p.add_argument('--demo',action='store_true')
    p.add_argument('--enable-live',action='store_true')
    p.add_argument('--demo-worker-delay',type=float,default=0,
                   help='controlled local demonstration delay in seconds (requires --demo)')
    args=p.parse_args()
    if not 0<=args.demo_worker_delay<=5 or (args.demo_worker_delay and not args.demo):
        p.error('demo worker delay requires --demo and must be between 0 and 5 seconds')
    uvicorn.run(create_app(args.db,demo_mode=args.demo,enable_live=args.enable_live,
                           test_worker_delay=args.demo_worker_delay,
                           allowed_origin_ports=(5173,args.port)),host='127.0.0.1',port=args.port)

if __name__=='__main__':main()
