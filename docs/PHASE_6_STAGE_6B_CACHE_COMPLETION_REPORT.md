# Twiggy Genie — Phase 6 Stage 6B Follow-Up Completion Report (Persistent Drive Cache)

**Objective:** Persist `Qwen/Qwen2.5-7B-Instruct` (`14.20 GiB`, 11 files) in Google Drive inside Colab so runtime resets do not require re-downloading from Hugging Face.  
**Status:** **COMPLETE & VERIFIED LIVE** on Tesla T4 GPU (`CACHE_HIT` 11/11, all 4 safetensors shards SHA-256 verified, offline `local_files_only=True` 4-bit NF4 load + inference verified with zero HF downloads).  
**Date:** 2026-12-23

---

## 1. Verified Google Drive Account Storage Quota (Drive API v3)

Measured via `google.colab.auth.authenticate_user()` + `drive.about().get(fields="storageQuota")` (**NOT** VM `shutil.disk_usage`):

| Field | Measured Value |
| --- | --- |
| Account Limit | **`5,120.00 GiB`** (`5,497.56 GB` / `5,497,558,138,880` bytes) |
| Usage total (before shards 2–4) | `14.75 GiB` (`15.84 GB` / `15,842,590,290` bytes) |
| Usage in Drive (before shards 2–4) | `13.21 GiB` (`14.18 GB` / `14,182,260,098` bytes) |
| Usage in Trash | `0.00 GiB` |
| **Actual Free Space** (before shards 2–4) | **`5,105.25 GiB`** (`5,481.72 GB`) |
| Fits `14.20 GiB` Qwen2.5-7B-Instruct? | **Yes** (~`5,091 GiB` headroom remaining after full cache) |

---

## 2. Live Cross-Reset Persistence & Incremental Sync Results

On reconnecting to a fresh **Tesla T4** runtime (where `/root/.cache/huggingface/hub` did **not** exist):

- **Already persisted across the reset (`8 / 11` files — NOT recopied):**
  - All `7` metadata/tokenizer files verified exact byte size against HF API (`config.json`, `generation_config.json`, `merges.txt`, `model.safetensors.index.json`, `tokenizer.json`, `tokenizer_config.json`, `vocab.json`).
  - `model-00001-of-00004.safetensors` (`3,945,441,440` bytes) verified **exact LFS SHA-256** (`a1333e6293854747...`).
- **Incomplete temp file detected & removed:**
  - `model-00002-of-00004.safetensors.part` (`1,184,956,416` bytes / `1,130.06 MiB`) from the earlier timeout was deleted without touching any complete file.
- **Remaining `3` missing shards staged, SHA-256 verified, and persisted one at a time:**
  - `model-00002-of-00004.safetensors`: `dl=31.2s`, `copy=37.1s` (`99.3 MiB/s`), `sha256=f5d25a2772cb8251...`
  - `model-00003-of-00004.safetensors`: `dl=30.6s`, `copy=23.5s` (`157.0 MiB/s`), `sha256=8efdec4c1bc12317...`
  - `model-00004-of-00004.safetensors`: `dl=133.2s` (cell hit 3-min MCP timeout while copying; completed cleanly in background and confirmed intact by Cell 9), `sha256=1a72d403cdf0c1ec...`

---

## 3. Full 11-File Cache Verification (`CACHE_HIT`)

Persistent directory: `/content/drive/MyDrive/twiggy-genie-model-cache/Qwen2.5-7B-Instruct/` (symlink-free flat snapshot, HF revision `a09a35458c702b33eeacc393d103063234e8bc28`)

