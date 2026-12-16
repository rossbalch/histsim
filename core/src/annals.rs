//! The book of what happened (legacy/python/histsim/sim/annals.py). Records are numbered in the order they are written.

use serde_json::Value;

#[derive(Debug, Clone, Default)]
pub struct Record {
    pub id: usize,
    pub year: i64,
    pub kind: &'static str,
    pub realms: Vec<usize>,
    pub rulers: Vec<usize>,
    pub faiths: Vec<usize>,
    pub settlements: Vec<usize>,
    pub figures: Value,
    /// records that led to this one, and the events behind it: ascending, each once
    pub causes: Vec<usize>,
    pub events: Vec<usize>,
    pub why: Vec<String>,
}

#[derive(Debug, Default)]
pub struct Annals {
    pub log: Vec<Record>,
    /// per settlement: the records that name it
    towns: Vec<Vec<usize>>,
}

impl Annals {
    /// Write a record and give back its number (`record.id` is set here).
    pub fn add(&mut self, mut record: Record) -> usize {
        let id = self.log.len();
        record.id = id;
        record.causes.sort_unstable();
        record.causes.dedup();
        record.events.sort_unstable();
        record.events.dedup();
        for &i in &record.settlements {
            if i >= self.towns.len() {
                self.towns.resize(i + 1, Vec::new());
            }
            if self.towns[i].last() != Some(&id) {
                self.towns[i].push(id);
            }
        }
        self.log.push(record);
        id
    }

    /// The records that name a settlement, oldest first.
    pub fn about_settlement(&self, i: usize) -> &[usize] {
        self.towns.get(i).map_or(&[], Vec::as_slice)
    }
}

/// Read-only figures about how records link to their causes (no saved state).
#[derive(Debug, Clone, Default, PartialEq)]
pub struct ChainStats {
    pub records: usize,
    /// records with at least one cause
    pub caused: usize,
    /// records whose longest chain of causes is at most three links long
    pub within_three: usize,
    /// records by the length of their longest chain of causes: index 0 is a root
    pub depth: Vec<usize>,
    pub longest: usize,
}

impl Annals {
    /// Every record that led to this one, directly or not, nearest first (no record twice).
    pub fn ancestry(&self, id: usize) -> Vec<usize> {
        let mut seen = std::collections::BTreeSet::new();
        let mut order = Vec::new();
        let mut front = vec![id];
        while !front.is_empty() {
            let mut next = Vec::new();
            for r in front {
                for &c in self.log.get(r).map_or(&[][..], |x| &x.causes) {
                    if c != id && seen.insert(c) {
                        order.push(c);
                        next.push(c);
                    }
                }
            }
            front = next;
        }
        order
    }

    /// Every record this one led to, directly or not, in the order written.
    pub fn descendants(&self, id: usize) -> Vec<usize> {
        let mut hit = std::collections::BTreeSet::new();
        hit.insert(id);
        let mut out = Vec::new();
        for r in self.log.iter().skip(id + 1) {
            if r.causes.iter().any(|c| hit.contains(c)) {
                hit.insert(r.id);
                out.push(r.id);
            }
        }
        out
    }

    /// The length of the longest chain of causes behind each record (a root has 0). Causes are written before their
    /// effects, so one pass forward is enough.
    pub fn depths(&self) -> Vec<usize> {
        let mut depth = vec![0usize; self.log.len()];
        for r in &self.log {
            depth[r.id] = r.causes.iter().filter(|&&c| c < r.id).map(|&c| depth[c] + 1).max().unwrap_or(0);
        }
        depth
    }

    pub fn chain_stats(&self) -> ChainStats {
        let depth = self.depths();
        let mut stats = ChainStats { records: self.log.len(), ..ChainStats::default() };
        for (r, &d) in self.log.iter().zip(&depth) {
            stats.caused += usize::from(!r.causes.is_empty());
            stats.within_three += usize::from(d <= 3);
            stats.longest = stats.longest.max(d);
            if stats.depth.len() <= d {
                stats.depth.resize(d + 1, 0);
            }
            stats.depth[d] += 1;
        }
        stats
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rec(causes: &[usize]) -> Record {
        Record { kind: "x", causes: causes.to_vec(), ..Record::default() }
    }

    #[test]
    fn chains() {
        // 0 <- 1 <- 3, 0 <- 2 <- 3, 4 alone
        let mut a = Annals::default();
        for c in [&[][..], &[0], &[0], &[2, 1], &[]] {
            a.add(rec(c));
        }
        assert_eq!(a.ancestry(3), vec![1, 2, 0]);
        assert_eq!(a.descendants(0), vec![1, 2, 3]);
        assert_eq!(a.depths(), vec![0, 1, 1, 2, 0]);
        let s = a.chain_stats();
        assert_eq!((s.records, s.caused, s.within_three, s.longest), (5, 3, 5, 2));
        assert_eq!(s.depth, vec![2, 2, 1]);
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Record { id, year, kind, realms, rulers, faiths, settlements, figures, causes, events, why });
crate::snap_struct!(Annals { log, towns });
