//! Bounded sliding-window latency aggregator matching Python percentile semantics.

use std::collections::VecDeque;

pub const MAX_WINDOW_SIZE: usize = 100_000;

/// Fixed-capacity sliding latency sample window computing mean and exact percentiles.
pub struct LatencyAggregator {
    capacity: usize,
    samples: VecDeque<f64>,
}

impl LatencyAggregator {
    pub fn new(capacity: usize) -> Result<Self, String> {
        if capacity == 0 || capacity > MAX_WINDOW_SIZE {
            return Err(format!(
                "window capacity must be in 1..={MAX_WINDOW_SIZE}, got {capacity}"
            ));
        }
        Ok(Self {
            capacity,
            samples: VecDeque::with_capacity(capacity.min(1024)),
        })
    }

    pub fn record(&mut self, latency_ms: f64) -> Result<(), String> {
        if !latency_ms.is_finite() || latency_ms < 0.0 {
            return Err("latency_ms must be a finite non-negative number".into());
        }
        if self.samples.len() == self.capacity {
            self.samples.pop_front();
        }
        self.samples.push_back(latency_ms);
        Ok(())
    }

    pub fn record_batch(&mut self, values: &[f64]) -> Result<(), String> {
        for &v in values {
            self.record(v)?;
        }
        Ok(())
    }

    pub fn len(&self) -> usize {
        self.samples.len()
    }

    pub fn is_empty(&self) -> bool {
        self.samples.is_empty()
    }

    pub fn clear(&mut self) {
        self.samples.clear();
    }

    /// Return `(count, mean, p50, p95, p99)` matching ceil-rank percentile rounding.
    pub fn summary(&self) -> (usize, Option<f64>, Option<f64>, Option<f64>, Option<f64>) {
        if self.samples.is_empty() {
            return (0, None, None, None, None);
        }
        let mut sorted: Vec<f64> = self.samples.iter().copied().collect();
        sorted.sort_by(f64::total_cmp);
        let count = sorted.len();
        let sum: f64 = sorted.iter().sum();
        let mean = round_3(sum / count as f64);
        let p50 = percentile_from_sorted(&sorted, 50.0);
        let p95 = percentile_from_sorted(&sorted, 95.0);
        let p99 = percentile_from_sorted(&sorted, 99.0);
        (count, Some(mean), Some(p50), Some(p95), Some(p99))
    }
}

fn round_3(value: f64) -> f64 {
    (value * 1000.0).round_ties_even() / 1000.0
}

fn percentile_from_sorted(sorted: &[f64], pct: f64) -> f64 {
    let n = sorted.len();
    let rank = ((pct / 100.0) * n as f64).ceil() as usize;
    let idx = rank.saturating_sub(1).min(n - 1);
    round_3(sorted[idx])
}