| File | Bytes | Integrity Check |
| --- | ---: | --- |
| `config.json` | `663` | Exact HF size (`sha256` not published by HF LFS for non-LFS file) |
| `generation_config.json` | `243` | Exact HF size (`sha256` n/a) |
| `model.safetensors.index.json` | `27,752` | Exact HF size (`sha256` n/a) |
| `tokenizer.json` | `7,031,645` | Exact HF size (`sha256` n/a) |
| `tokenizer_config.json` | `7,305` | Exact HF size (`sha256` n/a) |
| `vocab.json` | `2,776,833` | Exact HF size (`sha256` n/a) |
| `merges.txt` | `1,671,839` | Exact HF size (`sha256` n/a) |
| `model-00001-of-00004.safetensors` | `3,945,441,440` | Exact HF size + **SHA-256 MATCH** (`a1333e6293854747...`) |
| `model-00002-of-00004.safetensors` | `3,864,726,352` | Exact HF size + **SHA-256 MATCH** (`f5d25a2772cb8251...`) |
| `model-00003-of-00004.safetensors` | `3,864,726,424` | Exact HF size + **SHA-256 MATCH** (`8efdec4c1bc12317...`) |
| `model-00004-of-00004.safetensors` | `3,556,377,672` | Exact HF size + **SHA-256 MATCH** (`1a72d403cdf0c1ec...`) |

- **Result:** **`CACHE_HIT`** — `11 / 11` files, **`15,242,788,168` bytes (`14.20 GiB`)**, `Missing: []`, `Bad: []`, `Leftover .part: []`.

---

## 4. Offline 4-Bit NF4 Load & Inference Test on Tesla T4

Configured `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, and loaded with `local_files_only=True`:

| Metric | Measured Result |
| --- | --- |
| Stack | `torch=2.14.1+cu130`, `bitsandbytes=0.51.0` (`10.0s` install), `cuda=Tesla T4` |
| Ephemeral `/root/.cache/huggingface/hub` before load | **`False`** (absent) |
| Ephemeral `/root/.cache/huggingface/hub` after load | **`False`** (absent — zero HF download!) |
| Tokenizer load time (Drive, offline) | `1.04 s` |
| Model 4-bit NF4 load time (Drive, offline) | `73.71 s` (**`74.75 s` total** vs. `314.68 s` cold HF download — **`4.2×` faster**) |
| Model device | `cuda:0` |
| VRAM allocated / reserved / inference peak | `5,302.3 MiB` / `5,460.0 MiB` / `5,320.3 MiB` |
| Short inference test | `47 → 14` tokens in `2.36 s` (`5.94 tok/s` cold first turn) |
| Model reply | `"I'm ready to help you order vegetarian food in Bengaluru!"` |

---

## 5. Verification Status & Honest Distinctions

| Test | Status | Notes |
| --- | --- | --- |
| Actual Google Drive API quota check | **VERIFIED** | `5,120.00 GiB` limit / `5,105.25 GiB` free |
| Cross-reset persistence of complete files | **VERIFIED** | All 8 previously completed files survived runtime reset intact |
| Truncated `.part` cleanup & partial-sync | **VERIFIED** | Removed 1.13 GiB `.part`; fetched only shards 2–4 |
| All 11 files present, exact size + LFS SHA-256 | **VERIFIED** | `CACHE_HIT` (`15,242,788,168` bytes); non-LFS metadata files have no HF LFS SHA-256, checked by exact byte size |
| Offline `local_files_only=True` 4-bit NF4 T4 load | **VERIFIED** | `74.75 s` total, `HF_HUB_OFFLINE=1`, ephemeral cache remained absent |
| Short inference test from Drive cache | **VERIFIED** | Clean reply on `cuda:0`, zero network downloads |
| Cell 8 (`model-00004`) direct return | **Note** | Cell 8 timed out at 3m0s during Drive copy after `dl=133.2s`; Cell 9 confirmed the finished shard passed exact byte-size + SHA-256 match with zero leftover `.part` files |

---

## 6. Boundaries & Next Step

- **Windows laptop / local repo:** `0` model weights downloaded; Twiggy Genie backend, MCP server, database, auth, `.env`, and Phases 1–5 untouched.
- **Colab policy compliance:** No ngrok tunnels, reverse proxies, public endpoints, or background inference services.
- **No second model downloaded.**
- **Stage 6C has NOT been started.** Stopping here for your review and approval.
