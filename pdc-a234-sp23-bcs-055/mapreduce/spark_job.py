"""Run using spark-submit against a standalone master with 1 or 2 workers."""
import argparse,json,time,re,os
from pathlib import Path
from pyspark.sql import SparkSession
PATTERN=re.compile(r'"GET (\S+) HTTP')
def mapper(line):
    m=PATTERN.search(line)
    return [(m.group(1),1)] if m else []
def main():
    p=argparse.ArgumentParser();p.add_argument('roll');p.add_argument('input');p.add_argument('--workers',type=int,required=True);p.add_argument('--out',default='mapreduce');p.add_argument('--hold',type=int,default=0);a=p.parse_args()
    spark=SparkSession.builder.appName('PDC Path MapReduce').getOrCreate(); sc=spark.sparkContext
    try:
        start=time.perf_counter()
        top=sc.textFile(a.input,minPartitions=a.workers*4).flatMap(mapper).reduceByKey(lambda x,y:x+y,numPartitions=a.workers*4).takeOrdered(20,key=lambda item:(-item[1],item[0]))
        elapsed=time.perf_counter()-start
        out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
        metrics=dict(roll=a.roll,workers=a.workers,elapsed_seconds=round(elapsed,6),top_path=top[0][0],top_count=top[0][1])
        for name in ['mapreduce_metrics.json',f'mapreduce_metrics_{a.workers}.json']: (out/name).write_text(json.dumps(metrics,indent=2))
        (out/f'top20_{a.workers}.txt').write_text(''.join(f'{k}\t{v}\n' for k,v in top));print(json.dumps(metrics,indent=2),flush=True)
        print('Spark UI:',sc.uiWebUrl,flush=True)
        if a.hold: time.sleep(a.hold) # Keep completed stage visible in UI.
    finally: spark.stop()
if __name__=='__main__': main()
