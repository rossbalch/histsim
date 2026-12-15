//! Throwaway: serialise the engine's parts with serde derive into a compact binary form, and time and size each.
use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::foundations::Library;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde::ser::*;
use std::time::Instant;

struct Enc(Vec<u8>, Vec<&'static str>, std::collections::BTreeMap<String, (usize, u64)>, usize);
impl Enc { fn new() -> Self { Enc(Vec::new(), Vec::new(), Default::default(), 0) } }
#[derive(Debug)]
struct E(String);
impl std::fmt::Display for E { fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { write!(f, "{}", self.0) } }
impl std::error::Error for E {}
impl serde::ser::Error for E { fn custom<T: std::fmt::Display>(m: T) -> Self { E(m.to_string()) } }
impl Enc {
    fn var(&mut self, mut v: u64) { while v >= 0x80 { self.0.push((v as u8) | 0x80); v >>= 7; } self.0.push(v as u8); }
    fn zig(&mut self, v: i64) { self.var(((v << 1) ^ (v >> 63)) as u64) }
}
macro_rules! signed { ($($n:ident $t:ty),*) => { $(fn $n(self, v: $t) -> Result<(), E> { self.zig(v as i64); Ok(()) })* } }
macro_rules! unsigned { ($($n:ident $t:ty),*) => { $(fn $n(self, v: $t) -> Result<(), E> { self.var(v as u64); Ok(()) })* } }
impl<'a> Serializer for &'a mut Enc {
    type Ok = (); type Error = E;
    type SerializeSeq = Self; type SerializeTuple = Self; type SerializeTupleStruct = Self; type SerializeTupleVariant = Self;
    type SerializeMap = Self; type SerializeStruct = Self; type SerializeStructVariant = Self;
    fn serialize_bool(self, v: bool) -> Result<(), E> { self.0.push(v as u8); Ok(()) }
    signed!(serialize_i8 i8, serialize_i16 i16, serialize_i32 i32, serialize_i64 i64);
    unsigned!(serialize_u8 u8, serialize_u16 u16, serialize_u32 u32, serialize_u64 u64);
    fn serialize_f32(self, v: f32) -> Result<(), E> { self.0.extend(v.to_bits().to_le_bytes()); Ok(()) }
    fn serialize_f64(self, v: f64) -> Result<(), E> { self.0.extend(v.to_bits().to_le_bytes()); Ok(()) }
    fn serialize_char(self, v: char) -> Result<(), E> { self.var(v as u64); Ok(()) }
    fn serialize_str(self, v: &str) -> Result<(), E> { self.var(v.len() as u64); self.0.extend(v.as_bytes()); Ok(()) }
    fn serialize_bytes(self, v: &[u8]) -> Result<(), E> { self.var(v.len() as u64); self.0.extend(v); Ok(()) }
    fn serialize_none(self) -> Result<(), E> { self.0.push(0); Ok(()) }
    fn serialize_some<T: ?Sized + Serialize>(self, v: &T) -> Result<(), E> { self.0.push(1); v.serialize(self) }
    fn serialize_unit(self) -> Result<(), E> { Ok(()) }
    fn serialize_unit_struct(self, _: &'static str) -> Result<(), E> { Ok(()) }
    fn serialize_unit_variant(self, _: &'static str, i: u32, _: &'static str) -> Result<(), E> { self.var(i as u64); Ok(()) }
    fn serialize_newtype_struct<T: ?Sized + Serialize>(self, _: &'static str, v: &T) -> Result<(), E> { v.serialize(self) }
    fn serialize_newtype_variant<T: ?Sized + Serialize>(self, _: &'static str, i: u32, _: &'static str, v: &T) -> Result<(), E> { self.var(i as u64); v.serialize(self) }
    fn serialize_seq(self, n: Option<usize>) -> Result<Self, E> { self.var(n.unwrap() as u64); Ok(self) }
    fn serialize_tuple(self, _: usize) -> Result<Self, E> { Ok(self) }
    fn serialize_tuple_struct(self, _: &'static str, _: usize) -> Result<Self, E> { Ok(self) }
    fn serialize_tuple_variant(self, _: &'static str, i: u32, _: &'static str, _: usize) -> Result<Self, E> { self.var(i as u64); Ok(self) }
    fn serialize_map(self, n: Option<usize>) -> Result<Self, E> { self.var(n.unwrap() as u64); Ok(self) }
    fn serialize_struct(self, n: &'static str, _: usize) -> Result<Self, E> { self.1.push(n); self.3 += 1; Ok(self) }
    fn serialize_struct_variant(self, _: &'static str, i: u32, _: &'static str, _: usize) -> Result<Self, E> { self.var(i as u64); Ok(self) }
}
macro_rules! compound { ($($tr:ident $m:ident),*) => { $(impl<'a> $tr for &'a mut Enc { type Ok = (); type Error = E;
    fn $m<T: ?Sized + Serialize>(&mut self, v: &T) -> Result<(), E> { v.serialize(&mut **self) } fn end(self) -> Result<(), E> { Ok(()) } })* } }
compound!(SerializeSeq serialize_element, SerializeTuple serialize_element, SerializeTupleStruct serialize_field, SerializeTupleVariant serialize_field);
impl<'a> SerializeMap for &'a mut Enc { type Ok = (); type Error = E;
    fn serialize_key<T: ?Sized + Serialize>(&mut self, k: &T) -> Result<(), E> { k.serialize(&mut **self) }
    fn serialize_value<T: ?Sized + Serialize>(&mut self, v: &T) -> Result<(), E> { v.serialize(&mut **self) } fn end(self) -> Result<(), E> { Ok(()) } }
impl<'a> SerializeStruct for &'a mut Enc { type Ok = (); type Error = E;
    fn serialize_field<T: ?Sized + Serialize>(&mut self, k: &'static str, v: &T) -> Result<(), E> {
        let (before, entered) = (self.0.len(), self.3); let name = self.1.last().unwrap().to_string(); let r = v.serialize(&mut **self);
        let leaf = self.3 == entered;
        let mut h: u64 = 0xcbf29ce484222325; for b in &self.0[before..] { h = (h ^ *b as u64).wrapping_mul(0x100000001b3); }
        let key = format!("{}{}.{}", if leaf { "" } else { "~" }, name, k); let e = self.2.entry(key).or_default(); e.0 += self.0.len() - before; e.1 ^= h.rotate_left((e.0 % 61) as u32); r }
    fn end(self) -> Result<(), E> { self.1.pop(); Ok(()) } }
impl<'a> SerializeStructVariant for &'a mut Enc { type Ok = (); type Error = E;
    fn serialize_field<T: ?Sized + Serialize>(&mut self, _: &'static str, v: &T) -> Result<(), E> { v.serialize(&mut **self) } fn end(self) -> Result<(), E> { Ok(()) } }

thread_local! { static DYN: std::cell::RefCell<(std::collections::BTreeMap<String,(usize,u64)>, std::collections::BTreeMap<String,usize>)> = Default::default(); }

fn deflate(b: &[u8]) -> usize {
    use std::io::Write;
    let mut z = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::fast());
    z.write_all(b).unwrap();
    z.finish().unwrap().len()
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (scen, folder, years) = (&a[1], &a[2], a[3].parse::<i64>().unwrap());
    let wd = std::path::Path::new(scen).parent().unwrap();
    let table = histsim_core::scenario::read(std::path::Path::new(scen)).unwrap();
    let sc = Scenario::from_table(&table, std::path::Path::new(scen), wd).unwrap();
    let bundle = Bundle::open(&sc.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(std::path::Path::new(folder).join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let mut e = Engine::new(&sc, &bundle, &base, &library).unwrap();
    let t = Instant::now();
    let marks: Vec<i64> = a[4..].iter().map(|x| x.parse().unwrap()).collect();
    let mut next = 0;
    while e.year < years {
        e.step();
        if next < marks.len() && e.year == marks[next] { next += 1; report(&e, t); }
    }
    report(&e, t);
}

fn one<T: Serialize>(name: &str, v: &T, total: &mut usize, packed: &mut usize) {
    let t = Instant::now();
    let mut enc = Enc::new();
    v.serialize(&mut enc).unwrap();
    let ms = t.elapsed().as_secs_f64() * 1000.0;
    let z = deflate(&enc.0);
    println!("  {name:12} {:>10.2} MB raw {:>9.2} MB deflated {ms:>8.1} ms", enc.0.len() as f64 / 1e6, z as f64 / 1e6);
    *total += enc.0.len(); *packed += z;
    if std::env::var("FIELDS").is_ok() {
        DYN.with(|d| { let mut d = d.borrow_mut(); for (k, (n, h)) in &enc.2 { if k.starts_with('~') { continue; }
            let old = d.0.get(k).copied(); if old.is_none() { d.0.insert(k.clone(), (*n, *h)); } else if old != Some((*n, *h)) { d.1.insert(k.clone(), *n); } } });
    }
}

fn report(e: &Engine, started: Instant) {
    println!("year {} (run {:.0}s)", e.year, started.elapsed().as_secs_f64());
    let (mut tot, mut zt) = (0, 0);
    let t0 = Instant::now();
    one("world", &e.world, &mut tot, &mut zt);
    one("shape", &e.shape, &mut tot, &mut zt);
    one("drowned", &e.drowned, &mut tot, &mut zt);
    one("raised", &e.raised, &mut tot, &mut zt);
    one("landchange", &e.landchange, &mut tot, &mut zt);
    one("magic", &e.magic, &mut tot, &mut zt);
    one("events", &e.events, &mut tot, &mut zt);
    one("peoples", &e.peoples, &mut tot, &mut zt);
    one("looks", &e.looks, &mut tot, &mut zt);
    one("settlements", &e.settlements, &mut tot, &mut zt);
    one("climate", &e.climate, &mut tot, &mut zt);
    one("hazards", &e.hazards, &mut tot, &mut zt);
    one("woods", &e.woods, &mut tot, &mut zt);
    one("trade", &e.trade, &mut tot, &mut zt);
    one("seafaring", &e.seafaring, &mut tot, &mut zt);
    one("economy", &e.economy, &mut tot, &mut zt);
    one("mining", &e.mining, &mut tot, &mut zt);
    one("tongues", &e.tongues, &mut tot, &mut zt);
    one("raids", &e.raids, &mut tot, &mut zt);
    one("disease", &e.disease, &mut tot, &mut zt);
    one("culture", &e.culture, &mut tot, &mut zt);
    one("realms", &e.realms, &mut tot, &mut zt);
    one("town_names", &e.town_names, &mut tot, &mut zt);
    one("comm", &e.comm, &mut tot, &mut zt);
    one("orders", &e.orders.len(), &mut tot, &mut zt);
    if std::env::var("FIELDS").is_ok() { DYN.with(|d| { let d = d.borrow(); let sum: usize = d.1.values().sum(); let stat: usize = d.0.iter().filter(|(k, _)| !d.1.contains_key(*k)).map(|(_, v)| v.0).sum();
        println!("  leaf fields that changed since the first mark: {:.2} MB raw; unchanged: {:.2} MB", sum as f64 / 1e6, stat as f64 / 1e6);
        let mut v: Vec<_> = d.1.iter().collect(); v.sort_by_key(|x| std::cmp::Reverse(*x.1)); for (k, n) in v.iter().take(45) { println!("      changed {k:34} {:>8.2} MB", **n as f64 / 1e6); } }); }
    println!("  TOTAL        {:>10.2} MB raw {:>9.2} MB deflated   (all parts {:.0} ms)", tot as f64 / 1e6, zt as f64 / 1e6, t0.elapsed().as_secs_f64() * 1000.0);
}
