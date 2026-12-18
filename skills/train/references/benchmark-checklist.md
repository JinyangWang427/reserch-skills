# Pre-Train Speed Benchmark & Bottleneck Checklist

## 1. Quick Bottleneck Diagnosis Matrix

| Symptom | Likely Root Cause | Immediate Fix |
|---|---|---|
| `GPU Util` oscillates `0% <-> 95%`, `data_time > 15%` | CPU decoding or shared-FS I/O starvation | Pre-transcode to uncompressed random-access format (`np.savez` / LMDB); tune `num_workers` to throughput knee; enable `persistent_workers` + `pin_memory` |
| `GPU Util < 70%`, `data_time < 5%`, `VRAM < 50%` | Small batch size or Python loop kernel-launch overhead | Increase `per_gpu_bs`; fuse per-frame/per-view loops (e.g., `frame_chunk_size`); enable `bf16` + TF32 |
| `VRAM > 92%` or OOM at higher `bs` | Unnecessary activation storage in frozen branches or FP32 tensors | Wrap frozen backbones in `@torch.no_grad()` + `bf16` autocast; enable activation checkpointing on trainable blocks |
| Multi-GPU scaling `< 0.75x` | DDP communication stall or `find_unused_parameters=True` | Check NCCL env (IB vs TCP/NVLink); set `find_unused_parameters=False`, `gradient_as_bucket_view=True` |
| Eval is slower than Train | `eval_bs=1`, `num_workers=0`, FP32, or single-GPU serial loop | Match Train DataLoader; raise `eval_bs >= 1.5x train_bs`; use `torch.inference_mode()` + `bf16`; shard across `K` GPUs |

---

## 2. Minimal Stage-1 DataLoader Benchmark Template

```python
from concurrent.futures import ThreadPoolExecutor
import time

def bench_io(sample_paths, read_fn):
    # 1. Cold vs Warm OS Page Cache (single worker)
    sub = sample_paths[:50]
    for label in ("Cold FS (1w)", "Warm PageCache (1w)"):
        t0 = time.perf_counter()
        for p in sub:
            read_fn(p)
        dt = time.perf_counter() - t0
        print(f"{label:22s}: {dt/len(sub)*1000:6.2f} ms/sample | {len(sub)/dt:6.1f} samples/s")

    # 2. Multi-worker knee sweep
    sub2 = sample_paths[50:150]
    for nw in (4, 8, 12, 16):
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=nw) as ex:
            list(ex.map(read_fn, sub2))
        dt = time.perf_counter() - t0
        print(f"Cold FS ({nw:2d}w)          : {dt/len(sub2)*1000:6.2f} ms/sample | {len(sub2)/dt:6.1f} samples/s")
```

---

## 3. Minimal Stage-2 GPU Micro-Benchmark Template

```python
import time
import torch

def bench_module(fn, device, warmup=3, iters=10):
    torch.cuda.reset_peak_memory_stats(device)
    for _ in range(warmup):
        fn()
    torch.cuda.synchronize(device)
    t0 = time.perf_counter()
    for _ in range(iters):
        fn()
    torch.cuda.synchronize(device)
    dt = (time.perf_counter() - t0) / iters
    vram_gb = torch.cuda.max_memory_allocated(device) / (1024 ** 3)
    return dt, vram_gb
```

---

## 4. Pre-Launch Sign-Off Table (Fill Before Every Long Run)

| Check | Target | Measured | Pass? |
|---|---|---|---|
| Cache format & cold/warm read | `< 15 ms/sample` | — | [ ] |
| Optimal `num_workers` & `data_time%` | `< 10%` of step time | — | [ ] |
| `per_gpu_bs` & Peak VRAM | `75–88%` VRAM | — | [ ] |
| Steady-state GPU Util | `>= 85%` | — | [ ] |
| 10-step warmup `step/s` & ETA | Within budget | — | [ ] |
| Val/Eval throughput vs Train | `>= 1.0x` Train | — | [ ] |
