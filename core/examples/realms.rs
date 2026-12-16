//! A year of the realms from a state captured by legacy/core-tests/realms.py; prints the state that comes of it.
//!     realms <scenario.toml> <histsim folder> <captured.json>

mod shared;

use std::collections::{BTreeMap, HashSet};

use histsim_core::annals::Record;
use histsim_core::bundle::Bundle;
use histsim_core::characters::{Bond, Characters, Deed, Minds, Person, ATTRIBUTES};
use histsim_core::faiths::{Faith, Hardship};
use histsim_core::names::Namer;
use histsim_core::peoples::{Conditions, People, Peoples};
use histsim_core::politics::Order;
use histsim_core::realms::{
    Blow, Coin, Command, Deeds, Felled, Folk, Naming, Now, Pending, Reach, Realm, Realms, Ruler, Sundering, Union, War,
};
use histsim_core::scenario::Scenario;
use histsim_core::settlements::Settlements;
use histsim_core::trade::Route;
use histsim_core::world::World;
use serde_json::{json, Map, Value};
use shared::{at, bools, floats, int, land, list, load_towns};

type Done = Result<(), Box<dyn std::error::Error>>;

struct Stub;

impl Namer for Stub {
    fn language(&self, species: usize, row: usize) -> i64 {
        ((species * 31 + row) % 7) as i64
    }

    fn short(&self, language: i64, meaning: &str) -> String {
        format!("{meaning}{language}")
    }

    fn compose(&self, language: i64, first: &str, second: &str) -> String {
        format!("{first}-{second}{language}")
    }

    fn person(&self, language: i64, tag: &str, year: i64, key: u64) -> (String, String) {
        (format!("P{}", key % 23), format!("{tag} {year} {language}"))
    }

    fn language_name(&self, language: i64) -> String {
        format!("tongue {language}")
    }

    fn family(&self, language: i64) -> i64 {
        language % 2
    }
}

struct Purse {
    arms: Vec<f64>,
    wealth: Vec<f64>,
    known: BTreeMap<String, Vec<bool>>,
}

impl Coin for Purse {
    fn knows(&self, place: usize, tech: &str) -> bool {
        self.known.get(tech).and_then(|x| x.get(place)).copied().unwrap_or(false)
    }

    fn arms(&self) -> &[f64] {
        &self.arms
    }

    fn wealth(&self) -> &[f64] {
        &self.wealth
    }

    fn covets(&self, a: usize, b: usize) -> (f64, Option<String>) {
        (((a * 7 + b) % 10) as f64 / 20.0, ((a + b) % 3 != 0).then(|| "iron".to_string()))
    }
}

fn text(v: &Value) -> String {
    v.as_str().unwrap_or("").to_string()
}

fn float(v: &Value) -> f64 {
    v.as_f64().unwrap_or(0.0)
}

fn maybe(v: &Value) -> Option<usize> {
    v.as_i64().and_then(|x| usize::try_from(x).ok())
}

fn whole(v: &Value) -> Vec<i64> {
    list(v).iter().map(int).collect()
}

fn places(v: &Value) -> Vec<usize> {
    list(v).iter().map(at).collect()
}

fn keyed(v: &Value) -> impl Iterator<Item = (usize, &Value)> {
    v.as_object().into_iter().flatten().map(|(k, v)| (k.parse().unwrap_or(0), v))
}

