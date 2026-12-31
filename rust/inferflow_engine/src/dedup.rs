//! Fixed-capacity FIFO event deduplication preventing unbounded memory growth.

use std::collections::{HashSet, VecDeque};

pub const MAX_DEDUP_CAPACITY: usize = 1_000_000;
pub const MAX_KEY_BYTES: usize = 512;

/// Bounded FIFO deduplicator tracking recently seen string event IDs.
pub struct BoundedEventDedup {
    capacity: usize,
    order: VecDeque<String>,
    seen: HashSet<String>,
}

impl BoundedEventDedup {
    pub fn new(capacity: usize) -> Result<Self, String> {
        if capacity == 0 || capacity > MAX_DEDUP_CAPACITY {
            return Err(format!(
                "capacity must be in 1..={MAX_DEDUP_CAPACITY}, got {capacity}"
            ));
        }
        Ok(Self {
            capacity,
            order: VecDeque::with_capacity(capacity.min(1024)),
            seen: HashSet::with_capacity(capacity.min(1024)),
        })
    }

    /// Return `true` if `key` is new (and inserted), or `false` if already present.
    pub fn check_and_insert(&mut self, key: &str) -> Result<bool, String> {
        if key.is_empty() || key.len() > MAX_KEY_BYTES {
            return Err(format!(
                "event key length must be in 1..={MAX_KEY_BYTES} bytes"
            ));
        }
        if self.seen.contains(key) {
            return Ok(false);
        }
        if self.order.len() == self.capacity {
            if let Some(evicted) = self.order.pop_front() {
                self.seen.remove(&evicted);
            }
        }
        let owned = key.to_owned();
        self.order.push_back(owned.clone());
        self.seen.insert(owned);
        Ok(true)
    }

    pub fn contains(&self, key: &str) -> bool {
        self.seen.contains(key)
    }

    pub fn len(&self) -> usize {
        self.seen.len()
    }

    pub fn is_empty(&self) -> bool {
        self.seen.is_empty()
    }

    pub fn clear(&mut self) {
        self.order.clear();
        self.seen.clear();
    }
}
