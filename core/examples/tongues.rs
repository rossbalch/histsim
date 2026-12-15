//! A year of the languages from a state captured by legacy/core-tests/tongues.py; prints the state that comes of it.
//!     tongues <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::foundations::Library;
use histsim_core::scenario::Scenario;
use histsim_core::sounds::{Change, Rule};
use histsim_core::names::Namer;
use histsim_core::spoken::Spoken;
use histsim_core::wider::{Origin, Wider};
use histsim_core::grammar::{self, Grammar, Said};
use histsim_core::tongues::{Active, Community, Folk, Language, Lexicon, Name, Speech, Taken, Tongues, Traits, M};
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, bools, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn word(v: &Value) -> Vec<u8> {
    v.as_str().unwrap_or("").chars().map(|c| c as u32 as u8).collect()
}

fn text(word: &[u8]) -> String {
    word.iter().map(|&b| b as char).collect()
}

fn whole(v: &Value) -> Vec<i64> {
    list(v).iter().map(int).collect()
}

fn sparse(v: &Value) -> Vec<i64> {
    let mut out = vec![0; M];
    for (i, x) in list(&v[0]).iter().zip(list(&v[1])) {
        out[at(i)] = int(x);
    }
    out
}

fn keyed(v: &Value) -> impl Iterator<Item = (usize, &Value)> {
    v.as_object().into_iter().flatten().map(|(k, v)| (k.parse().unwrap_or(0), v))
}

fn found(v: &Value) -> Option<usize> {
    usize::try_from(v.as_i64().unwrap_or(-1)).ok()
}

fn taken(v: &Value) -> Taken {
    let kind = v["k"].as_str().unwrap_or("");
    if kind == "word" {
        return Taken::Word { m: at(&v["m"]), root: int(&v["root"]) };
    }
    let sounds = |v: &Value| -> Vec<usize> { list(v).iter().map(at).collect() };
    let items = |v: &Value| -> Vec<Option<Vec<usize>>> {
        list(v).iter().map(|x| (!x.is_string()).then(|| sounds(x))).collect()
    };
    let change = match kind {
        "sub" => Change::Sub(
            list(&v["map"]).iter().map(|p| (at(&p[0]), usize::try_from(int(&p[1])).ok())).collect(),
        ),
        "ins" => Change::Ins(at(&v["s"])),
        "seq" => Change::Seq(sounds(&v["from"]), sounds(&v["to"])),
        _ => Change::Degem(sounds(&v["c"])),
    };
    Taken::Sound(Rule { change, left: items(&v["L"]), right: items(&v["R"]), template: "" })
}

