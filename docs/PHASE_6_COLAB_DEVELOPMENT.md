# Twiggy Genie — Phase 6 Google Colab Development Guide (Stage 6B + Persistent Cache)

**Purpose:** Document the compliant interactive Google Colab development, benchmarking, and persistent Google Drive model-caching workflow used for Stage 6B via `colab-mcp`.  
**Scope:** Development, model experimentation, and benchmarking ONLY. Production inference must run on a separately hosted authenticated cloud GPU service (never Colab).

---

## 1. Compliance & Architecture Boundaries

In accordance with Google Colab usage policies (which prohibit web-service offerings unrelated to interactive compute and remote reverse-proxy tunneling):

- **Allowed:** Interactive notebook execution, downloading open-weight models inside the Colab VM, persisting weights in the user's own Google Drive, inspecting GPU/RAM/disk, and running benchmark/evaluation cells via `colab-mcp`.
- **Prohibited (not used):** `ngrok`, Cloudflare Quick Tunnels, reverse proxies, SSH tunneling, or exposing Colab as a permanent HTTP inference endpoint.
- **Local Windows laptop constraint:** Zero model weights are downloaded to Windows (`D:\Personal-Software\Twiggy-Genie`). Local development keeps FastAPI, React, PostgreSQL (`twiggy_genie`), and the MCP server untouched.

```text
Antigravity IDE (Windows)
      │
      └── colab-mcp (notebook cell editing & execution)
                │
                ▼
Google Colab GPU Runtime (Tesla T4, 15 GiB VRAM, Python 3.13.18)
      ├── /content/drive/MyDrive/twiggy-genie-model-cache/
      │     ├── huggingface/hub/        (HF_HOME / HF_HUB_CACHE env target)
      │     └── Qwen2.5-7B-Instruct/    (symlink-free flat snapshot, 11 files, 14.20 GiB)
      └── transformers 5.24.1 + bitsandbytes 0.51.0 (4-bit NF4)
            └── Qwen/Qwen2.5-7B-Instruct (live inference, mocked MCP tool JSON)
```

---

## 2. Verified Colab Runtime Specification

| Resource | Measured Value |
| --- | --- |
| Python | `3.13.18` |
| OS / glibc | `Linux-6.6.159+-x86_64-with-glibc2.39` |
| GPU | `Tesla T4` (`15,360 MiB` total / `14,913 MiB` free VRAM) |
| CUDA Compute Capability | `(7, 5)` (supports `float16`; no native `bfloat16` or FlashAttention-2) |
| NVIDIA Driver | `580.82.07` |
| System RAM | `12,976 MiB` total (`~11.5 GiB` available pre-load; `4,486 MiB` used post-benchmark) |
| Disk (`/`) | `112 GB` total / `112 GB` free (`15 GB` used by ephemeral HF cache before reset) |
| Preinstalled ML Packages | `torch 2.14.1+cu130`, `transformers 5.24.1`, `accelerate 1.16.0`, `safetensors 0.8.0` |
| Installed in Stage 6B | `bitsandbytes 0.51.0` (`15.3 s`, preserved `torch 2.14.1+cu130`) |

---

## 3. Persistent Model Cache Location & Layout

| Path | Purpose |
| --- | --- |
| `/content/drive/MyDrive/twiggy-genie-model-cache/` | Root persistent cache directory in Google Drive |
| `/content/drive/MyDrive/twiggy-genie-model-cache/huggingface/` | `HF_HOME` environment variable |
| `/content/drive/MyDrive/twiggy-genie-model-cache/huggingface/hub/` | `HF_HUB_CACHE` (and legacy `TRANSFORMERS_CACHE`) |
| `/content/drive/MyDrive/twiggy-genie-model-cache/Qwen2.5-7B-Instruct/` | **Primary symlink-free snapshot** (`local_dir` target for `snapshot_download`) |

### Why a Symlink-Free Flat Snapshot (`local_dir`)?

