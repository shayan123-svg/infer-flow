//! Unicode NFC normalization and bounded canonical JSON serialization.

use serde_json::{Map, Value};
use unicode_normalization::UnicodeNormalization;

pub const MAX_INPUT_BYTES: usize = 10 * 1024 * 1024;
pub const MAX_JSON_DEPTH: usize = 64;

/// Apply deterministic Unicode NFC normalization without stripping meaningful whitespace.
pub fn normalize_text(text: &str) -> Result<String, String> {
    if text.len() > MAX_INPUT_BYTES {
        return Err(format!(
            "input length {} exceeds maximum allowed {} bytes",
            text.len(),
            MAX_INPUT_BYTES
        ));
    }
    Ok(text.nfc().collect())
}

/// Recursively NFC-normalize string values and sort all JSON object keys lexicographically.
pub fn canonicalize_value(value: Value, depth: usize) -> Result<Value, String> {
    if depth > MAX_JSON_DEPTH {
        return Err(format!(
            "JSON nesting depth exceeds maximum allowed {MAX_JSON_DEPTH}"
        ));
    }
    match value {
        Value::String(s) => Ok(Value::String(s.nfc().collect())),
        Value::Array(items) => {
            let mut out = Vec::with_capacity(items.len());
            for item in items {
                out.push(canonicalize_value(item, depth + 1)?);
            }
            Ok(Value::Array(out))
        }
        Value::Object(map) => {
            let mut entries: Vec<(String, Value)> = map.into_iter().collect();
            // Match Python `sorted(keys, key=str)`: UTF-8 byte order equals Unicode code point order.
            entries.sort_unstable_by(|a, b| a.0.cmp(&b.0));
            let mut out = Map::with_capacity(entries.len());
            for (k, v) in entries {
                out.insert(k, canonicalize_value(v, depth + 1)?);
            }
            Ok(Value::Object(out))
        }
        other => Ok(other),
    }
}

/// Parse, bound-check, canonically sort/normalize, and compactly serialize JSON.
pub fn canonicalize_json(json_str: &str) -> Result<String, String> {
    if json_str.len() > MAX_INPUT_BYTES {
        return Err(format!(
            "JSON payload size {} exceeds maximum allowed {} bytes",
            json_str.len(),
            MAX_INPUT_BYTES
        ));
    }
    let parsed: Value =
        serde_json::from_str(json_str).map_err(|err| format!("invalid JSON payload: {err}"))?;
    let canonical = canonicalize_value(parsed, 0)?;
    serde_json::to_string(&canonical).map_err(|err| format!("failed to serialize JSON: {err}"))
}
