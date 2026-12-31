//! InferFlow native Rust extension (PyO3) with zero unsafe code.

#![forbid(unsafe_code)]

pub mod aggregator;
pub mod cache_key;
pub mod dedup;
pub mod embedding;
pub mod normalizer;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// Normalize input text using deterministic Unicode NFC normalization.
#[pyfunction]
fn normalize_text(text: &str) -> PyResult<String> {
    normalizer::normalize_text(text).map_err(PyValueError::new_err)
}

/// Canonicalize a JSON string (sorted object keys, NFC string values, compact output).
#[pyfunction]
fn canonicalize_json(json_str: &str) -> PyResult<String> {
    normalizer::canonicalize_json(json_str).map_err(PyValueError::new_err)
}

/// Canonicalize JSON and return its lowercase SHA-256 hex digest.
#[pyfunction]
fn sha256_canonical_json(json_str: &str) -> PyResult<String> {
    cache_key::sha256_canonical_json(json_str).map_err(PyValueError::new_err)
}

/// Build a tenant-namespaced Redis exact-cache key.
#[pyfunction]
fn build_redis_cache_key(
    organization_id: &str,
    namespace_version: &str,
    fingerprint: &str,
) -> PyResult<String> {
    cache_key::build_redis_cache_key(organization_id, namespace_version, fingerprint)
        .map_err(PyValueError::new_err)
}

/// Compute deterministic L2-normalized local character n-gram hash embedding.
#[pyfunction]
#[pyo3(signature = (text, dim = 64))]
fn compute_local_embedding(text: &str, dim: usize) -> PyResult<Vec<f64>> {
    embedding::compute_local_embedding(text, dim).map_err(PyValueError::new_err)
}

/// Fixed-capacity FIFO event deduplicator exposed to Python.
#[pyclass(name = "BoundedEventDedup")]
struct PyBoundedEventDedup {
    inner: dedup::BoundedEventDedup,
}

#[pymethods]
impl PyBoundedEventDedup {
    #[new]
    fn new(capacity: usize) -> PyResult<Self> {
        let inner = dedup::BoundedEventDedup::new(capacity).map_err(PyValueError::new_err)?;
        Ok(Self { inner })
    }

    fn check_and_insert(&mut self, key: &str) -> PyResult<bool> {
        self.inner
            .check_and_insert(key)
            .map_err(PyValueError::new_err)
    }

    fn contains(&self, key: &str) -> bool {
        self.inner.contains(key)
    }

    fn __len__(&self) -> usize {
        self.inner.len()
    }

    fn clear(&mut self) {
        self.inner.clear();
    }
}

/// Bounded sliding-window latency aggregator exposed to Python.
#[pyclass(name = "LatencyAggregator")]
struct PyLatencyAggregator {
    inner: aggregator::LatencyAggregator,
}

#[pymethods]
impl PyLatencyAggregator {
    #[new]
    #[pyo3(signature = (capacity = 100))]
    fn new(capacity: usize) -> PyResult<Self> {
        let inner = aggregator::LatencyAggregator::new(capacity).map_err(PyValueError::new_err)?;
        Ok(Self { inner })
    }

    fn record(&mut self, latency_ms: f64) -> PyResult<()> {
        self.inner.record(latency_ms).map_err(PyValueError::new_err)
    }

    fn record_batch(&mut self, values: Vec<f64>) -> PyResult<()> {
        self.inner
            .record_batch(&values)
            .map_err(PyValueError::new_err)
    }

    fn summary(&self) -> (usize, Option<f64>, Option<f64>, Option<f64>, Option<f64>) {
        self.inner.summary()
    }

    fn __len__(&self) -> usize {
        self.inner.len()
    }

    fn clear(&mut self) {
        self.inner.clear();
    }
}

#[pymodule]
fn inferflow_rust_engine(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(normalize_text, m)?)?;
    m.add_function(wrap_pyfunction!(canonicalize_json, m)?)?;
    m.add_function(wrap_pyfunction!(sha256_canonical_json, m)?)?;
    m.add_function(wrap_pyfunction!(build_redis_cache_key, m)?)?;
    m.add_function(wrap_pyfunction!(compute_local_embedding, m)?)?;
    m.add_class::<PyBoundedEventDedup>()?;
    m.add_class::<PyLatencyAggregator>()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::aggregator::LatencyAggregator;
    use super::cache_key::{build_redis_cache_key, sha256_canonical_json};
    use super::dedup::BoundedEventDedup;
    use super::embedding::compute_local_embedding;
    use super::normalizer::{canonicalize_json, normalize_text};

    #[test]
    fn test_nfc_normalization_and_canonical_hash() {
        let decomposed = "cafe\u{0301}";
        let composed = "caf\u{00e9}";
        assert_eq!(normalize_text(decomposed).unwrap(), composed);

        let j1 = format!(r#"{{"b":2,"a":{{"text":"{decomposed}"}}}}"#);
        let j2 = format!(r#"{{"a":{{"text":"{composed}"}},"b":2}}"#);
        assert_eq!(
            canonicalize_json(&j1).unwrap(),
            canonicalize_json(&j2).unwrap()
        );
        assert_eq!(
            sha256_canonical_json(&j1).unwrap(),
            sha256_canonical_json(&j2).unwrap()
        );
    }

    #[test]
    fn test_deep_and_malformed_json_rejected() {
        assert!(canonicalize_json("{bad").is_err());
        let deep = "[".repeat(80) + &"]".repeat(80);
        assert!(canonicalize_json(&deep).is_err());
    }

    #[test]
    fn test_cache_key_validation() {
        let key = build_redis_cache_key("org-1", "v1", "abcd").unwrap();
        assert_eq!(key, "cache:exact:org-1:v1:abcd");
        assert!(build_redis_cache_key("org:1", "v1", "abcd").is_err());
    }

    #[test]
    fn test_bounded_dedup_fifo_eviction() {
        let mut d = BoundedEventDedup::new(2).unwrap();
        assert!(d.check_and_insert("a").unwrap());
        assert!(!d.check_and_insert("a").unwrap());
        assert!(d.check_and_insert("b").unwrap());
        assert!(d.check_and_insert("c").unwrap());
        assert!(!d.contains("a"));
        assert!(d.contains("b"));
        assert!(d.contains("c"));
        assert!(d.check_and_insert("").is_err());
    }

    #[test]
    fn test_latency_aggregator_and_validation() {
        let mut agg = LatencyAggregator::new(4).unwrap();
        assert_eq!(agg.summary(), (0, None, None, None, None));
        agg.record_batch(&[10.0, 20.0, 30.0, 40.0]).unwrap();
        let (count, mean, p50, p95, p99) = agg.summary();
        assert_eq!(count, 4);
        assert_eq!(mean, Some(25.0));
        assert_eq!(p50, Some(20.0));
        assert_eq!(p95, Some(40.0));
        assert_eq!(p99, Some(40.0));
        assert!(agg.record(-1.0).is_err());
        assert!(agg.record(f64::NAN).is_err());
    }

    #[test]
    fn test_embedding_empty_and_unicode() {
        let empty = compute_local_embedding("   ", 64).unwrap();
        assert_eq!(empty.len(), 64);
        assert!(empty.iter().all(|&x| x == 0.0));
        let v1 = compute_local_embedding("Explain  distributed consensus", 64).unwrap();
        let v2 = compute_local_embedding("explain distributed consensus", 64).unwrap();
        assert_eq!(v1, v2);
        assert!(compute_local_embedding("hi", 0).is_err());
    }
}
