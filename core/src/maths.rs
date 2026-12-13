//! The one maths library, built in, so that every platform computes alike: use these rather than `f64`'s own
//! `sin`, `exp`, `powf` and the rest, which call whatever the system has. (`sqrt`, `abs`, `floor`, `min` and `max`
//! are exact everywhere and need nothing here.)

pub use libm::{acos, asin, atan2, cos, exp, expm1, log, log1p, pow, sin};

/// The Earth's radius in km, as every distance in the engine takes it.
pub const EARTH_KM: f64 = 6371.0;
