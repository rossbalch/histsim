//! Chance, keyed by what it is for: the same seed, system, year and thing always draw the same number, so that
//! something added to one part of a run does not reshuffle chance everywhere else, and the order in which things are
//! worked out (or the number of cores) does not matter.
//!
//! `Draws` gives exactly the numbers of `rng.uniform` in the Python engine. `Stream` replaces NumPy's generator,
//! where only the intent is kept: a stream of its own for one thing in one year.

use crate::blake2b::hash64;
use crate::maths::{cos, log};

const GOLDEN: u64 = 0x9E37_79B9_7F4A_7C15;

fn scramble(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    x ^ (x >> 31)
}

fn unit(x: u64) -> f64 {
    (x >> 11) as f64 * (1.0 / (1u64 << 53) as f64)
}

fn key(seed: i64, system: &str, year: i64, salt: i64) -> u64 {
    hash64(format!("{seed}/{system}/{year}/{salt}").as_bytes())
}

/// One number in [0, 1) for each id, independent of the other ids asked for. Make it once for a pass over many ids.
#[derive(Clone, Copy)]
pub struct Draws(u64);

impl Draws {
    pub fn new(seed: i64, system: &str, year: i64, salt: i64) -> Self {
        Draws(key(seed, system, year, salt))
    }

    #[inline]
    pub fn uniform(self, id: u64) -> f64 {
        unit(scramble(id.wrapping_mul(GOLDEN).wrapping_add(self.0)))
    }
}

/// A stream of its own for one thing (a community, say) in one year (SplitMix64 from a keyed start).
#[derive(Clone)]
pub struct Stream(u64);

impl Stream {
    pub fn new(seed: i64, system: &str, year: i64, thing: i64) -> Self {
        Stream(key(seed, system, year, thing))
    }

    #[inline]
    pub fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(GOLDEN);
        scramble(self.0)
    }

    /// In [0, 1).
    #[inline]
    pub fn random(&mut self) -> f64 {
        unit(self.next_u64())
    }

    /// From the standard normal distribution (Box and Muller's way: two draws for one number).
    pub fn normal(&mut self) -> f64 {
        let radius = (-2.0 * log(1.0 - self.random())).sqrt(); // (1 - random() is never 0)
        radius * cos(std::f64::consts::TAU * self.random())
    }

    /// A whole number in [0, n), each as likely as any other (Lemire's way). `n` must not be 0.
    pub fn below(&mut self, n: u64) -> u64 {
        assert!(n > 0, "a draw below zero");
        let refused = n.wrapping_neg() % n;
        loop {
            let wide = (self.next_u64() as u128) * (n as u128);
            if wide as u64 >= refused {
                return (wide >> 64) as u64;
            }
        }
    }

    /// An index drawn in proportion to `weights` (none negative, some above 0).
    pub fn weighted(&mut self, weights: &[f64]) -> usize {
        let total: f64 = weights.iter().sum();
        assert!(total > 0.0, "nothing to choose from");
        let mark = self.random() * total;
        let mut run = 0.0;
        for (i, w) in weights.iter().enumerate() {
            run += w;
            if mark < run {
                return i;
            }
        }
        weights.iter().rposition(|w| *w > 0.0).unwrap()   // (the sum's last rounding)
    }

    /// Put `items` into a random order.
    pub fn shuffle<T>(&mut self, items: &mut [T]) {
        for i in (1..items.len()).rev() {
            items.swap(i, self.below(i as u64 + 1) as usize);
        }
    }
}