fn load(t: &mut Tongues, given: &Value) {
    let s = &given["state"];
    t.year = int(&s["year"]);
    t.next_root = int(&s["next_root"]);
    t.next_change = at(&s["next_change"]);
    t.next_loan = int(&s["next_loan"]);
    t.trade = list(&s["trade"])
        .iter()
        .map(|x| (x[0].as_f64().unwrap() as usize, x[1].as_f64().unwrap() as usize, x[2].as_f64().unwrap()))
        .collect();
    t.loan_log = histsim_core::tongues::LoanLog(list(&s["loan_log"]).iter().map(|r| std::array::from_fn(|i| int(&r[i]))).collect());
    let (cells, area, speakers) = (whole(&s["c_cells"]), floats(&s["c_area"]), floats(&s["c_speakers"]));
    let (parent, born, died) = (whole(&s["c_parent"]), whole(&s["c_born"]), whole(&s["c_died"]));
    let (lang, head) = (whole(&s["c_lang"]), whole(&s["c_head"]));
    t.comms = whole(&s["c_species"])
        .iter()
        .enumerate()
        .map(|(c, &species)| Community {
            species: species as usize,
            parent: parent[c],
            born: born[c],
            died: died[c],
            lang: lang[c],
            head: head[c],
            cells: cells[c],
            area: area[c],
            speakers: speakers[c],
        })
        .collect();
    t.living = keyed(&s["lex"])
        .map(|(c, lex)| {
            let key = c.to_string();
            let tr = &s["traits"][&key];
            let speech = Speech {
                lex: word(lex),
                roots: whole(&s["roots"][&key]),
                loan: sparse(&s["loan"][&key]),
                adopted: list(&s["adopted"][&key]).iter().map(at).collect(),
                traits: Traits {
                    coda: tr["coda"].as_f64().unwrap_or(0.0),
                    cluster: tr["cluster"].as_f64().unwrap_or(0.0),
                    head_first: tr["head_first"].as_bool().unwrap_or(false),
                    f: found(&tr["f"]),
                    length: tr["length"].as_f64().unwrap_or(0.0),
                    reach: tr["reach"].as_f64(),
                },
            };
            (c, speech)
        })
        .collect();
    t.changes = keyed(&s["changes"])
        .map(|(x, c)| (x, Active { rule: taken(&c["rule"]), born: int(&c["born"]), origin: at(&c["origin"]) }))
        .collect();
    t.change_log = list(&s["change_log"])
        .iter()
        .map(|r| (int(&r[0]), at(&r[1]), at(&r[2]), r[3].as_str().unwrap_or("").to_string()))
        .collect();
    let (change, year) = (whole(&s["h_change"]), whole(&s["h_year"]));
    t.history = whole(&s["h_prev"]).iter().enumerate().map(|(i, &p)| (p, change[i] as usize, year[i])).collect();
    t.rules = keyed(&s["rules"]).map(|(x, r)| (x, taken(r))).collect();
    let (names, died) = (list(&s["l_name"]), whole(&s["l_died"]));
    t.languages = names
        .iter()
        .enumerate()
        .map(|(l, name)| Language {
            name: name.as_str().unwrap_or("").to_string(),
            parent: int(&s["l_parent"][l]),
            born: int(&s["l_born"][l]),
            died: died[l],
            species: at(&s["l_species"][l]),
            speakers: s["l_speakers"][l].as_f64().unwrap_or(0.0),
            anchor: int(&s["l_anchor"][l]),
            found: found(&s["l_found"][l]),
        })
        .collect();
    t.snapshot = keyed(&s["l_snapshot"])
        .map(|(l, v)| (l, (word(&v[0]), whole(&v[1]), sparse(&v[2])) as Lexicon))
        .collect();
    t.born_words = keyed(&s["l_origin"]).map(|(l, v)| (l, word(v))).collect();
    t.born_roots = keyed(&s["l_origin_roots"]).map(|(l, v)| (l, whole(v))).collect();
    t.name_of = list(&s["name_of"]).iter().flat_map(|row| whole(row)).collect();
    t.had = list(&s["had"]).iter().flat_map(|row| bools(row)).collect();
    t.names = list(&s["n_form"])
        .iter()
        .enumerate()
        .map(|(n, form)| Name {
            form: word(form),
            meaning: s["n_meaning"][n].as_str().unwrap_or("").to_string(),
            given: int(&s["n_given"][n]),
            lang: int(&s["n_lang"][n]),
            original: word(&s["n_original"][n]),
            dormant: int(&s["n_dormant"][n]),
            found: found(&s["n_found"][n]),
        })
        .collect();
    let crossable = s.get("crossable").map(bools);
    t.set_crossable(crossable);
}

fn dump(t: &Tongues, comm: &[i64]) -> Value {
    let lexicons = |f: &dyn Fn(&Speech) -> Value| -> Value {
        t.living.iter().map(|(c, x)| (c.to_string(), f(x))).collect::<serde_json::Map<_, _>>().into()
    };
    let said = |r: &Taken| -> String {
        match r {
            Taken::Sound(rule) => rule.describe(),
            Taken::Word { m, root } => format!("word {m} {root}"),
        }
    };
    let comms: Vec<Value> = t
        .comms
        .iter()
        .map(|c| json!([c.species, c.parent, c.born, c.died, c.lang, c.head, c.cells, c.area, c.speakers]))
        .collect();
    let languages: Vec<Value> = t
        .languages
        .iter()
        .map(|l| {
            json!([l.name, l.parent, l.born, l.died, l.species, l.speakers, l.anchor,
                   l.found.map_or(-1, |f| f as i64)])
        })
        .collect();
    let names: Vec<Value> = t
        .names
        .iter()
        .map(|n| {
            json!([text(&n.form), n.meaning, n.given, n.lang, text(&n.original), n.dormant,
                   n.found.map_or(-1, |f| f as i64)])
        })
        .collect();
    json!({
        "next": [t.next_root, t.next_change as i64, t.next_loan],
        "comm": comm,
        "comms": comms,
        "lex": lexicons(&|x| json!(text(&x.lex))),
        "roots": lexicons(&|x| json!(x.roots)),
        "loan": lexicons(&|x| json!(x.loan)),
        "adopted": lexicons(&|x| json!(x.adopted)),
        "reach": lexicons(&|x| json!(x.traits.reach.unwrap_or(-1.0))),
        "changes": t.changes.iter()
            .map(|(x, c)| json!([x, c.born, c.origin, said(&c.rule)])).collect::<Vec<_>>(),
        "change_log": t.change_log,
        "history": t.history.iter().map(|h| json!([h.0, h.1, h.2])).collect::<Vec<_>>(),
        "rules": t.rules.keys().collect::<Vec<_>>(),
        "languages": languages,
        "snapshot": t.snapshot.iter()
            .map(|(l, v)| json!([l, text(&v.0), v.1, v.2])).collect::<Vec<_>>(),
        "born": t.born_words.iter().map(|(l, v)| json!([l, text(v)])).collect::<Vec<_>>(),
        "name_of": t.name_of,
        "names": names,
        "loan_log": t.loan_log.0,
    })
}

