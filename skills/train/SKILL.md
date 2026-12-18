---
name: train-speed-opt
description: Universal pre-train warmup benchmarking and full-chain training/validation/evaluation speed optimization skill. Covers storage/cache selection, CPU data-loading & decoding saturation, GPU batch/precision/kernel-fusion tuning, DDP communication alignment, ETA estimation, and eval-to-train throughput parity. Activate before launching any medium/long training job or whenever training/validation/evaluation feels slower than hardware limits.
---

# Train Speed Optimization (`train`)

A disciplined, hardware-first 5-stage workflow to eliminate hidden bottlenecks **before** committing hours of GPU compute to a training or evaluation run.

> **Core Principle**: Measure before launching. Saturate **Storage & CPU decoding** first, then saturate **GPU VRAM & SM utilization**, then align **Val / Eval** throughput to match or exceed **Train**.

For copy-paste benchmark templates, bottleneck diagnosis tables, and sign-off checklists, see [references/benchmark-checklist.md](references/benchmark-checklist.md).

---

## When to Trigger

Activate this skill whenever:
- Starting a new training pipeline, new modality (e.g., LiDAR, multi-cam video, audio), or long multi-GPU run.
- Training GPU utilization is `< 85%`, `data_time` is visible, or VRAM is under-utilized (`< 70%`).
- Validation or evaluation is noticeably slower than training (it should be **1.5x–3.0x faster** than training).
- Estimating realistic training wall-clock time (ETA) and optimal batch size / GPU count.

---

## 5-Stage Full-Chain Optimization Workflow

### Stage 0 — Storage Format, Pre-Transcode vs Online Decode, and Page Cache

1. **Quantitatively decide Pre-Transcode vs Online Decode**:
   - Time 1 raw sample decode on CPU.
   - **Pre-transcode offline** if any of the following hold:
     - Raw decode `> 50 ms/sample` (e.g., compressed sensor `.dat`, heavy video/point-cloud codecs).
     - Native decoder SDK has Python ABI mismatch or occasional C++ `SIGABRT` crash risks on corrupted samples.
     - Dataset will be reused across `>= 2` epochs or multiple experiments.
   - When pre-transcoding: use a persistent multi-process pool (no per-sample `subprocess` cold-starts), stream network objects in RAM, isolate native crashes with auto-respawning workers, and write atomically (`NamedTemporaryFile` + `replace`) for resumability.
2. **Choose random-access, zero-decompression cache formats**:
   - Prefer **uncompressed `np.savez` (`ZIP_STORED`)** over `np.savez_compressed` when training slices a subset of frames per clip (often ~2x faster write and **5x+ faster DataLoader read**).
   - For `> 100k` small files on distributed filesystems, pack into **LMDB / WebDataset `.tar` / Parquet / byte-offset index** to avoid metadata bottlenecks.
3. **Verify OS Page Cache warmup**:
   - Benchmark cold disk read vs warm OS page-cache read. On high-RAM nodes, epoch 1 naturally warms the page cache (typically 5–8x faster from epoch 2) without duplicating data in per-worker Python caches.

### Stage 1 — Data Reading & CPU Decoding Saturation (Model-Free)

1. Benchmark the DataLoader **without** the model over 100–200 samples (ignoring the first 10 cold samples).
2. Sweep `num_workers` (`2, 4, 8, 12, 16`) and pick the **throughput knee** (too many workers on shared FS causes lock/context-switch degradation).
3. Standard DataLoader flags:
   - `persistent_workers=True`, `pin_memory=True`, `prefetch_factor=2~4`, `.to(device, non_blocking=True)`.
4. **Target**: `data_time / step_time < 10%` and DataLoader throughput `>= 1.5x` peak GPU consumption rate.

### Stage 2 — Model Forward/Backward & GPU Utilization Saturation

1. **Zero-accuracy-loss speedups (preserve exact model architecture & math)**:
   - Use `bf16-mixed` precision (preferred over FP16; avoids GradScaler overhead).
   - Explicitly wrap frozen heavy backbones (vision/LiDAR/text) in `@torch.no_grad()` + `torch.amp.autocast("cuda", dtype=torch.bfloat16)` while keeping sensitive geometry/voxelization ops in FP32.
   - Keep frozen submodules strictly in `.eval()` even when `model.train()` is called.
   - Fuse tiny sequential Python loops over frames/views/chunks (e.g., increase `frame_chunk_size` from `2` to `18/36`) to eliminate kernel launch overhead and saturate Tensor Cores.
   - Enable TF32 (`allow_tf32=True`), `optimizer.zero_grad(set_to_none=True)`, and FlashAttention / SDPA.
2. **Batch Size & Hyperparameter Sweep**:
   - Sweep `per_gpu_bs` upward until **Peak VRAM = 75%–88%** and **GPU Util >= 85%**.
   - Prefer larger `per_gpu_bs` with smaller `accumulate_grad_batches` when holding global batch size fixed; scale LR/warmup cleanly when effective batch size changes.

### Stage 3 — Full-Chain Warmup Benchmark & Realistic ETA

1. Run **3 warmup steps + 10 timed steps** on the real training entrypoint (`--max_steps 15`, validation disabled).
2. Log and inspect: `step_time_s`, `data_wait_s`, `samples/s`, `peak_vram_gb`, `gpu_util%`, loss sanity, and modality match rate.
3. For DDP:
   - Verify `find_unused_parameters=False` (when all trainable params receive grads) and `gradient_as_bucket_view=True`.
   - Verify NCCL transport matches cluster topology (single-node vs RDMA/IB).
4. Compute realistic ETA before launching:
   - `ETA_hours = (max_steps * step_time_s) / 3600 + num_vals * val_hours`
   - Extrapolate multi-GPU scaling using `0.85–0.92` efficiency (not naive 1.0x linear).

### Stage 4 — Validation & Evaluation Pipeline Alignment with Training

Validation and evaluation have **no backward pass and no gradient AllReduce**, so throughput **must** be `>= 1.0–2.0x` training throughput. Never ship an eval loop with:
- `eval_batch_size == 1` (raise to `>= 1.5–2.0x train_batch_size`)
- `num_workers == 0/1` (align with training's multi-worker async DataLoader)
- Missing `torch.inference_mode()` or FP32 fallback (enable `bf16` autocast)
- Single-GPU serial evaluation on large test sets (shard evenly across `K` GPUs and merge)
- Repeatedly recomputing identical frozen backbone features across multiple heads/checkpoints (cache frozen features once on fast storage)

---

## Non-Negotiable Rules

- Never start a multi-hour training run without a measured 10-step steady-state benchmark and written ETA.
- Never silently change model architecture or math semantics when doing speed optimization unless explicitly requested—verify unit tests and output parity first.
- Always report both **before** and **after** numbers (`ms/sample`, `step/s`, `peak VRAM`, `GPU Util%`, `ETA`).
