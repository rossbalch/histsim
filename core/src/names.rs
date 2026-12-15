//! What the rest of the simulation asks of the languages (stage 5 answers it).

pub trait Namer {
    /// The language spoken by a people at a row.
    fn language(&self, species: usize, row: usize) -> i64;
    /// A short name meaning `meaning`, and one of two meanings.
    fn short(&self, language: i64, meaning: &str) -> String;
    fn compose(&self, language: i64, first: &str, second: &str) -> String;
    /// A person's name and what it means; (`tag`, `year`, `key`) fix the draw.
    fn person(&self, language: i64, tag: &str, year: i64, key: u64) -> (String, String);
    fn language_name(&self, language: i64) -> String;
    /// The first language a language descends from.
    fn family(&self, language: i64) -> i64 {
        language
    }
}

/// Stands in where there are no languages: names are the meanings themselves.
pub struct Plain;

impl Namer for Plain {
    fn language(&self, species: usize, _row: usize) -> i64 {
        species as i64
    }

    fn short(&self, _language: i64, meaning: &str) -> String {
        meaning.to_string()
    }

    fn compose(&self, _language: i64, first: &str, second: &str) -> String {
        format!("{first} {second}")
    }

    fn person(&self, _language: i64, _tag: &str, year: i64, key: u64) -> (String, String) {
        (format!("person {key} of {year}"), "unnamed".to_string())
    }

    fn language_name(&self, language: i64) -> String {
        format!("tongue {language}")
    }
}

// snap:generated (docs/snapshot-plan.md)
impl crate::snap::Snap for Plain { fn put(&self, _: &mut crate::snap::W) {} fn get(_: &mut crate::snap::R) -> crate::snap::Res<Self> { Ok(Plain) } }