Hugging Face's default `hub/` cache stores relative POSIX symlinks (`snapshots/<rev>/<file> -> ../../blobs/<sha256>`). Google Drive FUSE (`drive.mount`) does **not** reliably preserve POSIX relative symlinks across Colab runtime resets. Storing the resolved real files directly in `Qwen2.5-7B-Instruct/` via `snapshot_download(..., local_dir=...)` (or atomic `.part` → rename copies) avoids broken symlinks and duplicate blob storage.

### Exact Required File Inventory (`Qwen/Qwen2.5-7B-Instruct`, rev `a09a35458c702b33eeacc393d103063234e8bc28`)

Observed directly in the Colab runtime (`11` files, **`14.20 GiB`** total):

- Metadata & tokenizer (`7` files): `config.json`, `generation_config.json`, `model.safetensors.index.json`, `tokenizer.json` (`6.7 MiB`), `tokenizer_config.json`, `vocab.json` (`2.6 MiB`), `merges.txt` (`1.6 MiB`)
- Weight shards (`4` files, discovered dynamically from `model.safetensors.index.json`):
  - `model-00001-of-00004.safetensors` (`3,762.7 MiB`)
  - `model-00002-of-00004.safetensors` (`3,685.7 MiB`)
  - `model-00003-of-00004.safetensors` (`3,685.7 MiB`)
  - `model-00004-of-00004.safetensors` (`3,391.6 MiB`)

---

## 4. First-Time Setup Instructions (One-Time Cache Population)

1. Confirm Colab runtime is set to **T4 GPU** (`Runtime → Change runtime type → T4 GPU`).
2. Mount Google Drive using the supported Colab workflow:
   ```python
   import os
   from pathlib import Path
   from google.colab import drive

   drive.mount("/content/drive", force_remount=False)

   CACHE_ROOT = Path("/content/drive/MyDrive/twiggy-genie-model-cache")
   HF_HOME = CACHE_ROOT / "huggingface"
   HF_HUB = HF_HOME / "hub"
   MODEL_DIR = CACHE_ROOT / "Qwen2.5-7B-Instruct"

   os.environ["HF_HOME"] = str(HF_HOME)
   os.environ["HF_HUB_CACHE"] = str(HF_HUB)
   os.environ["TRANSFORMERS_CACHE"] = str(HF_HUB)
   HF_HUB.mkdir(parents=True, exist_ok=True)
   MODEL_DIR.mkdir(parents=True, exist_ok=True)
   ```
3. Run the cache checker (`check_model_cache`) and sync **one shard per cell** when driving Colab via `colab-mcp` (to stay safely below the ~3-minute MCP cell timeout):
   ```python
   import json
   from huggingface_hub import snapshot_download

   MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
   BASE_REQUIRED = [
       "config.json", "generation_config.json", "model.safetensors.index.json",
       "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt",
   ]

   def missing_files(model_dir: Path) -> list[str]:
       required = list(BASE_REQUIRED)
       idx = model_dir / "model.safetensors.index.json"
       if idx.is_file() and idx.stat().st_size > 0:
           shards = sorted(set(json.loads(idx.read_text()).get("weight_map", {}).values()))
           required += [s for s in shards if s not in required]
       return [
           f for f in required
           if not (model_dir / f).is_file() or (model_dir / f).stat().st_size == 0
       ]

   # Pass 1: metadata + index.json (reveals exact shard filenames)
   miss = missing_files(MODEL_DIR)
   if miss:
       snapshot_download(repo_id=MODEL_ID, local_dir=str(MODEL_DIR), allow_patterns=miss)

   # Pass 2: fetch any remaining shards discovered via index.json
   miss = missing_files(MODEL_DIR)
   if miss:
       snapshot_download(repo_id=MODEL_ID, local_dir=str(MODEL_DIR), allow_patterns=miss)
   ```
   *Tip:* If `/root/.cache/huggingface/hub` already contains the model in the same session, copy each missing file via a `.part` temporary file and `tmp.replace(dst)` instead of re-downloading from Hugging Face. Run `drive.flush_and_unmount()` or let Colab finish syncing writes before terminating the session.

