"""Five-node Bully algorithm, XML-RPC transport, crash-stop failure model."""
import argparse,threading,time,datetime,http.client,subprocess,sys
from xmlrpc.server import SimpleXMLRPCServer
from xmlrpc.client import ServerProxy,Transport
from pathlib import Path
class TimeoutTransport(Transport):
    def make_connection(self,host): return http.client.HTTPConnection(host,timeout=0.35)
class Node:
    def __init__(self,id,base,log,job=None):
        self.job=job; self.job_started=False; self.id=id; self.base=base; self.logfile=log; self.leader=None; self.lock=threading.RLock(); self.pending=threading.Event(); self.stop=threading.Event(); self.last_announcement=0
    def log(self,msg):
        line=f'{datetime.datetime.now().isoformat(timespec="milliseconds")} node{self.id} {msg}\n'
        with open(self.logfile,'a',encoding='utf-8') as f: f.write(line)
        print(line,end='',flush=True)
    def call(self,peer,method,*args):
        self.log(f'SEND {method.upper()} to node{peer}')
        try:
            with ServerProxy(f'http://127.0.0.1:{self.base+peer}',transport=TimeoutTransport(),allow_none=True) as rpc: ans=getattr(rpc,method)(*args)
            self.log(f'RECV {method.upper()} reply from node{peer}: {ans}'); return ans
        except Exception:
            self.log(f'TIMEOUT {method.upper()} node{peer}'); return None
    def heartbeat(self,sender):
        self.log(f'RECV HEARTBEAT from node{sender}'); return self.leader==self.id
    def election(self,sender):
        self.log(f'RECV ELECTION from node{sender}')
        if sender>=self.id: return False
        self.pending.set(); return True
    def coordinator(self,leader):
        self.log(f'RECV COORDINATOR from node{leader}')
        with self.lock:
            if leader<self.id: self.pending.set(); return False
            if self.leader==self.id: self.job_started=False
            self.leader=leader; self.last_announcement=time.monotonic()
        return True
    def elect(self):
        self.log('ELECTION START'); started=time.monotonic(); higher=False
        for p in range(self.id+1,5):
            if self.call(p,'election',self.id): higher=True
        if not higher:
            with self.lock: self.leader=self.id; self.last_announcement=time.monotonic()
            self.log(f'LEADER node{self.id}')
            for p in range(5):
                if p!=self.id: self.call(p,'coordinator',self.id)
            if self.job and not self.job_started:
                self.job_started=True; self.log('START PIPELINE'); subprocess.Popen(self.job)
        else:
            # Higher nodes perform their own election and announce the result.
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                if self.last_announcement>=started: return
                time.sleep(.05)
            if self.last_announcement<started: self.pending.set()
    def status(self): return self.leader if self.leader is not None else -1
    def run(self):
        server=SimpleXMLRPCServer(('127.0.0.1',self.base+self.id),allow_none=True,logRequests=False)
        for method in ['heartbeat','election','coordinator','status']: server.register_function(getattr(self,method),method)
        threading.Thread(target=server.serve_forever,daemon=True).start(); time.sleep(1); self.pending.set(); misses=0
        try:
            while True:
                if self.pending.is_set(): self.pending.clear(); self.elect(); misses=0
                leader=self.leader
                if leader is None: self.pending.set()
                elif leader!=self.id:
                    misses=0 if self.call(leader,'heartbeat',self.id) else misses+1
                    if misses>=3: self.log(f'FAILURE DETECTED node{leader}'); self.pending.set(); misses=0
                time.sleep(1)
        finally: server.shutdown(); server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--id',type=int,choices=range(5),required=True); p.add_argument('--base-port',type=int,default=9000); p.add_argument('--log',default='election_log.txt'); p.add_argument('--run-pipeline',action='store_true'); p.add_argument('--roll',default='SP23-BCS-055'); a=p.parse_args(); root=Path(__file__).resolve().parents[1]; job=[sys.executable,str(root/'pipeline/pipeline.py'),a.roll,str(root/'log.txt'),'--out',str(root/'election'/f'leader_{a.id}_output')] if a.run_pipeline else None; Node(a.id,a.base_port,a.log,job).run()