/// A regime, stance or institution as the tables hold it.
fn order(x: &Value) -> Order {
    if x["regime"].is_null() {
        return Order::default();
    }
    let pairs = |v: &Value| list(v).iter().map(|p| (int(&p[0]), text(&p[1]))).collect();
    let turn = |v: &Value| (float(&v["income"]), float(&v["expenses"]));
    Order {
        regime: text(&x["regime"]),
        stance: text(&x["stance"]),
        regime_log: pairs(&x["regime_log"]),
        stance_log: pairs(&x["stance_log"]),
        treasury: float(&x["treasury"]),
        flows: x["flows"].as_object().into_iter().flatten().map(|(k, v)| (k.clone(), float(v))).collect(),
        turn: turn(&x["turn"]),
        last: x["last"].is_object().then(|| turn(&x["last"])),
        income: float(&x["income"]),
        bankrupt: x["bankrupt"].as_bool().unwrap_or(false),
        hired: int(&x["hired"]),
        kin: list(&x["kin"]).iter().map(|k| (at(&k["realm"]), text(&k["house"]), int(&k["year"]), at(&k["ruler"]))).collect(),
        setback: int(&x["setback"]),
        broke_year: x["broke_year"].as_i64(),
        inst: list(&x["inst"]).iter().map(kind).collect(),
    }
}

/// A record's kind as the annals hold it (leaked: this check runs once).
fn kind(v: &Value) -> &'static str {
    Box::leak(text(v).into_boxed_str())
}

fn load(t: &mut Realms, s: &Value) {
    t.owner = whole(&s["owner"]);
    t.loyal = floats(&s["loyal"]);
    t.joined = whole(&s["joined"]);
    t.lost_by = whole(&s["lost_by"]);
    t.taken_by = whole(&s["taken_by"]);
    t.deposed = places(&s["deposed"]);
    t.pending = list(&s["pending"])
        .iter()
        .map(|p| Pending {
            when: int(&p[0]),
            rows: places(&p[1]),
            share: float(&p[2]),
            ravage: float(&p[3]),
            until: int(&p[4]),
        })
        .collect();
    t.shocks = keyed(&s["shocks"])
        .map(|(i, h)| (i, Blow { kept: float(&h[0]), event: int(&h[1]), worst: float(&h[2]), kind: text(&h[3]) }))
        .collect();
    t.hard = keyed(&s["hard"])
        .map(|(i, h)| {
            let hard = Hardship {
                year: int(&h[0]),
                annal: maybe(&h[1]),
                event: maybe(&h[4]),
                kind: text(&h[2]),
                share: float(&h[3]),
            };
            (i, hard)
        })
        .collect::<BTreeMap<_, _>>();
    t.seen = at(&s["seen"]);
    t.named = bools(&s["named"]);
    t.alive = bools(&s["alive"]);
    t.back = whole(&s["back"]);
    t.dead_war = float(&s["dead_war"]);
    t.realms = list(&s["realm"])
        .iter()
        .map(|x| Realm {
            name: text(&x["name"]),
            meaning: text(&x["meaning"]),
            species: at(&x["species"]),
            lang_id: int(&x["lang_id"]),
            language: x["language"].as_str().map(str::to_string),
            capital: at(&x["capital"]),
            first_capital: at(&x["first_capital"]),
            founded: int(&x["founded"]),
            ended: x["ended"].as_i64(),
            end: x["end"].as_str().map(str::to_string),
            parent: maybe(&x["parent"]),
            ruler: maybe(&x["ruler"]),
            rulers: places(&x["rulers"]),
            faith: int(&x["faith"]),
            unrest: float(&x["unrest"]),
            strains: list(&x["strains"]).iter().map(|p| (at(&p[0]), float(&p[1]), int(&p[2]))).collect(),
            renewed: int(&x["renewed"]),
            peak_towns: at(&x["peak_towns"]),
            peak_people: float(&x["peak_people"]),
            peak_year: int(&x["peak_year"]),
            towns: at(&x["towns"]),
            people: float(&x["people"]),
            share: float(&x["share"]),
            wars: places(&x["wars"]),
            titles: list(&x["titles"]).iter().map(|p| (int(&p[0]), text(&p[1]))).collect(),
            order: order(x),
            union: x["union"].as_object().map(|u| Union {
                with: at(&u["with"]),
                since: int(&u["since"]),
                senior: u["senior"].as_bool().unwrap_or(false),
                annal: maybe(&u["annal"]),
            }),
            confed: false,
        })
        .collect();
    t.rulers = list(&s["ruler"])
        .iter()
        .map(|x| {
            let (d, tr) = (&x["deeds"], &x["traits"]);
            Ruler {
                name: text(&x["name"]),
                meaning: text(&x["meaning"]),
                number: at(&x["number"]),
                realm: at(&x["realm"]),
                house: text(&x["house"]),
                born: int(&x["born"]),
                crowned: int(&x["crowned"]),
                died: x["died"].as_i64(),
                end: x["end"].as_str().map(str::to_string),
                reign_end: x["reign_end"].as_i64(),
                how: text(&x["how"]),
                traits: ["martial", "ambition", "justice", "zeal", "cruelty", "ability"].map(|k| float(&tr[k])),
                death_age: float(&x["death_age"]),
                deeds: Deeds {
                    won: int(&d["won"]),
                    lost: int(&d["lost"]),
                    sacked: int(&d["sacked"]),
                    razed: int(&d["razed"]),
                    crushed: int(&d["crushed"]),
                    wars: int(&d["wars"]),
                    joined: int(&d["joined"]),
                    capital_lost: int(&d["capital_lost"]),
                    converted: int(&d["converted"]),
                },
                epithet: x["epithet"].as_str().map(str::to_string),
                species: at(&x["species"]),
                skill: (float(&x["skill"]["rule"]), float(&x["skill"]["war"])),
                twin: maybe(&x["twin"]),
            }
        })
        .collect();
    t.wars = list(&s["war"])
        .iter()
        .map(|x| War {
            a: at(&x["a"]),
            b: at(&x["b"]),
            began: int(&x["began"]),
            ended: x["ended"].as_i64(),
            annal: at(&x["annal"]),
            turns: int(&x["turns"]),
            won: int(&x["won"]),
            lost: int(&x["lost"]),
            taken: places(&x["taken"]),
            dead: float(&x["dead"]),
            outcome: x["outcome"].as_str().map(str::to_string),
            why: list(&x["why"]).iter().map(text).collect(),
            hired: places(&x["hired"]),
        })
        .collect();
    t.belief.faiths = list(&s["faith"])
        .iter()
        .map(|f| Faith {
            name: text(&f["name"]),
            worships: text(&f["worships"]),
            founded: int(&f["founded"]),
            origin: at(&f["origin"]),
            row: at(&f["row"]),
            prophet: text(&f["prophet"]),
            prophet_meaning: text(&f["prophet_meaning"]),
            species: at(&f["species"]),
            parent: maybe(&f["parent"]),
            zeal: float(&f["zeal"]),
            ended: f["ended"].as_i64(),
            towns: at(&f["towns"]),
            peak: at(&f["peak"]),
            language: text(&f["language"]),
        })
        .collect();
    t.belief.held = list(&s["held"]).iter().map(|v| int(v) as i32).collect();
    t.belief.since = list(&s["since"]).iter().map(|v| int(v) as i32).collect();
    for r in list(&s["annals"]) {
        t.annals.add(Record {
            year: int(&r[0]),
            kind: kind(&r[1]),
            settlements: places(&r[2]),
            realms: places(&r[3]),
            figures: r[4].clone(),
            ..Default::default()
        });
    }
}

