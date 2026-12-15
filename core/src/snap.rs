//! A history's state as bytes (save format 2, docs/snapshot-plan.md): written and read back by hand, part by part.
//!
//! Every struct that holds state lists each of its fields, as one of
//!   - `save`: written, and read back into the engine;
//!   - `keep`: made again by `Engine::new` (from the scenario and the bundle), not written, but covered by the
//!     full-state check (`all`) that tests use to compare a loaded history with one played straight through;
//!   - `skip`: caches, handles and borrows: neither.
//! The macros destructure the struct without `..`, so a field added to a struct and not listed here does not compile:
//! nothing can drift out of a save unnoticed.
//!
//! The bytes: little-endian, whole numbers as varints, floats as their raw bits (no rounding), counts before lists,
//! maps in key order (a `HashMap` is written sorted, so the same state is always the same bytes).

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::rc::Rc;

pub type Res<T> = Result<T, String>;

/// The bytes being written.
#[derive(Default)]
/// (The second part: whether the land has changed since `Engine::new` made it, so that the tables that depend on the land
/// are written too.)
pub struct W(pub Vec<u8>, pub bool);

impl W {
    pub fn var(&mut self, mut v: u64) {
        while v >= 0x80 {
            self.0.push((v as u8) | 0x80);
            v >>= 7;
        }
        self.0.push(v as u8);
    }

    pub fn zig(&mut self, v: i64) {
        self.var(((v << 1) ^ (v >> 63)) as u64)
    }

    pub fn bytes(&mut self, b: &[u8]) {
        self.var(b.len() as u64);
        self.0.extend_from_slice(b);
    }
}

/// The bytes being read.
pub struct R<'a> {
    pub b: &'a [u8],
    pub at: usize,
    /// as `W`'s: whether the land tables were written
    pub land: bool,
}

impl<'a> R<'a> {
    pub fn new(b: &'a [u8]) -> Self {
        R { b, at: 0, land: false }
    }

    pub fn var(&mut self) -> Res<u64> {
        let (mut v, mut shift) = (0u64, 0);
        loop {
            let byte = *self.b.get(self.at).ok_or("the saved state ends too soon")?;
            self.at += 1;
            if shift > 63 {
                return Err("a number in the saved state is too long".into());
            }
            v |= ((byte & 0x7f) as u64) << shift;
            if byte & 0x80 == 0 {
                return Ok(v);
            }
            shift += 7;
        }
    }

    pub fn zig(&mut self) -> Res<i64> {
        let v = self.var()?;
        Ok(((v >> 1) as i64) ^ -((v & 1) as i64))
    }

    /// A count of what follows, refused when more than the bytes left could hold (a damaged file).
    pub fn count(&mut self) -> Res<usize> {
        let n = self.var()? as usize;
        if n > self.b.len() - self.at.min(self.b.len()) && n > 1 << 24 {
            return Err("a count in the saved state is larger than the state".into());
        }
        Ok(n)
    }

    pub fn take(&mut self, n: usize) -> Res<&'a [u8]> {
        let end = self.at.checked_add(n).filter(|&e| e <= self.b.len()).ok_or("the saved state ends too soon")?;
        let s = &self.b[self.at..end];
        self.at = end;
        Ok(s)
    }

    pub fn bytes(&mut self) -> Res<&'a [u8]> {
        let n = self.var()? as usize;
        self.take(n)
    }
}

/// A value that is all written and all read back.
pub trait Snap: Sized {
    fn put(&self, w: &mut W);
    fn get(r: &mut R) -> Res<Self>;
    /// A list of them (overridden for the plain numbers, to write them in one go)
    fn put_all(items: &[Self], w: &mut W) {
        w.var(items.len() as u64);
        for x in items {
            x.put(w);
        }
    }
    fn get_all(r: &mut R) -> Res<Vec<Self>> {
        let n = r.count()?;
        let mut v = Vec::with_capacity(n.min(1 << 20));
        for _ in 0..n {
            v.push(Self::get(r)?);
        }
        Ok(v)
    }
}

/// A part of the engine that is read back into the one `Engine::new` made: the `save` fields are replaced, the `keep`
/// fields stay as made. `all` writes every field that matters (`save` and `keep`), for comparing two states.
pub trait Restore {
    fn save(&self, w: &mut W);
    fn load(&mut self, r: &mut R) -> Res<()>;
    fn all(&self, w: &mut W);
}

