"""CPU-only parallel count of log status codes; identical code on edge and VM."""
import argparse,time,json,platform
from multiprocessing import Pool,freeze_support
from collections import Counter

def count(lines):
    counts=Counter()
    for line in lines:
        fields=line.rsplit(' ',2)
        if len(fields)==3 and fields[-2].isdigit(): counts[fields[-2]]+=1
    return counts

def main():
    p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('--workers',type=int,default=2);p.add_argument('--location',default='edge');p.add_argument('--out',default='edge_metrics.json');a=p.parse_args(); start=time.perf_counter()
    with open(a.input) as f: lines=f.readlines()
    with Pool(a.workers) as pool: parts=pool.map(count,[lines[i*len(lines)//a.workers:(i+1)*len(lines)//a.workers] for i in range(a.workers)])
    total=Counter();[total.update(part) for part in parts]
    result=dict(location=a.location,workers=a.workers,elapsed_seconds=round(time.perf_counter()-start,6),total_lines=len(lines),status_counts=dict(total),platform=platform.platform())
    with open(a.out,'w') as f: json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))
if __name__=='__main__': freeze_support();main()