fn pair(k: &str) -> (usize, usize) {
    let (a, b) = k.split_once(':').unwrap_or_default();
    (a.parse().unwrap_or(0), b.parse().unwrap_or(0))
}

fn load_people(c: &mut Characters, s: &Value) {
    c.people = list(&s["people"])
        .iter()
        .map(|x| Person {
            name: text(&x["name"]),
            meaning: text(&x["meaning"]),
            species: at(&x["species"]),
            calling: text(&x["calling"]),
            place: at(&x["place"]),
            row: at(&x["row"]),
            realm: maybe(&x["realm"]),
            born: int(&x["born"]),
            died: x["died"].as_i64(),
            death_age: float(&x["death_age"]),
            attrs: ATTRIBUTES.map(|a| int(&x["attrs"][a])),
            traits: list(&x["traits"]).iter().map(text).collect(),
            deeds: list(&x["deeds"])
                .iter()
                .map(|d| Deed {
                    year: int(&d["year"]),
                    kind: text(&d["kind"]),
                    text: text(&d["text"]),
                    annal: maybe(&d["annal"]),
                    weight: float(&d["weight"]),
                })
                .collect(),
            score: float(&x["score"]),
            ruler: maybe(&x["ruler"]),
            male: x["sex"] == "m",
            home: text(&x["home"]),
            skill: x["skill"].as_object().into_iter().flatten().map(|(k, v)| (k.clone(), float(v))).collect(),
            heir_of: maybe(&x["heir_of"]),
            house: text(&x["house"]),
            was: x["was"].as_str().map(str::to_string),
        })
        .collect();
    for cid in 0..c.people.len() {
        c.enthroned(cid);
    }
    c.bonds = s["bonds"]
        .as_object()
        .into_iter()
        .flatten()
        .map(|(k, b)| {
            let bond = Bond { v: float(&b["v"]), why: list(&b["why"]).iter().map(text).collect(), kin: b["kin"].as_i64() };
            (pair(k), bond)
        })
        .collect();
    c.grudge = s["grudge"].as_object().into_iter().flatten().map(|(k, v)| (pair(k), float(v))).collect();
    c.cursor = at(&s["cursor"]);
    c.marry_cursor = at(&s["marry_cursor"]);
    c.hero_power = keyed(&s["hero_power"]).map(|(k, v)| (k, float(v))).collect();
}