impl<T: Snap> Restore for T {
    fn save(&self, w: &mut W) {
        self.put(w)
    }
    fn load(&mut self, r: &mut R) -> Res<()> {
        *self = T::get(r)?;
        Ok(())
    }
    fn all(&self, w: &mut W) {
        self.put(w)
    }
}

/// A part that is there or not as the scenario says: it is the same in the engine made and in the file.
pub fn opt_save<T: Restore>(x: &Option<T>, w: &mut W) {
    w.0.push(x.is_some() as u8);
    if let Some(x) = x {
        x.save(w);
    }
}

pub fn opt_load<T: Restore>(x: &mut Option<T>, r: &mut R) -> Res<()> {
    let there = r.take(1)?[0] != 0;
    match (x.as_mut(), there) {
        (Some(x), true) => x.load(r),
        (None, false) => Ok(()),
        _ => Err("the saved state has a part that this scenario does not (or lacks one it has)".into()),
    }
}

pub fn opt_all<T: Restore>(x: &Option<T>, w: &mut W) {
    w.0.push(x.is_some() as u8);
    if let Some(x) = x {
        x.all(w);
    }
}

macro_rules! unsigned {
    ($($t:ty),*) => { $(impl Snap for $t {
        fn put(&self, w: &mut W) { w.var(*self as u64) }
        fn get(r: &mut R) -> Res<Self> { <$t>::try_from(r.var()?).map_err(|_| "a number in the saved state is out of range".to_string()) }
    })* };
}
unsigned!(u16, u32, u64, usize);

macro_rules! signed {
    ($($t:ty),*) => { $(impl Snap for $t {
        fn put(&self, w: &mut W) { w.zig(*self as i64) }
        fn get(r: &mut R) -> Res<Self> { <$t>::try_from(r.zig()?).map_err(|_| "a number in the saved state is out of range".to_string()) }
    })* };
}
signed!(i16, i32, i64, isize);

impl Snap for i8 {
    fn put(&self, w: &mut W) {
        w.0.push(*self as u8)
    }
    fn get(r: &mut R) -> Res<Self> {
        Ok(r.take(1)?[0] as i8)
    }
    fn put_all(items: &[Self], w: &mut W) {
        w.var(items.len() as u64);
        w.0.extend(items.iter().map(|&x| x as u8));
    }
    fn get_all(r: &mut R) -> Res<Vec<Self>> {
        let n = r.count()?;
        Ok(r.take(n)?.iter().map(|&x| x as i8).collect())
    }
}

impl Snap for u8 {
    fn put(&self, w: &mut W) {
        w.0.push(*self)
    }
    fn get(r: &mut R) -> Res<Self> {
        Ok(r.take(1)?[0])
    }
    fn put_all(items: &[Self], w: &mut W) {
        w.bytes(items)
    }
    fn get_all(r: &mut R) -> Res<Vec<Self>> {
        Ok(r.bytes()?.to_vec())
    }
}

impl Snap for bool {
    fn put(&self, w: &mut W) {
        w.0.push(*self as u8)
    }
    fn get(r: &mut R) -> Res<Self> {
        match r.take(1)?[0] {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err("a flag in the saved state is neither yes nor no".into()),
        }
    }
    fn put_all(items: &[Self], w: &mut W) {
        w.var(items.len() as u64);
        w.0.extend(items.iter().map(|&x| x as u8));
    }
    fn get_all(r: &mut R) -> Res<Vec<Self>> {
        let n = r.count()?;
        r.take(n)?.iter().map(|&x| if x < 2 { Ok(x == 1) } else { Err("a flag in the saved state is neither yes nor no".to_string()) }).collect()
    }
}

impl Snap for f64 {
    fn put(&self, w: &mut W) {
        w.0.extend_from_slice(&self.to_bits().to_le_bytes())
    }
    fn get(r: &mut R) -> Res<Self> {
        Ok(f64::from_bits(u64::from_le_bytes(r.take(8)?.try_into().unwrap())))
    }
    fn put_all(items: &[Self], w: &mut W) {
        w.var(items.len() as u64);
        w.0.reserve(items.len() * 8);
        for x in items {
            w.0.extend_from_slice(&x.to_bits().to_le_bytes());
        }
    }
    fn get_all(r: &mut R) -> Res<Vec<Self>> {
        let n = r.count()?;
        let b = r.take(n.checked_mul(8).ok_or("a count is too large")?)?;
        Ok(b.chunks_exact(8).map(|c| f64::from_bits(u64::from_le_bytes(c.try_into().unwrap()))).collect())
    }
}

