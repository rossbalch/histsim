//! What the parts of the simulation tell the annals (histsim/sim/annals.py). The book itself comes with the realms.

use serde_json::Value;

#[derive(Debug, Clone, Default)]
pub struct Record {
    pub year: i64,
    pub kind: &'static str,
    pub realms: Vec<usize>,
    pub settlements: Vec<usize>,
    pub figures: Value,
    pub why: Vec<String>,
}
