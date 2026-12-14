from concurrent.futures import ThreadPoolExecutor
from common import cli,chunks,merge,process_chunk
def run(lines,n):
    if n==1: return process_chunk(lines)
    with ThreadPoolExecutor(n) as pool: return merge(pool.map(process_chunk,chunks(lines,n)))
if __name__=='__main__': cli('threaded',run)