fn dump_people(c: &Characters) -> Value {
    let people: Vec<Value> = c
        .people
        .iter()
        .enumerate()
        .map(|(i, x)| {
            let attrs: Map<String, Value> =
                ATTRIBUTES.iter().zip(x.attrs).map(|(k, v)| (k.to_string(), json!(v))).collect();
            let deeds: Vec<Value> = x
                .deeds
                .iter()
                .map(|d| json!({"year": d.year, "kind": d.kind, "text": d.text, "annal": d.annal, "weight": d.weight}))
                .collect();
            let mut out = json!({"id": i, "name": x.name, "meaning": x.meaning, "species": x.species,
                "calling": x.calling, "place": x.place, "row": x.row, "realm": x.realm, "born": x.born,
                "died": x.died, "death_age": x.death_age, "attrs": attrs, "traits": x.traits, "deeds": deeds,
                "score": x.score, "ruler": x.ruler, "sex": if x.male { "m" } else { "f" }, "key": i * 7919 + 13,
                "home": x.home});
            if !x.skill.is_empty() {
                out["skill"] = json!(x.skill);
            }
            if let Some(r) = x.heir_of {
                out["heir_of"] = json!(r);
            }
            if !x.house.is_empty() {
                out["house"] = json!(x.house);
            }
            if let Some(was) = &x.was {
                out["was"] = json!(was);
            }
            out
        })
        .collect();
    let bonds: Map<String, Value> = c
        .bonds
        .iter()
        .map(|(k, b)| {
            let mut out = json!({"v": b.v, "why": b.why});
            if let Some(year) = b.kin {
                out["kin"] = json!(year);
            }
            (format!("{}:{}", k.0, k.1), out)
        })
        .collect();
    let by = |m: &BTreeMap<usize, f64>| -> Map<String, Value> {
        m.iter().map(|(k, v)| (k.to_string(), json!(v))).collect()
    };
    let grudge: Map<String, Value> =
        c.grudge.iter().map(|(k, v)| (format!("{}:{}", k.0, k.1), json!(v))).collect();
    json!({"people": people, "bonds": bonds, "grudge": grudge, "hero_power": by(&c.hero_power),
           "healers": by(&c.healers), "cursor": c.cursor, "marry_cursor": c.marry_cursor})
}

fn shocks(t: &Realms) -> Value {
    t.shocks
        .iter()
        .map(|(i, h)| (i.to_string(), json!([h.kept, h.event, h.worst, h.kind])))
        .collect::<Map<_, _>>()
        .into()
}

