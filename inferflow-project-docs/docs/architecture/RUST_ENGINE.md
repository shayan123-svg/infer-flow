# Rust Performance Engine

## 1. Purpose

Use Rust for measured CPU-bound or memory-sensitive functions where it provides a meaningful end-to-end benefit. Python remains the application/orchestration language.

## 2. Integration

- Rust stable toolchain.
- PyO3 for Python bindings.
- maturin for building/installing the extension.
- Native module imported by backend package.
- No network service boundary in the initial design.

## 3. Candidate functions

Potential modules:
- `normalizer`: canonicalize supported request structures.
- `cache_key`: deterministic hashing of canonical cache input.
- `dedup`: bounded event deduplication.
- `aggregator`: aggregate telemetry counters/histograms.
- `token_estimate`: only if a correct tokenizer implementation is available and licensed; otherwise label as heuristic or use provider tokenizer library.
- `buffer_utils`: efficient byte/string processing.

Do not implement a tokenizer from scratch and call it exact. Tokenization is model-specific.

## 4. Benchmark-first process

For each candidate:
1. Define input distribution and correctness contract.
2. Implement readable Python reference.
3. Add correctness tests.
4. Benchmark Python baseline with warmup and repeated samples.
5. Implement Rust equivalent.
6. Benchmark Rust alone and through Python binding.
7. Measure CPU, peak RSS/allocations and throughput.
8. Include serialization/copy overhead.
9. Keep Rust only if the end-to-end improvement is meaningful and maintainable.

Record hardware, OS, versions, input size, sample count, warmup, methodology and raw results.

## 5. Safety

- Validate all Python inputs at boundary.
- Avoid panics crossing FFI boundary; convert failures to Python exceptions/results.
- Avoid unbounded allocations from untrusted input.
- Handle Unicode and invalid data.
- Keep unsafe Rust out of scope unless justified and reviewed.
- Add property/fuzz tests for parsers/normalizers where practical.

## 6. Acceptance

- Python and Rust outputs match the specified semantics.
- Unit and integration tests cover edge cases.
- Build is reproducible from documented commands.
- Benchmarks include end-to-end Python binding overhead.
- Documentation reports measured results honestly, including cases where Rust is not faster.