fn text_of(w: &[u8]) -> String {
    w.iter().map(|&b| b as char).collect()
}

fn tell(how: &Origin) -> Value {
    match how {
        Origin::Old => json!(["old"]),
        Origin::New(year) => json!(["new", year]),
        Origin::Compound(year, parts) => json!(["compound", year, parts]),
        Origin::Loan(year, from) => json!(["loan", year, from]),
        Origin::Apart(before, with) => json!(["told apart", tell(before), with]),
    }
}

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("tongues <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let data = std::path::Path::new(folder).join("core/data/foundations.json");
    let library = Library::new(serde_json::from_str(&std::fs::read_to_string(data)?)?)?;
    let folk: Vec<Folk> = scenario
        .species
        .iter()
        .map(|s| Folk {
            id: s.id.clone(),
            sounds: s.sounds.clone(),
            foundations: s.foundations.clone(),
            lifespan: s.lifespan,
        })
        .collect();
    let all = bundle.f32s("lake_fraction");
    let lake: Vec<f64> = world.cells.iter().map(|&c| all[c as usize] as f64).collect();
    let mut tongues = Tongues::new(&world, &lake, &library, scenario.time.seed, &scenario.languages, &folk)?;
    let drawn: Vec<Vec<String>> = list(&given["state"]["species_languages"])
        .iter()
        .map(|s| list(s).iter().filter_map(|x| x.as_str().map(str::to_string)).collect())
        .collect();
    tongues.set_foundations(&folk, &drawn)?;
    load(&mut tongues, &given);
    // (the marks of the land as it was when the languages first saw it, as Python keeps them)
    let mut comm = whole(&given["comm"]);
    let year = int(&given["year"]);
    tongues.step(&world, year, &floats(&given["pop"]), &mut comm);
    let mut out = dump(&tongues, &comm);
    let tongue = tongues.languages.iter().rposition(|l| l.died < 0).unwrap_or(0);
    out["asked"] = json!([
        tongues.name_word(tongue, "fire"),
        tongues.name_compound(tongue, "big", "mountain"),
        tongues.person_name(tongue, "sun", "stone", 0.3, 0.7),
        tongues.person_name(tongue, "moon", "horn", 0.9, 0.2),
    ]);
    let marks: Vec<i32> = comm.iter().map(|&c| c as i32).collect();
    let spoken = Spoken::new(&tongues, &marks, world.size, scenario.time.seed);
    let mut named = Vec::new();
    for (k, row) in (0..world.size).step_by(97).enumerate() {
        let language = spoken.language(k % folk.len(), row);
        named.push(json!([language, spoken.person(language, "realms.ruler_name", year, k as u64),
                          spoken.short(language, "stone"), spoken.compose(language, "red", "river"),
                          spoken.language_name(language), spoken.family(language)]));
    }
    out["named"] = json!(named);
    let living: Vec<usize> = (0..tongues.languages.len()).collect();
    let mut wider = Wider::new(&tongues);
    let mut words = Vec::new();
    for &l in living.iter().step_by(living.len().div_ceil(8)) {
        let said: Vec<Value> =
            wider.lexicon(l).iter().map(|(w, how)| json!([text_of(w), tell(how)])).collect();
        words.push(json!([l, said]));
    }
    out["wider"] = json!(words);
    let mut wider = Wider::new(&tongues);
    let mut grammars = Vec::new();
    for l in 0..tongues.languages.len() {
        let g = Grammar::new(&tongues, &mut wider, l)?;
        let said = |s: Said| json!([s.text, s.words, s.gloss]);
        let sayings: Vec<Value> = g.sayings(&tongues).into_iter().map(|(_, s)| s.map(said).unwrap_or(Value::Null))
            .collect();
        let tried: Vec<Value> = list(&given["sentences"])
            .iter()
            .map(|x| match grammar::parse(x.as_str().unwrap_or("")) {
                Ok(c) => said(g.say(&tongues, &c)),
                Err(e) => json!(e),
            })
            .collect();
        let markers: Vec<String> = g.markers.iter().map(|m| text_of(m)).collect();
        grammars.push(json!([g.traits, g.adjective_last, markers, g.describe(), sayings, tried]));
    }
    out["grammar"] = json!(grammars);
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
