# Lab Assignment 3 — Parts I and II
Roll: SP23-BCS-055 (replace consistently if needed). Python 3.9+; no third-party libraries.

From this folder:
```
python gen_log.py SP23-BCS-055 log.txt
python benchmark.py SP23-BCS-055
python election/test_cluster.py
```
Generate the original 500,000-line input before running. benchmark.py runs all nine configurations and checks all IP totals and status counts. The timing includes reading the input, starting workers, processing and merging; output writing is excluded. `summary.json` is the most recent run, `summary_<mode>.json` is the latest run of that mode, and numbered summaries retain each worker count. IP request and byte totals are in `ip_totals_*.json`.

The election test starts five actual processes, waits for a stable leader, kills node 4, polls survivors and records the elapsed time. To demonstrate manually, use five terminals with `python election/node.py --id 0` through `--id 4`. All use ports 9000–9004 and the same `election_log.txt`. Wait until all agree on node 4, then stop terminal 4 with Ctrl+C. Optional `--run-pipeline` on every node starts the Part-I pipeline on newly elected leaders (not exactly-once execution under partitions). The provided automated test uses ports 19000–19004 and tests election separately from job execution. Inspect `election/before_failure.txt`, `after_failure.txt`, and `fault_test.json`. Capture a terminal or editor screenshot of the actual log if required. The design assumes crash-stop failures, not Byzantine behavior or partition-safe consensus.


# Lab Assignment 4 — Parts III, IV and V
Roll: SP23-BCS-055. GPU results were measured on Kaggle T4. Cloud and Spark distributed measurements remain pending.

## Part III: Kaggle GPU T4
Upload this folder as a Kaggle dataset or upload the ZIP and extract it. Enable GPU T4 in Notebook Settings. Use the included `GPU_T4.ipynb` or run these commands in a notebook terminal/cells (change directory to this folder):
```
!nvidia-smi
!python gen_image.py SP23-BCS-055 image.raw
!python gpu/benchmark.py SP23-BCS-055
!cat gpu/optimized_compiler.txt
```
The benchmark uses CUDA events; naive and tiled versions use the same 4096x4096 input and edge replication. The async version uses four streams, pinned memory, independent buffers and halo rows. Its kernel_ms is the sum of four per-stream kernel event intervals (may include scheduling contention); async_ms is the wall-clock GPU timeline span from first transfer to all output transfers complete. Compare all output SHA-256 hashes. Screenshot `ptxas` diagnostics showing shared memory usage for tiled_blur. For overlap evidence, if Nsight Systems is installed, run from this folder:
```
!nsys profile --trace=cuda -o gpu/async_trace gpu/async image.raw gpu/profile.raw gpu/profile_timing.json
!nsys stats gpu/async_trace.nsys-rep
```
Download the trace and inspect the CUDA timeline using Nsight Systems; screenshot concurrent copies/kernels if observed. Do not assert overlap or speedup if not measured. If `nsys` is unavailable, use an available CUDA profiler. The original optimized kernel used 400 bytes; the revised separable kernel uses 1040 bytes of shared memory per 16x16 block. The 4-band pipeline reduces redundant reads but transfer overhead can outweigh gains. Metrics are created after a successful run.

## Part IV: Cloud vs Edge
Run `python gen_log.py SP23-BCS-055 log.txt` (or reuse the root log.txt). On your laptop, run:
```
python cloud_edge/edge_program.py log.txt --workers 2 --location edge --out cloud_edge/edge_metrics.json
```
Create a Linux VM using your provider's available free-tier allocation; check costs and shut it down afterwards. Enable SSH from your IP only. Replace USER, HOST, KEY with your own values; ensure Python 3 is installed. In a Bash terminal (WSL/Git Bash/Linux):
```
ssh -i KEY USER@HOST 'mkdir -p ~/pdc'
scp -i KEY cloud_edge/edge_program.py USER@HOST:~/pdc/
time scp -i KEY log.txt USER@HOST:~/pdc/
ssh -i KEY USER@HOST 'cd ~/pdc && python3 edge_program.py log.txt --workers 2 --location cloud --out cloud_metrics.json'
scp -i KEY USER@HOST:~/pdc/cloud_metrics.json cloud_edge/
```
Record the `real` seconds from the timed input transfer in timing_notes.md. The included reference_metrics.json is an actual container-only reference run, not a laptop/cloud VM comparison. Use same worker count and same input; record hardware specs; take screenshots and compare cloud compute plus transfer against edge compute. Do not include SSH credentials in GitHub.

## Part V: Spark standalone, two actual worker processes (Linux/WSL)
Install Java 17 and Apache Spark 3.5.x with Python 3.9–3.11. Set SPARK_HOME to the extracted distribution and PATH to its bin and sbin folders. Use the same machine with two standalone Worker JVM processes, not local[2]. Run from repository root with sufficient RAM (about 5 GB free). Start master and first worker:
```
export SPARK_MASTER_HOST=127.0.0.1
$SPARK_HOME/sbin/start-master.sh
SPARK_WORKER_INSTANCES=1 SPARK_WORKER_CORES=1 SPARK_WORKER_MEMORY=1g SPARK_WORKER_PORT=7078 SPARK_WORKER_WEBUI_PORT=8081 $SPARK_HOME/sbin/start-worker.sh spark://127.0.0.1:7077
python gen_log.py SP23-BCS-055 log.txt
$SPARK_HOME/bin/spark-submit --master spark://127.0.0.1:7077 --total-executor-cores 1 --executor-cores 1 --executor-memory 512m mapreduce/spark_job.py SP23-BCS-055 "file://$PWD/log.txt" --workers 1 --hold 20
```
Start the second worker with a separate process, work directory and ports:
```
mkdir -p /tmp/pdc-worker2
$SPARK_HOME/bin/spark-class org.apache.spark.deploy.worker.Worker --cores 1 --memory 1g --port 7079 --webui-port 8082 --work-dir /tmp/pdc-worker2 spark://127.0.0.1:7077
```
Leave that terminal open. In another terminal from this folder, run:
```
$SPARK_HOME/bin/spark-submit --master spark://127.0.0.1:7077 --total-executor-cores 2 --executor-cores 1 --executor-memory 512m mapreduce/spark_job.py SP23-BCS-055 "file://$PWD/log.txt" --workers 2 --hold 60
```
Open http://127.0.0.1:8080 while app runs; verify two alive workers and two executors. Also screenshot app UI http://127.0.0.1:4040 Executors/Stages to show tasks on both workers. If both workers do not receive tasks, do not claim scaling evidence; rerun. The supplied job uses flatMap (mapper), reduceByKey (shuffle/reduce), takeOrdered (global top 20). The included mapper/reducer from the appendix were locally tested as a correctness reference. The generator has only 8 unique paths, so top 20 contains 8 entries. The actual distributed job must generate its own metrics. Stop the second worker with Ctrl+C, then run stop-worker.sh and stop-master.sh.
