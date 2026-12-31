//! Deterministic SHA-256 cache fingerprinting over canonical JSON.

use sha2::{Digest, Sha256};

use crate::normalizer::canonicalize_json;

/// Format a 32-byte digest as lowercase hex without pulling an extra crate.
pub fn to_hex_lower(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for &b in bytes {
        out.push(HEX[(b >> 4) as usize] as char);
        out.push(HEX[(b & 0x0f) as usize] as char);
    }
    out
}

/// Canonicalize a JSON request payload and return its lowercase hex SHA-256 digest.
pub fn sha256_canonical_json(json_str: &str) -> Result<String, String> {
    let canonical = canonicalize_json(json_str)?;
    let mut hasher = Sha256::new();
    hasher.update(canonical.as_bytes());
    let digest = hasher.finalize();
    Ok(to_hex_lower(&digest))
}

/// Construct a tenant-namespaced Redis exact-cache key.
pub fn build_redis_cache_key(
    organization_id: &str,
    namespace_version: &str,
    fingerprint: &str,
) -> Result<String, String> {
    if organization_id.is_empty() || namespace_version.is_empty() || fingerprint.is_empty() {
        return Err("organization_id, namespace_version, and fingerprint must be non-empty".into());
    }
    if organization_id.contains(':') || namespace_version.contains(':') {
        return Err("organization_id and namespace_version must not contain ':'".into());
    }
    Ok(format!(
        "cache:exact:{organization_id}:{namespace_version}:{fingerprint}"
    ))
}
