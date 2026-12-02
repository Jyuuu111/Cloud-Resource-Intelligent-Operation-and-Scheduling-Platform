"""Bounded WSGI server used by isolated benchmark runs, not the demo process."""
import argparse,os
parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=5191);parser.add_argument('--threads',type=int,default=16);parser.add_argument('--wal',action='store_true');args=parser.parse_args()
from server import app
import authorization
from simulation import runtime as rt
from scale_api import ensure_indexes
authorization.initialize()
with rt.connection() as c:
    if args.wal:c.execute('PRAGMA journal_mode=WAL')
    ensure_indexes(c);c.commit()
from waitress import serve
serve(app,host='127.0.0.1',port=args.port,threads=args.threads,connection_limit=256,channel_timeout=45,max_request_body_size=16*1024*1024)