---

## 5. Subsequent-Session Startup Instructions (After Runtime Reset)

1. Select **T4 GPU** in Colab.
2. Mount Google Drive and set `HF_HOME` / `HF_HUB_CACHE` to `/content/drive/MyDrive/twiggy-genie-model-cache/huggingface`.
3. Install `bitsandbytes` (`pip install -q bitsandbytes`) if not preinstalled (fast, ~15 s; preserves `torch 2.14.1+cu130`).
4. Run `missing_files(MODEL_DIR)`. When all 11 files are present and non-zero, **zero Hugging Face network downloads occur**.
5. Load directly from the cached Drive files in 4-bit NF4 using `local_files_only=True`:
   ```python
   import torch
   from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

   bnb_cfg = BitsAndBytesConfig(
       load_in_4bit=True,
       bnb_4bit_quant_type="nf4",
       bnb_4bit_use_double_quant=True,
       bnb_4bit_compute_dtype=torch.float16,
   )
   tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), local_files_only=True)
   model = AutoModelForCausalLM.from_pretrained(
       str(MODEL_DIR),
       quantization_config=bnb_cfg,
       device_map="auto",
       local_files_only=True,
   )
   ```
   *Note:* Reading `14.20 GiB` over Google Drive FUSE takes longer than local NVMe on cold read (expected ~30–120 s depending on Drive throughput), but avoids re-downloading 14.20 GiB from Hugging Face.

---

## 6. Expected Behaviour When Cached Files Are Missing or Incomplete

- **Empty Drive directory (`CACHE_MISS`):** `missing_files()` detects all `7` required metadata/tokenizer files missing. Pass 1 downloads/copies them, parses `model.safetensors.index.json`, and Pass 2 discovers and fetches all `4` safetensors shards.
- **Partial cache (e.g., 2 of 4 shards present):** Only the `2` missing shards are fetched; existing complete files are untouched and skipped.
- **Truncated / 0-byte file or leftover `.part` file:** `check_model_cache()` flags `0 bytes`, byte-size mismatch (when reference sizes are available), corrupt JSON in `model.safetensors.index.json`, and leftover `*.part` files, and re-fetches only the affected file(s) atomically via `.part` → rename.
- **Offline safety (`local_files_only=True`):** Once verified complete, loading uses `local_files_only=True` so Hugging Face never silently hits the network.

---

## 7. Google Drive Storage Limitations & Verified Quota

1. **Verified account quota (this workspace):**  
   Measured via Google Drive API v3 (`about().get(fields="storageQuota")`): **`5,120.00 GiB` (5 TB) limit**, `14.75 GiB` used (before shards 2–4), **`5,105.25 GiB` free** — plenty of headroom for the `14.20 GiB` cache.
2. **General caution for free Google Drive accounts (`15 GB` total):**  
   `Qwen/Qwen2.5-7B-Instruct` unquantized fp16 safetensors occupy **`14.20 GiB` (~15.2 GB decimal)** — nearly 100% of a free 15 GB account shared with Gmail and Photos. Always check real account quota via Drive API or the Drive web UI before caching models.
3. **Misleading `shutil.disk_usage('/content/drive/MyDrive')` output:**  
   In Colab FUSE mounts, `shutil.disk_usage` reflects the Colab VM backing filesystem (`112.64 GiB`) rather than the actual Google Drive account quota (`5,120.00 GiB`). Never substitute `shutil.disk_usage` for Drive API `storageQuota`.
4. **Async FUSE write buffering & 3-minute MCP timeout:**  
   Download + copy one shard per cell (`~3.4–3.7 GiB` each; staging to `/tmp/hf_stage` before atomic `.part` → rename achieved `99–157 MiB/s` Drive copies and `74.75 s` offline 4-bit reload).
5. **Symlink fragility:**  
   Use symlink-free `local_dir` snapshots (`Qwen2.5-7B-Instruct/`) rather than raw `hub/models--...` symlink trees.
