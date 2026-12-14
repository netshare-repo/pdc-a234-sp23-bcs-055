from multiprocessing import Pool,freeze_support
from common import cli,chunks,merge,process_chunk
def run(lines,n):
    if n==1: return process_chunk(lines)
    with Pool(n) as pool: return merge(pool.map(process_chunk,chunks(lines,n)))
if __name__=='__main__': freeze_support(); cli('data_parallel',run)
