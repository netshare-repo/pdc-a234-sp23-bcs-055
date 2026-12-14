from multiprocessing import Process,Queue,freeze_support
from common import parse,transform,aggregate,merge,cli
def parse_stage(lines,q):
    for i in range(0,len(lines),4096): q.put([parse(x) for x in lines[i:i+4096]])
    q.put(None)
def filter_stage(q,out):
    while True:
        batch=q.get()
        if batch is None: break
        out.put([v for x in batch if (v:=transform(x)) is not None])
    out.put(None)
def aggregate_stage(q,out):
    def batches():
        while True:
            batch=q.get()
            if batch is None: return
            yield aggregate(batch)
    out.put(merge(batches()))
def run(lines,n):
    q1,q2,out=Queue(4),Queue(4),Queue(1)
    ps=[Process(target=parse_stage,args=(lines,q1)),Process(target=filter_stage,args=(q1,q2)),Process(target=aggregate_stage,args=(q2,out))]
    for p in ps: p.start()
    result=out.get(timeout=180)
    for p in ps: p.join(); assert p.exitcode==0
    return result
if __name__=='__main__': freeze_support(); cli('pipeline',run)
