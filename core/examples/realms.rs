//! A year of the realms from a state captured by core/tests/realms.py; prints the state that comes of it.
//!     realms <scenario.toml> <histsim folder> <captured.json>

mod shared;

use std::collections::{BTreeMap, HashSet};

use histsim_core::annals::Record;
use histsim_core::bundle::Bundle;
use histsim_core::faiths::{Faith, Hardship};
use histsim_core::names::Namer;
use histsim_core::peoples::Conditions;
use histsim_core::realms::{
    Blow, Coin, Command, Deeds, Felled, Folk, Naming, Now, Pending, Reach, Realm, Realms, Ruler, Sundering, War,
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
}

impl Coin for Purse {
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
        t.annals.add(Record { year: int(&r[0]), kind: kind(&r[1]), settlements: places(&r[2]), ..Default::default() });
    }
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
            json!({"id": i, "name": x.name, "meaning": x.meaning, "species": x.species, "lang_id": x.lang_id,
                   "language": x.language, "capital": x.capital, "first_capital": x.first_capital,
                   "founded": x.founded, "ended": x.ended, "end": x.end, "parent": x.parent, "ruler": x.ruler,
                   "rulers": x.rulers, "faith": x.faith, "unrest": x.unrest, "strains": x.strains,
                   "renewed": x.renewed, "peak_towns": x.peak_towns, "peak_people": x.peak_people,
                   "peak_year": x.peak_year, "towns": x.towns, "people": x.people, "share": x.share, "wars": x.wars,
                   "titles": x.titles})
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
            out
        })
        .collect();
    let wars: Vec<Value> = t
        .wars
        .iter()
        .enumerate()
        .map(|(i, x)| {
            json!({"id": i, "a": x.a, "b": x.b, "began": x.began, "ended": x.ended, "annal": x.annal,
                   "turns": x.turns, "won": x.won, "lost": x.lost, "taken": x.taken, "dead": x.dead,
                   "outcome": x.outcome, "why": x.why})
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
    let comm = whole(&given["comm"]);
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
        .map(|c| Purse { arms: floats(&c["arms"]), wealth: floats(&c["wealth"]) });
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
        pop: &pop,
        farming: &farming,
        tech: &tech,
        comm: &comm,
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
    t.fell_now(year, &gone, &mut now);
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
    out["contacts"] = t.contacts(&comm, now.towns).iter().map(|c| json!([c.0, c.1, c.2])).collect::<Vec<_>>().into();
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
