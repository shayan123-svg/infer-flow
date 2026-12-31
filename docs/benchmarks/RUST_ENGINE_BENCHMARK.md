# Rust Performance Engine Benchmark Report

Measured locally on **2026-12-31** comparing the pure-Python reference implementations
in `backend/app/rust_engine/__init__.py` against the release-compiled PyO3 native extension
(`rust/inferflow_engine`, `#![forbid(unsafe_code)]`, `opt-level = 3`, thin LTO).

## Environment

- **CPU:** Intel(R) Core(TM) i7-10610U CPU @ 1.80GHz (4 cores / 8 threads, x86_64)
- **RAM:** 15 GiB
- **OS:** Linux 7.3.10-6-omarchy (`glibc 2.44`)
- **Python:** 3.12.16 (`Clang 23.1.3`)
- **Rust:** `rustc 1.101.0 (4fe83d837 2026-12-22)`
- **PyO3 / maturin:** `pyo3 0.24.2`, `maturin 1.17.3`
- **Peak RSS (benchmark process):** 29.71 MB

## Methodology

- Script: `PYTHONPATH=. uv run python scripts/benchmark_rust_engine.py` (run from `backend/`).
- Includes full Python ↔ Rust FFI boundary conversion and string/vector return copy overhead.
- Each benchmark runs warmup iterations before timing repeated samples with `time.perf_counter_ns()`.

## Results

| Benchmark | Warmup | Iters | Python mean (µs) | Rust mean (µs) | Python p95 (µs) | Rust p95 (µs) | Python ops/s | Rust ops/s | Speedup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `normalize_text_small` | 500 | 5,000 | 5.11 | 1.69 | 9.20 | 2.57 | 172,175.8 | 529,094.8 | **3.03×** |
| `normalize_text_large_12kb` | 50 | 500 | 1,405.17 | 1,150.74 | 2,199.36 | 1,890.57 | 710.1 | 867.2 | 1.22× |
| `sha256_canonical_json_small` | 200 | 2,000 | 92.17 | 29.24 | 156.29 | 46.03 | 10,674.0 | 32,971.3 | **3.15×** |
| `sha256_canonical_json_large_48kb` | 20 | 200 | 6,360.05 | 3,748.66 | 9,508.76 | 4,694.66 | 157.1 | 266.6 | **1.70×** |
| `embedding_64d_small` | 200 | 2,000 | 197.43 | 38.62 | 220.12 | 45.23 | 5,047.8 | 25,581.9 | **5.11×** |
| `embedding_64d_large_12kb` | 10 | 100 | 38,360.51 | 8,068.83 | 53,705.31 | 9,868.60 | 26.1 | 123.9 | **4.75×** |
| `dedup_10k_events_cap_2048` | 5 | 25 | 13,037.01 | 7,331.91 | 16,097.98 | 9,646.14 | 76.7 | 136.3 | 1.78× |
| `latency_aggregator_10k_batch_summary` | 5 | 50 | 3,936.59 | 814.37 | 4,244.76 | 929.57 | 253.9 | 1,226.3 | **4.83×** |

## Honest Keep / Tradeoff Assessment

- **Wired into live backend hot paths:**
  - `sha256_canonical_json` & `normalize_text` (`backend/app/services/cache/canonicalizer.py`): clear 3.0×–3.15× win on typical small requests and 1.70× on 48 KB payloads with exact SHA-256 parity.
  - `compute_local_embedding` (`backend/app/services/cache/semantic_cache.py`): clear 4.75×–5.11× win (drops 12 KB embedding latency from 38.4 ms to 8.1 ms).
- **Retained in `app.rust_engine` (optional utility):**
  - `LatencyAggregator`: 4.83× faster for 10k-sample batch summaries; current in-process `ModelHealthTracker` uses 100-sample windows, so keeping `ModelHealthTracker` simple avoids unnecessary coupling until larger windows are needed.
  - `BoundedEventDedup`: 1.78× faster per-call across 10k events because Python → Rust call overhead dominates single-key lookups; batch insertion would be preferable if event dedup becomes a hot path.
- **Note on `normalize_text_large_12kb`:** CPython's `unicodedata.normalize` is implemented in C, so large-string-only NFC yields a modest 1.22× gain.
- **Graceful fallback:** When the native wheel is absent, `app.rust_engine` falls back seamlessly to the exact pure-Python reference implementations (`ENGINE_BACKEND == "python"`).