fn pending(t: &Realms) -> Value {
    t.pending.iter().map(|p| json!([p.when, p.rows, p.share, p.ravage, p.until])).collect::<Vec<_>>().into()
}

fn dump(t: &Realms) -> Value {
    let realms: Vec<Value> = t
        .realms
        .iter()
        .enumerate()
        .map(|(i, x)| {
            let mut out = json!({"id": i, "name": x.name, "meaning": x.meaning, "species": x.species, "lang_id": x.lang_id,
                   "language": x.language, "capital": x.capital, "first_capital": x.first_capital,
                   "founded": x.founded, "ended": x.ended, "end": x.end, "parent": x.parent, "ruler": x.ruler,
                   "rulers": x.rulers, "faith": x.faith, "unrest": x.unrest, "strains": x.strains,
                   "renewed": x.renewed, "peak_towns": x.peak_towns, "peak_people": x.peak_people,
                   "peak_year": x.peak_year, "towns": x.towns, "people": x.people, "share": x.share, "wars": x.wars,
                   "titles": x.titles});
            let o = &x.order;
            if !o.regime.is_empty() {
                let turn = |t: (f64, f64)| json!({"income": t.0, "expenses": t.1});
                let kin: Vec<Value> =
                    o.kin.iter().map(|k| json!({"realm": k.0, "house": k.1, "year": k.2, "ruler": k.3})).collect();
                let union = x.union.as_ref().map(
                    |u| json!({"with": u.with, "since": u.since, "senior": u.senior, "annal": u.annal}),
                );
                let more = json!({"regime": o.regime, "stance": o.stance, "regime_log": o.regime_log,
                    "stance_log": o.stance_log, "treasury": o.treasury, "flows": o.flows, "turn": turn(o.turn),
                    "income": o.income, "bankrupt": o.bankrupt, "hired": o.hired, "kin": kin, "setback": o.setback,
                    "broke_year": o.broke_year, "inst": o.inst, "union": union});
                for (k, v) in more.as_object().into_iter().flatten() {
                    out[k] = v.clone();
                }
                if let Some(last) = o.last {
                    out["last"] = turn(last);
                }
            }
            out
        })
        .collect();
    let rulers: Vec<Value> = t
        .rulers
        .iter()
        .enumerate()
        .map(|(i, x)| {
            let d = &x.deeds;
            let tr = x.traits;
            let mut out = json!({
                "id": i, "name": x.name, "meaning": x.meaning, "number": x.number, "realm": x.realm,
                "house": x.house, "born": x.born, "crowned": x.crowned, "died": x.died, "end": x.end, "how": x.how,
                "traits": {"martial": tr[0], "ambition": tr[1], "justice": tr[2], "zeal": tr[3], "cruelty": tr[4],
                           "ability": tr[5]},
                "death_age": x.death_age,
                "deeds": {"won": d.won, "lost": d.lost, "sacked": d.sacked, "razed": d.razed, "crushed": d.crushed,
                          "wars": d.wars, "joined": d.joined, "capital_lost": d.capital_lost,
                          "converted": d.converted},
                "epithet": x.epithet, "species": x.species, "skill": {"rule": x.skill.0, "war": x.skill.1},
            });
            if let Some(year) = x.reign_end {
                out["reign_end"] = json!(year);
            }
            if let Some(twin) = x.twin {
                out["twin"] = json!(twin);
            }
            out
        })
        .collect();
    let wars: Vec<Value> = t
        .wars
        .iter()
        .enumerate()
        .map(|(i, x)| {
            let mut out = json!({"id": i, "a": x.a, "b": x.b, "began": x.began, "ended": x.ended, "annal": x.annal,
                   "turns": x.turns, "won": x.won, "lost": x.lost, "taken": x.taken, "dead": x.dead,
                   "outcome": x.outcome, "why": x.why});
            if !x.hired.is_empty() {
                out["hired"] = json!(x.hired);
            }
            out
        })
        .collect();
    let faiths: Vec<Value> = t
        .belief
        .faiths
        .iter()
        .enumerate()
        .map(|(i, f)| {
            json!({"id": i, "name": f.name, "meaning": f.worships, "worships": f.worships, "founded": f.founded,
                   "origin": f.origin, "row": f.row, "prophet": f.prophet, "prophet_meaning": f.prophet_meaning,
                   "species": f.species, "parent": f.parent, "zeal": f.zeal, "ended": f.ended, "towns": f.towns,
                   "peak": f.peak, "language": f.language})
        })
        .collect();
    let hard: Map<String, Value> = t
        .hard
        .iter()
        .map(|(i, h)| (i.to_string(), json!([h.year, h.annal, h.kind, h.share, h.event])))
        .collect();
    json!({
        "owner": t.owner, "loyal": t.loyal, "joined": t.joined, "lost_by": t.lost_by, "taken_by": t.taken_by,
        "deposed": t.deposed, "pending": pending(t), "shocks": shocks(t), "hard": hard, "seen": t.seen,
        "named": t.named, "alive": t.alive, "back": t.back, "dead_war": t.dead_war, "realm": realms,
        "ruler": rulers, "war": wars, "faith": faiths, "held": t.belief.held, "since": t.belief.since,
    })
}

