import re,json,csv,argparse,time
from collections import Counter
from pathlib import Path
PATTERN=re.compile(r'^(\S+) - - \[[^\]]+\] "[^"\n]+" (\d{3}) (\d+)$')
BUCKETS=('2xx','3xx','4xx','5xx')
def parse(line):
    m=PATTERN.fullmatch(line.rstrip('\r\n'))
    return (m[1],int(m[2]),int(m[3])) if m else None
def transform(record):
    if record is None: return None
    ip,status,size=record; bucket=f'{status//100}xx'
    return (ip,bucket,size) if bucket in BUCKETS else None
def aggregate(records):
    requests,sizes,statuses=Counter(),Counter(),Counter()
    for item in records:
        if item is None: continue
        ip,bucket,size=item; requests[ip]+=1; sizes[ip]+=size; statuses[bucket]+=1
    return requests,sizes,statuses
def process_chunk(lines): return aggregate(transform(parse(line)) for line in lines)
def merge(parts):
    result=(Counter(),Counter(),Counter())
    for part in parts:
        for target,source in zip(result,part): target.update(source)
    return result
def chunks(lines,n): return [lines[i*len(lines)//n:(i+1)*len(lines)//n] for i in range(n)]
def cli(mode,run):
    p=argparse.ArgumentParser(); p.add_argument('roll'); p.add_argument('input',nargs='?',default='log.txt'); p.add_argument('--workers',type=int,default=3 if mode=='pipeline' else 1); p.add_argument('--out',default='.')
    a=p.parse_args(); assert a.workers>0
    start=time.perf_counter()
    with open(a.input,encoding='utf-8') as f: lines=f.readlines()
    requests,sizes,statuses=run(lines,a.workers); elapsed=time.perf_counter()-start
    workers=3 if mode=='pipeline' else a.workers
    top=min(requests,key=lambda ip:(-requests[ip],ip)) if requests else None
    summary=dict(roll=a.roll,mode=mode,num_workers=workers,elapsed_seconds=round(elapsed,6),total_lines=len(lines),status_counts={b:statuses[b] for b in BUCKETS},top_ip=top,top_ip_requests=requests[top] if top else 0)
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True)
    for name in ['summary.json',f'summary_{mode}.json',f'summary_{mode}_{workers}.json']: (out/name).write_text(json.dumps(summary,indent=2)+'\n')
    (out/f'ip_totals_{mode}.json').write_text(json.dumps({ip:{'requests':requests[ip],'total_bytes':sizes[ip]} for ip in sorted(requests)},indent=2))
    path=out/'results.csv'; exists=path.exists()
    with path.open('a',newline='') as f:
        w=csv.writer(f)
        if not exists: w.writerow(['mode','workers','elapsed_seconds','total_lines','throughput_lines_per_second'])
        w.writerow([mode,workers,round(elapsed,6),len(lines),round(len(lines)/elapsed,2)])
    print(json.dumps(summary,indent=2),flush=True)
