"""Local WSGI entry point; initialize indexes and persisted display aggregates."""
import os
import authorization
from simulation import runtime as rt
from server import app
from waitress import serve

if __name__=='__main__':
    authorization.initialize()
    if os.getenv('CLOUDSCOPE_SQLITE_WAL','1')=='1':
        with rt.connection() as c:c.execute('PRAGMA journal_mode=WAL')
    host=os.getenv('CLOUDSCOPE_HOST','127.0.0.1');port=int(os.getenv('CLOUDSCOPE_PORT','5100'))
    print(f'CloudScope ready: http://{host}:{port}; indexes and display aggregates initialized',flush=True)
    serve(app,host=host,port=port,threads=int(os.getenv('CLOUDSCOPE_THREADS','16')),connection_limit=256,channel_timeout=45,max_request_body_size=16*1024*1024)