fn towns_state(s: &Settlements) -> Value {
    let t = &s.towns;
    let fell: Vec<Value> = t
        .iter()
        .map(|t| match &t.fell {
            None => Value::Null,
            Some(f) => {
                // (only what the realms read of it)
                json!({"year": f.year, "cause": f.cause, "peak": f.peak, "peak_year": f.peak_year})
            }
        })
        .collect();
    json!({
        "size": t.iter().map(|t| t.size).collect::<Vec<_>>(),
        "abandoned": t.iter().map(|t| t.abandoned).collect::<Vec<_>>(),
        "resettled": t.iter().map(|t| t.resettled).collect::<Vec<_>>(),
        "blight": t.iter().map(|t| t.blight).collect::<Vec<_>>(),
        "fell": fell,
    })
}

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("realms <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let seed = scenario.time.seed;
    let folk: Vec<Folk> = scenario
        .species
        .iter()
        .map(|s| Folk {
            warlike: s.warlike,
            found_size: s.found_size,
            found_farming: s.found_farming,
            unity: s.unity,
            span: s.span,
            lifespan: s.lifespan,
            affinity: s.magic_affinity,
        })
        .collect();
    let k = &scenario.kingdoms;
    let mut t = Realms::new(&world, seed, k.enabled, k.rate, k.war, scenario.magic.enabled, k.enabled && k.faiths, folk);
    load(&mut t, &given["state"]);
    if !given["people"].is_null() {
        let species = &scenario.species;
        let mut c = Characters::new(
            seed,
            given["people"]["rate"].as_f64().unwrap_or(1.0),
            species.iter().map(|s| s.lifespan).collect(),
            species.iter().map(|s| s.magic_affinity).collect(),
            scenario.magic.enabled,
        );
        load_people(&mut c, &given["people"]);
        t.characters = Some(c);
    }
    let mut towns = Settlements::new(&bundle, &world, &scenario, seed);
    load_towns(&mut towns, &given["towns"]);
    let year = int(&given["year"]);
    let pop = floats(&given["pop"]);

    if given["what"] == "pressures" {
        let c = &given["cond"];
        let mut cond = Conditions::usual(scenario.species.len(), world.size);
        cond.death = floats(&c["death"]);
        cond.farm_factor = floats(&c["farm"]);
        cond.wild_factor = floats(&c["wild"]);
        cond.species_death = (!c["species_death"].is_null()).then(|| floats(&c["species_death"]));
        let reaches: Vec<Reach> = list(&given["reaches"])
            .iter()
            .map(|r| Reach {
                event: at(&r["event"]),
                kind: text(&r["kind"]),
                rows: places(&r["rows"]),
                weight: floats(&r["weight"]),
                path: places(&r["path"]).into_iter().collect::<HashSet<_>>(),
                everywhere: r["everywhere"].as_bool().unwrap_or(false),
            })
            .collect();
        let (kill, harm) = t.pressures(year, &mut cond, &pop, &towns, &reaches);
        println!(
            "{}",
            json!({"cond": {"death": cond.death, "farm": cond.farm_factor, "wild": cond.wild_factor,
                            "species_death": cond.species_death},
                   "pending": pending(&t), "shocks": shocks(&t), "kill": kill, "harm": harm})
        );
        return Ok(());
    }

    let farming: Vec<f32> = floats(&given["farming"]).into_iter().map(|x| x as f32).collect();
    let tech: Vec<u8> = floats(&given["tech"]).into_iter().map(|x| x as u8).collect();
    let mut comm: Vec<i32> = whole(&given["comm"]).into_iter().map(|x| x as i32).collect();
    let below = (!given["below"].is_null()).then(|| floats(&given["below"]));
    let mut peoples = Peoples::new(&world, &scenario, seed);
    peoples.load(People {
        pop: pop.clone(),
        farming: farming.clone(),
        tech,
        farmed_since: vec![-1; pop.len()],
        soil: floats(&given["soil"]),
        hearths: Vec::new(),
        year,
    });
    t.politics = given["politics"].as_f64();
    let routes: Vec<Route> = list(&given["routes"])
        .iter()
        .map(|r| Route { a: at(&r[0]), b: at(&r[1]), sea: r[2].as_bool().unwrap_or(false),
                         flow: float(&r[3]), ..Default::default() })
        .collect();
    let territory: Vec<Option<usize>> = list(&given["territory"]).iter().map(maybe).collect();
    let names: Vec<Option<Naming>> = list(&given["names"])
        .iter()
        .map(|n| {
            (!n.is_null()).then(|| Naming {
                year: int(&n["year"]),
                name: text(&n["name"]),
                meaning: n["meaning"].clone(),
                language: n["language"].clone(),
            })
        })
        .collect();
    let events: Vec<String> = list(&given["events"]).iter().map(text).collect();
    let event_name = |e: usize| events.get(e).cloned();
    let magic = given["magic"].as_array().map(|_| floats(&given["magic"]));
    let purse = given["coin"]
        .as_object()
        .map(|c| Purse {
            arms: floats(&c["arms"]),
            wealth: floats(&c["wealth"]),
            known: c["known"].as_object().into_iter().flatten().map(|(k, v)| (k.clone(), bools(v))).collect(),
        });
    let defence = |row: usize, _: &[f64]| 1.0 + (row % 7) as f64 / 20.0;
    let w = &given["woods"];
    let need = floats(&w["need"]);
    let wooded = bools(&w["wooded"]);
    let cleared: Vec<f32> = floats(&w["cleared"]).into_iter().map(|x| x as f32).collect();
    let told: BTreeMap<(usize, usize), usize> =
        list(&w["told"]).iter().map(|x| ((at(&x[0]), at(&x[1])), at(&x[2]))).collect();
    let told_of = |realm: usize, species: usize| told.get(&(realm, species)).copied();
    let commands: Vec<Command> = list(&given["commands"])
        .iter()
        .map(|c| match c["type"].as_str() {
            Some("unrest") => Command::Unrest { realm: at(&c["realm"]), amount: float(&c["amount"]) },
            Some("war") => Command::War { realm: at(&c["realm"]), against: at(&c["against"]) },
            _ => Command::Prophet { settlement: at(&c["settlement"]) },
        })
        .collect();
    let before = t.annals.log.len();
    let mut now = Now {
        peoples: &mut peoples,
        comm: &mut comm,
        below: below.as_deref(),
        towns: &mut towns,
        trade: Some((&routes, &territory)),
        names: &names,
        event_name: &event_name,
        magic: magic.as_deref(),
        coin: purse.as_ref().map(|p| p as &dyn Coin),
        walls: given["walls"].as_bool().unwrap_or(false).then_some(&defence as &dyn Fn(usize, &[f64]) -> f64),
        woods: (!w.is_null())
            .then(|| Felled { need: &need, wooded: &wooded, cleared: &cleared, told: &told_of }),
        namer: &Stub,
    };
    t.step(&world, year, &mut now, &commands);
    let people = &given["people"];
    let mut ferment: Vec<i32> = floats(&people["ferment"]).into_iter().map(|x| x as i32).collect();
    let mut patron = BTreeMap::new();
    let recent: Vec<(usize, usize, u8)> =
        list(&people["recent"]).iter().map(|x| (at(&x[0]), at(&x[1]), 0)).collect();
    let since: Vec<Vec<i32>> = list(&people["since"])
        .iter()
        .map(|x| floats(x).into_iter().map(|v| v as i32).collect())
        .collect();
    let techs: Vec<String> = list(&people["techs"]).iter().map(text).collect();
    let tech_name = |t: usize| techs[t].clone();
    if t.characters.is_some() {
        let minds = purse.as_ref().map(|p| Minds {
            wealth: &p.wealth,
            ferment: &mut ferment,
            recent: &recent,
            since: &since,
            tech_name: &tech_name,
            patron: &mut patron,
        });
        t.characters_turn(&world, year, &mut now, minds);
    }

    // towns lost within the year, and land sinking
    let gone: Vec<usize> = (0..now.towns.towns.len())
        .filter(|&i| now.towns.towns[i].living())
        .step_by(17)
        .collect();
    for &i in &gone {
        let cause = histsim_core::settlements::Cause {
            kind: "quake".to_string(),
            event: Some(-1),
            annal: Some(-1),
            realm: None,
            from: None,
        };
        now.towns.destroy(i, year, &cause, "destroyed");
    }
    t.fell_now(&world, year, &gone, &mut now);
    let rows: Vec<usize> = (0..territory.len()).filter(|&r| territory[r].is_some()).step_by(29).collect();
    let note = Sundering {
        event: 0,
        how: "sunk".to_string(),
        rows,
        towns: gone.iter().take(3).copied().collect(),
        name: "the Sinking".to_string(),
        fled: json!(12),
        deaths: json!(0),
    };
    t.sundered(&world, year, &[note], Some(&territory));

    let mut out = dump(&t);
    out["annals"] = t.annals.log[before..]
        .iter()
        .map(|r| {
            let figures = if r.figures.is_null() { json!({}) } else { r.figures.clone() };
            json!([r.year, r.kind, r.realms, r.rulers, r.faiths, r.settlements, r.causes, r.events, r.why, figures])
        })
        .collect::<Vec<_>>()
        .into();
    out["towns"] = towns_state(now.towns);
    out["contacts"] = t.contacts(now.comm, now.towns).iter().map(|c| json!([c.0, c.1, c.2])).collect::<Vec<_>>().into();
    out["pop"] = json!(now.peoples.people.pop);
    out["comm"] = json!(now.comm);
    if t.politics.is_some() {
        let n = now.towns.towns.len();
        let law = |p: usize| purse.as_ref().is_some_and(|c| c.knows(p, "code-of-law"));
        let sizes: Vec<f64> = now.towns.towns.iter().map(|t| t.size).collect();
        let hops: Vec<(usize, usize)> = routes.iter().map(|r| (r.a, r.b)).collect();
        out["effects"] = json!({
            "learn": t.place_effect(|m| m.learn, n, &law), "trade": t.place_effect(|m| m.trade, n, &law),
            "growth": t.place_effect(|m| m.growth, n, &law), "farm": t.place_effect(|m| m.farm, n, &law),
            "wealth": t.place_effect(|m| m.wealth, n, &law),
        });
        out["pull"] = json!(t.capital_pull(&sizes));
        out["hops"] = json!(t.hop_factor(&hops, &law));
    }
    if let Some(c) = &t.characters {
        out["people"] = dump_people(c);
        let patron: Map<String, Value> = patron.iter().map(|(k, v)| (k.to_string(), json!(v))).collect();
        out["learning"] = json!({"ferment": ferment, "patron": patron});
    }
    println!("{out}");
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = run(&args) {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
