# HPC Local Parallel Processing Architecture

```mermaid
flowchart LR
    REQ["Batch Workload (N Records)"] --> SEQ["Sequential Engine<br/>(hpc/sequential.py)<br/>Record-by-Record Inference"]
    REQ --> SPLIT["Batch Chunker"]
    SPLIT --> W1["Worker 1 (Spawned Process)"]
    SPLIT --> W2["Worker 2 (Spawned Process)"]
    SPLIT --> WK["Worker K (Spawned Process)"]
    W1 --> MERGE["Result Aggregator + Order Verification"]
    W2 --> MERGE
    WK --> MERGE
    SEQ --> BENCH["Benchmark Comparator (hpc/benchmark.py)<br/>Speedup, Parallel Efficiency %, Throughput"]
    MERGE --> BENCH
```

## Benchmarking Formulas

- **Speedup** = `Sequential Execution Time / Parallel Execution Time`
- **Parallel Efficiency (%)** = `(Speedup / Worker Count) * 100`
- **Throughput (records/sec)** = `Number of Records / Execution Time`

## Honest Scope & Overhead Behavior

This implementation uses Python's `multiprocessing` (`spawn` context on Windows) across local CPU cores to demonstrate data-parallel batch prediction inspired by HPC principles—it does not claim access to a distributed supercomputer cluster. On small record counts, process creation and IPC pickling overhead can make parallel execution slower than sequential execution; parallel speedup becomes evident as batch sizes grow.
