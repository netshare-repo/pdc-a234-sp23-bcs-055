import subprocess,sys,time,json,datetime
from pathlib import Path
from xmlrpc.client import ServerProxy
root=Path(__file__).resolve().parent; log=root/'election_log.txt'; log.unlink(missing_ok=True)
base=19000; ps=[]
def states(ids):
    result=[]
    for i in ids:
        try:
            with ServerProxy(f'http://127.0.0.1:{base+i}') as rpc: result.append(rpc.status())
        except OSError: result.append(-1)
    return result
def wait(ids,leader,timeout):
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        if states(ids)==[leader]*len(ids): return time.monotonic()-start
        time.sleep(.1)
    raise RuntimeError(f'No convergence: {states(ids)}')
try:
    for i in range(5): ps.append(subprocess.Popen([sys.executable,str(root/'node.py'),'--id',str(i),'--base-port',str(base),'--log',str(log)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
    wait(range(5),4,20); time.sleep(4); assert states(range(5))==[4]*5; print('All five nodes agree: leader 4')
    (root/'before_failure.txt').write_text(log.read_text())
    start=time.monotonic(); ps[4].kill(); ps[4].wait()
    with log.open('a') as f: f.write(f'{datetime.datetime.now().isoformat(timespec="milliseconds")} TEST KILLED node4\n')
    wait(range(4),3,10); elapsed=time.monotonic()-start
    result={'initial_leader':4,'killed_node':4,'new_leader':3,'survivor_states':states(range(4)),'failover_seconds':round(elapsed,3),'passed':elapsed<10}
    (root/'fault_test.json').write_text(json.dumps(result,indent=2)); (root/'after_failure.txt').write_text(log.read_text()); print(json.dumps(result,indent=2))
finally:
    for p in ps:
        if p.poll() is None: p.terminate()
    for p in ps: p.wait()