impl Snap for f32 {
    fn put(&self, w: &mut W) {
        w.0.extend_from_slice(&self.to_bits().to_le_bytes())
    }
    fn get(r: &mut R) -> Res<Self> {
        Ok(f32::from_bits(u32::from_le_bytes(r.take(4)?.try_into().unwrap())))
    }
    fn put_all(items: &[Self], w: &mut W) {
        w.var(items.len() as u64);
        w.0.reserve(items.len() * 4);
        for x in items {
            w.0.extend_from_slice(&x.to_bits().to_le_bytes());
        }
    }
    fn get_all(r: &mut R) -> Res<Vec<Self>> {
        let n = r.count()?;
        let b = r.take(n.checked_mul(4).ok_or("a count is too large")?)?;
        Ok(b.chunks_exact(4).map(|c| f32::from_bits(u32::from_le_bytes(c.try_into().unwrap()))).collect())
    }
}

impl Snap for String {
    fn put(&self, w: &mut W) {
        w.bytes(self.as_bytes())
    }
    fn get(r: &mut R) -> Res<Self> {
        String::from_utf8(r.bytes()?.to_vec()).map_err(|_| "text in the saved state is not text".to_string())
    }
}

/// Text that the engine holds as `&'static str` (names of kinds, motives and the like): read back through a table, so
/// each distinct text is made once.
impl Snap for &'static str {
    fn put(&self, w: &mut W) {
        w.bytes(self.as_bytes())
    }
    fn get(r: &mut R) -> Res<Self> {
        use std::sync::{Mutex, OnceLock};
        static TABLE: OnceLock<Mutex<HashMap<String, &'static str>>> = OnceLock::new();
        let text = std::str::from_utf8(r.bytes()?).map_err(|_| "text in the saved state is not text".to_string())?;
        let mut table = TABLE.get_or_init(Default::default).lock().unwrap();
        if let Some(s) = table.get(text) {
            return Ok(s);
        }
        let s: &'static str = Box::leak(text.to_string().into_boxed_str());
        table.insert(text.to_string(), s);
        Ok(s)
    }
}

/// JSON values are written as their JSON text (numbers keep their whole or fractional form).
impl Snap for serde_json::Value {
    fn put(&self, w: &mut W) {
        w.bytes(self.to_string().as_bytes())
    }
    fn get(r: &mut R) -> Res<Self> {
        serde_json::from_slice(r.bytes()?).map_err(|e| format!("a value in the saved state is damaged: {e}"))
    }
}

impl Snap for serde_json::Map<String, serde_json::Value> {
    fn put(&self, w: &mut W) {
        Snap::put(&serde_json::Value::Object(self.clone()), w)
    }
    fn get(r: &mut R) -> Res<Self> {
        match <serde_json::Value as Snap>::get(r)? {
            serde_json::Value::Object(m) => Ok(m),
            _ => Err("a map in the saved state is not a map".into()),
        }
    }
}

impl<T: Snap> Snap for Vec<T> {
    fn put(&self, w: &mut W) {
        T::put_all(self, w)
    }
    fn get(r: &mut R) -> Res<Self> {
        T::get_all(r)
    }
}

impl<T: Snap, const N: usize> Snap for [T; N] {
    fn put(&self, w: &mut W) {
        for x in self {
            x.put(w);
        }
    }
    fn get(r: &mut R) -> Res<Self> {
        let v: Res<Vec<T>> = (0..N).map(|_| T::get(r)).collect();
        v?.try_into().map_err(|_| "an array in the saved state has the wrong length".to_string())
    }
}

impl<T: Snap> Snap for Option<T> {
    fn put(&self, w: &mut W) {
        w.0.push(self.is_some() as u8);
        if let Some(x) = self {
            x.put(w);
        }
    }
    fn get(r: &mut R) -> Res<Self> {
        match r.take(1)?[0] {
            0 => Ok(None),
            1 => Ok(Some(T::get(r)?)),
            _ => Err("an option in the saved state is neither there nor not".into()),
        }
    }
}

impl<T: Snap> Snap for Box<T> {
    fn put(&self, w: &mut W) {
        (**self).put(w)
    }
    fn get(r: &mut R) -> Res<Self> {
        Ok(Box::new(T::get(r)?))
    }
}

/// (A shared value is read back as its own: nothing relies on two being the same one.)
impl<T: Snap> Snap for Rc<T> {
    fn put(&self, w: &mut W) {
        (**self).put(w)
    }
    fn get(r: &mut R) -> Res<Self> {
        Ok(Rc::new(T::get(r)?))
    }
}

