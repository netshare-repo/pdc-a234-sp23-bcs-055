import pathlib,subprocess,json,sys,hashlib
p=pathlib.Path(__file__).resolve().parent
roll=sys.argv[1] if len(sys.argv)>1 else 'SP24-BCS-081'
image=p.parent/'image.raw'; baseline=None; hashes=[]
for version in ['naive','optimized','async']:
    binary=p/version
    cmd=['nvcc','-O3','-arch=sm_75','-Xptxas=-v',str(p/f'{version}.cu'),'-o',str(binary)]
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True); (p/f'{version}_compiler.txt').write_text(result.stdout); print(result.stdout); result.check_returncode()
    subprocess.run([str(binary),str(image),str(p/f'{version}.raw'),str(p/f'{version}_timing.json')],check=True)
    raw=json.loads((p/f'{version}_timing.json').read_text()); baseline=raw['kernel_ms'] if baseline is None else baseline
    metrics=dict(roll=roll,version=version,image_size='4096x4096',gpu='T4' if 'T4' in raw['gpu'] else raw['gpu'],kernel_ms=raw['kernel_ms'],speedup_vs_naive=round(baseline/raw['kernel_ms'],4))
    if version=='async': metrics['async_ms']=raw['async_ms']
    for name in ['kernel_metrics.json',f'kernel_metrics_{version}.json']: (p/name).write_text(json.dumps(metrics,indent=2))
    hashes.append(hashlib.sha256((p/f'{version}.raw').read_bytes()).hexdigest()); print(metrics)
assert len(set(hashes))==1,'GPU outputs differ'; print('All three output images match byte-for-byte.')
