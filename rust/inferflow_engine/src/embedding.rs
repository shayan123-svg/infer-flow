//! Deterministic L2-normalized local character n-gram hash embedding (BLAKE2b-64).
//!
//! Matches `backend/app/services/cache/semantic_cache.py::compute_local_embedding` exactly.

use blake2::digest::consts::U8;
use blake2::{Blake2b, Digest};

use crate::normalizer::MAX_INPUT_BYTES;

pub const MAX_EMBEDDING_DIM: usize = 4096;

type Blake2b64 = Blake2b<U8>;

/// Compute deterministic L2-normalized signed-hash n-gram embedding matching Python reference.
pub fn compute_local_embedding(text: &str, dim: usize) -> Result<Vec<f64>, String> {
    if text.len() > MAX_INPUT_BYTES {
        return Err(format!(
            "input length {} exceeds maximum allowed {} bytes",
            text.len(),
            MAX_INPUT_BYTES
        ));
    }
    if dim == 0 || dim > MAX_EMBEDDING_DIM {
        return Err(format!(
            "embedding dim must be in 1..={MAX_EMBEDDING_DIM}, got {dim}"
        ));
    }

    let mut vector = vec![0.0_f64; dim];
    let lowered = text.to_lowercase();
    let tokens: Vec<&str> = lowered.split_whitespace().collect();
    if tokens.is_empty() {
        return Ok(vector);
    }

    let cleaned = tokens.join(" ");
    let padded = format!(" {cleaned} ");
    let chars: Vec<char> = padded.chars().collect();
    let gram_count = chars.len().saturating_sub(2).max(1);
    let mut utf8_buf = String::with_capacity(16);

    for i in 0..gram_count {
        utf8_buf.clear();
        let end = (i + 3).min(chars.len());
        for &ch in &chars[i..end] {
            utf8_buf.push(ch);
        }
        accumulate_gram(&mut vector, utf8_buf.as_bytes(), dim);
    }
    for token in tokens {
        accumulate_gram(&mut vector, token.as_bytes(), dim);
    }

    let norm_sq: f64 = vector.iter().map(|v| v * v).sum();
    let norm = norm_sq.sqrt();
    if norm <= 1e-12 {
        return Ok(vector);
    }
    for val in &mut vector {
        *val = ((*val / norm) * 100_000_000.0).round_ties_even() / 100_000_000.0;
    }
    Ok(vector)
}

fn accumulate_gram(vector: &mut [f64], bytes: &[u8], dim: usize) {
    let mut hasher = Blake2b64::new();
    hasher.update(bytes);
    let digest = hasher.finalize();
    let mut raw = [0u8; 8];
    raw.copy_from_slice(&digest[..8]);
    let val = u64::from_be_bytes(raw);
    let idx = (val as usize) % dim;
    let sign = if ((val >> 1) & 1) == 0 { 1.0 } else { -1.0 };
    vector[idx] += sign;
}