macro_rules! tuples {
    ($(($($n:ident $i:tt),+))*) => { $(impl<$($n: Snap),+> Snap for ($($n,)+) {
        fn put(&self, w: &mut W) { $(self.$i.put(w);)+ }
        fn get(r: &mut R) -> Res<Self> { Ok(($($n::get(r)?,)+)) }
    })* };
}
tuples!((A 0) (A 0, B 1) (A 0, B 1, C 2) (A 0, B 1, C 2, D 3) (A 0, B 1, C 2, D 3, E 4) (A 0, B 1, C 2, D 3, E 4, F 5));

impl<K: Snap + Ord, V: Snap> Snap for BTreeMap<K, V> {
    fn put(&self, w: &mut W) {
        w.var(self.len() as u64);
        for (k, v) in self {
            k.put(w);
            v.put(w);
        }
    }
    fn get(r: &mut R) -> Res<Self> {
        let n = r.count()?;
        let mut m = BTreeMap::new();
        for _ in 0..n {
            let k = K::get(r)?;
            m.insert(k, V::get(r)?);
        }
        Ok(m)
    }
}

impl<K: Snap + Ord> Snap for BTreeSet<K> {
    fn put(&self, w: &mut W) {
        w.var(self.len() as u64);
        for k in self {
            k.put(w);
        }
    }
    fn get(r: &mut R) -> Res<Self> {
        let n = r.count()?;
        let mut m = BTreeSet::new();
        for _ in 0..n {
            m.insert(K::get(r)?);
        }
        Ok(m)
    }
}

/// A hash map is written in the order of its keys' bytes, so the same map is always the same bytes.
impl<K: Snap + Eq + std::hash::Hash, V: Snap> Snap for HashMap<K, V> {
    fn put(&self, w: &mut W) {
        let mut rows: Vec<(Vec<u8>, &V)> = self.iter().map(|(k, v)| { let mut b = W::default(); k.put(&mut b); (b.0, v) }).collect();
        rows.sort_by(|a, b| a.0.cmp(&b.0));
        w.var(rows.len() as u64);
        for (k, v) in rows {
            w.0.extend_from_slice(&k);
            v.put(w);
        }
    }
    fn get(r: &mut R) -> Res<Self> {
        let n = r.count()?;
        let mut m = HashMap::with_capacity(n.min(1 << 20));
        for _ in 0..n {
            let k = K::get(r)?;
            m.insert(k, V::get(r)?);
        }
        Ok(m)
    }
}

impl<K: Snap + Eq + std::hash::Hash> Snap for HashSet<K> {
    fn put(&self, w: &mut W) {
        let mut rows: Vec<Vec<u8>> = self.iter().map(|k| { let mut b = W::default(); k.put(&mut b); b.0 }).collect();
        rows.sort();
        w.var(rows.len() as u64);
        for k in rows {
            w.0.extend_from_slice(&k);
        }
    }
    fn get(r: &mut R) -> Res<Self> {
        let n = r.count()?;
        let mut m = HashSet::with_capacity(n.min(1 << 20));
        for _ in 0..n {
            m.insert(K::get(r)?);
        }
        Ok(m)
    }
}

/// A struct that is all saved: `snap_struct!(Name { a, b, c })` lists every field.
#[macro_export]
macro_rules! snap_struct {
    ($name:ident { $($f:ident),* $(,)? }) => {
        impl $crate::snap::Snap for $name {
            fn put(&self, w: &mut $crate::snap::W) {
                let $name { $($f),* } = self;
                $( $crate::snap::Snap::put($f, w); )*
            }
            fn get(r: &mut $crate::snap::R) -> $crate::snap::Res<Self> {
                $( let $f = $crate::snap::Snap::get(r)?; )*
                Ok($name { $($f),* })
            }
        }
    };
}

