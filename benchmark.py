import sys,subprocess,pathlib,json
p=pathlib.Path(__file__).resolve().parent
roll=sys.argv[1] if len(sys.argv)>1 else 'SP23-BCS-055'
(p/'results.csv').unlink(missing_ok=True)
for script,ns in [('data_parallel',[1,2,4,8]),('threaded',[1,2,4,8]),('pipeline',[3])]:
    for n in ns: subprocess.run([sys.executable,str(p/'pipeline'/f'{script}.py'),roll,str(p/'log.txt'),'--workers',str(n),'--out',str(p)],check=True)
keys=['total_lines','status_counts','top_ip','top_ip_requests']
all_results=[json.loads((p/f'summary_{m}.json').read_text()) for m in ['data_parallel','threaded','pipeline']]
assert all({k:r[k] for k in keys}=={k:all_results[0][k] for k in keys} for r in all_results)
assert len({(p/f'ip_totals_{m}.json').read_bytes() for m in ['data_parallel','threaded','pipeline']})==1
print('Verified identical aggregate results across all modes.')
