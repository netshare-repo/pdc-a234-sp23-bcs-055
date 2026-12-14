# PDC Assignments 3 & 4

**Muhammad Hashim — SP23-BCS-055**  
CSC334 Parallel and Distributed Computing | Instructor: Anum Zehra | COMSATS University Islamabad

This repository combines all five parts in the layout specified in the assignment. See [RUN_GUIDE.md](RUN_GUIDE.md) for full execution instructions.

## Reproduce the experiments

Run from the repository root. Python 3.9+ is required for the CPU scripts.

```sh
python gen_log.py SP23-BCS-055 log.txt
python benchmark.py SP23-BCS-055
python election/test_cluster.py
```

The commands overwrite current benchmark summaries and the election output; preserve the submitted evidence first. On Kaggle with a Tesla T4 and CUDA compiler:

```sh
python gen_image.py SP23-BCS-055 image.raw
python gpu/benchmark.py SP23-BCS-055
nsys profile --trace=cuda --sample=none --cpuctxsw=none --force-overwrite=true -o gpu/reproduced_async_profile ./gpu/async image.raw gpu/reproduced_async.raw gpu/reproduced_timing.json
nsys stats --report cuda_gpu_trace gpu/reproduced_async_profile.nsys-rep
```

Generated log and raw images, and compiled CUDA binaries, are excluded to keep the repository compact. The deterministic generators reproduce the inputs. GPU output hashes are in `gpu/output_sha256.json`.

## Evidence and status

| Part | Status | Evidence |
| --- | --- | --- |
| I — Parallel pipeline | Executed on student laptop | `results.csv`, `results_run1.csv`–`results_run3.csv`, `results_median.csv`, summaries and screenshots |
| II — Bully election | Student test passed in 4.953 seconds | `election/fault_test.json`, terminal excerpt and screenshots in `evidence/` |
| III — CUDA | Executed on Kaggle T4; matching output and overlapping transfers | `gpu/final_run1/`–`gpu/final_run3/`, compiler output, profiler reports and screenshots |
| IV — Cloud vs Edge | Implementation available; actual laptop/cloud/transfer timings not supplied | `cloud_edge/edge_program.py`, `cloud_edge/timing_notes.md` |
| V — MapReduce | Mapper/reducer locally verified; actual 1/2-worker Spark timing and UI evidence not supplied | `mapreduce/spark_job.py`, `mapper.py`, `reducer.py`, reference path counts |

### Evidence provenance

- The CPU CSV files and JSON summaries are reconstructed from the student's three pasted terminal benchmark outputs. `results.csv` retains the exact third-run CSV text; `results_median.csv` is a derived comparison. The first process run (42.828194 s) is retained.
- The student's election fault JSON is transcribed from their terminal. The uploaded console text includes a partial before-failure log, not the complete raw Windows log. The after-failure screenshot is retained. To supply the original full logs, copy `election/election_log.txt`, `election/before_failure.txt`, and `election/after_failure.txt` from the laptop into `election/`. Do not confuse earlier container reference logs in `evidence/reference_container/` with the student's laptop run.
- The GPU source, JSON metrics, compiler diagnostics, and Nsight files come directly from the student's downloaded Kaggle ZIP. The `run1`–`run3` folders are the original optimization; `final_run1`–`final_run3` are the revised separable shared-memory kernel. Async kernel time sums four stream event intervals and is not an end-to-end comparison. The observed overlap is supported by the profiler trace. Source is preserved as tested for the fixed 4096x4096 input.
- Cloud `reference_metrics.json` is a container reference only. Spark `reference_top20.txt` is a local correctness reference only. Neither is a substitute for the required external tests. No cloud/Spark benchmark results are fabricated in the code package.
- `report/` contains the previously prepared PDF, with illustrative cloud/Spark timing examples marked as such.

## Results highlights

Four-process median: 1.620636 s; one-process median: 3.233039 s. Leader failover: 4.953 s. Final GPU medians: naive 2.50432 ms, optimized 1.64659 ms, asynchronous reported kernel time 1.83344 ms; asynchronous total 2.45350 ms. All three GPU output files have matching SHA-256 hashes.