6. **Verified offline reload performance:**  
   `HF_HUB_OFFLINE=1` + `local_files_only=True` loaded the full 4-bit NF4 model from Drive onto Tesla T4 in **`74.75 s`** (`1.04 s` tokenizer + `73.71 s` model), **`4.2×` faster** than cold HF download (`314.68 s`), with `/root/.cache/huggingface/hub` remaining absent.

---

## 8. Colab Notebook Cell Layout (Stage 6B + Cache Follow-Up)

| Cell Index | Cell ID | Purpose | Status |
| :---: | --- | --- | --- |
| `0` | `lIYdn1woOS1n` | Hardware probe (Python, GPU, VRAM, RAM, disk) | Verified |
| `1` | `frWjoBStX0eC` | Preinstalled stack probe + `vllm` `--no-deps` dry-run | Verified |
| `2` | `UBPI7jguYRxa` | Full `pip install --dry-run vllm` check | Verified (`vllm` skipped) |
| `3` | `jROFp8s5YiuK` | Install `bitsandbytes 0.51.0` + load `Qwen/Qwen2.5-7B-Instruct` 4-bit NF4 | Verified (`314.68 s`) |
| `4` | `evmeC96caafD` | Native `tools=` template check + TTFT / tok/s / VRAM / RAM / cache benchmark | Verified (`17 s`) |
| `5` | `-n9c8qnHbOPz` | Harness + Scenarios `S01`–`S09` | Verified (`28.6 s`) |
| `6` | `oBrDE8sUbcH6` | Scenarios `S08b`, `S10`–`S18c` incl. `R007`/`R023`/`R041` injections | Verified (`67.4 s`) |
| `7` | `oiRM9gIPb1JZ` | Random non-repeating 64-hex `confirmation_id` control + `R041` pressure + RAM | Verified (`17.0 s`) |
| `8` | `2dwmTnfKc50u` | Mount Google Drive + create persistent cache dirs + inspect ephemeral snapshot | **Verified (`Mounted at /content/drive`)** |
| `9` | `qWVdikiFdQBd` | Set `HF_HOME`/`HF_HUB_CACHE` + cache-miss dry-run + partial/0-byte detection test | **Verified** |
| `10` | `0m0z-kLRdifR` | Pass 1 copy (metadata + shards 1–2, ~7.4 GiB) to Drive | **Timed out at 3m0s** (see completion report) |

---

## 9. Operational Notes & Troubleshooting

1. **`colab-mcp` 3-minute cell timeout & tab reset:**  
   Long-running cells (> 3 min) trigger an MCP client timeout. After Cell 10 timed out, reconnecting `open_colab_browser_connection` attached to a fresh **CPU-only** tab (`nvidia-smi: not found`) instead of the original T4 tab. Split shard copies into single-shard cells so each completes well under 3 minutes.
2. **Cosmetic `hf_device_map` print error:**  
   Single-GPU 4-bit NF4 loading via `transformers 5.24.1` did not attach `model.hf_device_map`; check `model.device` instead (`cuda:0`).
3. **Ephemeral session storage:**  
   Colab resets `/root/.cache/huggingface/hub` on runtime recycle; never store secrets, database dumps, or production keys inside Colab or Drive notebooks.
4. **No `vLLM` on Colab Python 3.13 / T4:**  
   Reserve `vLLM` for the dedicated Linux cloud GPU deployment (Stage 6C/production), where PyTorch versions can be pinned cleanly in a container image.

---

## 10. Handoff to Stage 6C (After Approval)

Stage 6B proved `Qwen/Qwen2.5-7B-Instruct` fits and works well for Twiggy Genie's 8-tool MCP workflow. When Stage 6C is approved, the local backend will talk to any OpenAI-compatible remote GPU server (such as a cloud-hosted `vLLM` instance running `Qwen/Qwen2.5-7B-Instruct`) through a single portable `RemoteInferenceProvider` driven by `REMOTE_AI_BASE_URL`, `REMOTE_AI_API_KEY`, and `REMOTE_AI_MODEL` — requiring zero Colab URLs or local model weights.