/// A struct that is not all saved: `snap_part!(Name { save: a, b; part: c; opt: d; keep: e; skip: f })` says what happens
/// to each field. `land` fields are the tables that depend on the land: made by `Engine::new`, and written only when the
/// land has changed since (`W`'s second part). `save` fields are all saved and read back (their types are `Snap`); `part` and `opt` (an `Option`) are
/// parts of their own that are saved and read back in place; `keep` fields are made by `Engine::new` and written only
/// by `all`; `skip` fields (caches, pools, borrows) never.
#[macro_export]
macro_rules! snap_part {
    ($name:ident $(<$lt:lifetime>)? { save: $($s:ident),* ; part: $($p:ident),* ; opt: $($o:ident),* ; land: $($l:ident),* ; keep: $($k:ident),* ; skip: $($x:ident),* $(,)? }) => {
        impl $(<$lt>)? $crate::snap::Restore for $name $(<$lt>)? {
            fn save(&self, w: &mut $crate::snap::W) {
                #[allow(unused_variables)]
                let $name { $($s,)* $($p,)* $($o,)* $($l,)* $($k,)* $($x,)* } = self;
                $( $crate::snap::Snap::put($s, w); )*
                $( $crate::snap::Restore::save($p, w); )*
                $( $crate::snap::opt_save($o, w); )*
                $( if w.1 { $crate::snap::Snap::put($l, w); } )*
            }
            fn load(&mut self, r: &mut $crate::snap::R) -> $crate::snap::Res<()> {
                #[allow(unused_variables)]
                let $name { $($s,)* $($p,)* $($o,)* $($l,)* $($k,)* $($x,)* } = self;
                $( *$s = $crate::snap::Snap::get(r)?; )*
                $( $crate::snap::Restore::load($p, r)?; )*
                $( $crate::snap::opt_load($o, r)?; )*
                $( if r.land { *$l = $crate::snap::Snap::get(r)?; } )*
                Ok(())
            }
            fn all(&self, w: &mut $crate::snap::W) {
                #[allow(unused_variables)]
                let $name { $($s,)* $($p,)* $($o,)* $($l,)* $($k,)* $($x,)* } = self;
                $( $crate::snap::Snap::put($s, w); )*
                $( $crate::snap::Restore::all($p, w); )*
                $( $crate::snap::opt_all($o, w); )*
                $( $crate::snap::Snap::put($l, w); )*
                $( $crate::snap::Restore::all($k, w); )*
            }
        }
    };
}

/// An enum of plain variants, written as the variant's number.
#[macro_export]
macro_rules! snap_plain_enum {
    ($name:ident { $($v:ident = $n:expr),* $(,)? }) => {
        impl $crate::snap::Snap for $name {
            fn put(&self, w: &mut $crate::snap::W) {
                w.var(match self { $( $name::$v => $n, )* });
            }
            fn get(r: &mut $crate::snap::R) -> $crate::snap::Res<Self> {
                match r.var()? { $( $n => Ok($name::$v), )* _ => Err(format!("a {} in the saved state is of no known kind", stringify!($name))) }
            }
        }
    };
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn numbers_text_and_maps_round_trip_exactly() {
        let mut w = W::default();
        let v: Vec<f64> = vec![0.1, -0.0, f64::MAX, f64::MIN_POSITIVE, 1e-310, f64::NAN, f64::INFINITY];
        v.put(&mut w);
        (-5i64, 7usize, "tongue".to_string(), Some(3u8), [1.5f32, 2.5], true).put(&mut w);
        let mut hm: HashMap<usize, Vec<i64>> = HashMap::new();
        hm.insert(9, vec![1, -2]);
        hm.insert(3, vec![]);
        hm.put(&mut w);
        serde_json::json!({"a": [1, 2.5, "x"], "n": null}).put(&mut w);
        let mut again = W::default();
        let mut r = R::new(&w.0);
        let back = Vec::<f64>::get(&mut r).unwrap();
        assert!(v.iter().zip(&back).all(|(a, b)| a.to_bits() == b.to_bits()));
        back.put(&mut again);
        let t = <(i64, usize, String, Option<u8>, [f32; 2], bool) as Snap>::get(&mut r).unwrap();
        assert_eq!(t, (-5, 7, "tongue".into(), Some(3), [1.5, 2.5], true));
        t.put(&mut again);
        let m = <HashMap<usize, Vec<i64>> as Snap>::get(&mut r).unwrap();
        assert_eq!(m, hm);
        m.put(&mut again);
        let j = <serde_json::Value as Snap>::get(&mut r).unwrap();
        assert_eq!(j["a"][1], 2.5);
        j.put(&mut again);
        assert_eq!(r.at, w.0.len());
        assert_eq!(again.0.len(), w.0.len());
    }

    #[test]
    fn a_damaged_state_is_an_error_not_a_crash() {
        let mut w = W::default();
        vec![1u64, 2, 3].put(&mut w);
        for cut in 0..w.0.len() {
            let _ = Vec::<f64>::get(&mut R::new(&w.0[..cut]));
        }
        assert!(Vec::<u64>::get(&mut R::new(&[0xff; 12])).is_err());
    }
}
