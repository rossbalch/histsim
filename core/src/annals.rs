//! The book of what happened (histsim/sim/annals.py). Records are numbered in the order they are written.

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
        self.log.push(record);
        id
    }
}
