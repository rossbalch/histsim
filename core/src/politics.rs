//! Politics: how a realm is ruled inside (its regime), how it behaves outside (its stance), and what it costs (a
//! treasury) (legacy/python/histsim/sim/politics.py, where the rules are told; docs/reference/politics-design.md). Everything is
//! data: a new regime or stance is a new row.

use std::collections::BTreeMap;

use serde_json::json;

use crate::annals::Record;
use crate::maths::{exp, pow};
use crate::realms::{km, round_to, whole, Now, Realms, EVERY};
use crate::rng::Draws;
use crate::world::World;

/// How much likelier the order a realm has is than a new one. (politics.py also names a stronger one for stances,
/// STICKY_STANCE = 6, but never applies it; the histories were tuned as they run, so neither is it applied here.)
const STICKY: f64 = 3.0;
const REFORM: f64 = 0.03;
const STANCE_REVIEW: f64 = 0.03;
const REVOLUTION: f64 = 0.45;
const DICTATOR: f64 = 0.3;
const EMPIRE_AT: usize = 25;
const OVERSTRETCH: f64 = 0.05;
const CONQUEST_AT: usize = 8;
const CONQUEST: f64 = 0.3;
const SETBACK_YEARS: i64 = 40;
const TAX_UNIT: f64 = 0.14;
const COLLECT_BASE: f64 = 0.45;
const COLLECT_TECH: [(&str, f64); 7] = [("writing", 0.15), ("bureaucracy", 0.15), ("banking", 0.10),
    ("mathematics", 0.05), ("census", 0.05), ("taxation", 0.05), ("civil-service", 0.10)];
const COLLECT_KM: f64 = 1800.0;
const SOLDIER_COST: f64 = 2.0;
const ARMS_COST: f64 = 0.6;
const STANDING: f64 = 0.2;
const MOBILISED: f64 = 0.35;
const ADMIN: f64 = 0.30;
const CAMPAIGN: f64 = 2.0;
const SIEGE: f64 = 0.5;
const CAMPAIGN_MAX: f64 = 0.8;
const WORKS: f64 = 0.7;
const RESERVE: f64 = 0.6;
const ENDOW: f64 = 1.5;
const INTEREST: f64 = 0.03;
const PLUNDER_YEARS: f64 = 3.0;
const TRIBUTE: f64 = 0.25;
const TRIBUTE_MAX: f64 = 1.5;
pub const DEBT_BANKING: f64 = 1.0;
pub const DEBT_NO_BANKING: f64 = 0.5;
const DEBT_FLOOR: f64 = 1.0;
const DEFAULT_KEEP: f64 = 0.3;
const BROKE_MIGHT: f64 = 0.7;
const BROKE_UNREST: f64 = 0.06;
const RECOVER_AT: f64 = 0.25;
const UPKEEP_PEACE: f64 = 0.4;
const UPKEEP_WAR: f64 = 0.8;
const UPKEEP_WAR_MIN: f64 = 0.8;
const THRIFT_AT: f64 = 0.25;
const DEBT_THRIFT: f64 = 0.3;
const AUSTERITY: f64 = 0.25;
const BROKE_PEACE: f64 = 0.6;
const HIRE_AT: f64 = 3.5;
const HIRE_COST: f64 = 0.6;
const HIRE_MIGHT: f64 = 0.25;
const HIRE_BASE: f64 = 0.4;
const HIRE_MOTIVE_AT: f64 = 2.0;
const HIRE_TIPS: f64 = 1.3;
const HIRE_LEVEL: f64 = 1.05;
const HIRE_MOTIVE: f64 = 0.4;
const PLUNDER_MOTIVE: f64 = 1.0;
const PLUNDER_THIN: f64 = 1.8;
const PLUNDER_THIN_MOTIVE: f64 = 1.0;
const PLUNDER_EDGE: f64 = 2.5;
const PLUNDER_RICH: f64 = 0.05;
const PLUNDER_HOARD: f64 = 2.5;
const PLUNDER_RAID_MOTIVE: f64 = 0.5;
const LOOT: f64 = 0.6;
const BRIBE_AT: f64 = 2.5;
const BRIBE: f64 = 0.25;
const BRIBE_COST: f64 = 0.8;
pub const MARRIED_WAR: f64 = 0.3;
const MARRIAGE_YEARS: i64 = 30;
const CLAIM_YEARS: i64 = 120;
pub const CLAIM: f64 = 0.5;
pub const UNION_MIGHT: f64 = 0.5;
pub const UNION_MERGE: f64 = 0.35;
const BROKE_DRAG_YEARS: f64 = 30.0;
const BROKE_DRAG_GROWTH: f64 = 0.06;
const BROKE_DRAG_WEALTH: f64 = 0.05;
const UNREST_DRAG_FROM: f64 = 0.3;
const UNREST_DRAG: f64 = 0.06;
const TAX_FREE: f64 = 1.15;
const TAX_DRAG: f64 = 0.12;
const WAR_GROWTH: f64 = -0.015;
const CAPITAL_GAIN: f64 = 1.2;
const CAPITAL_REF: f64 = 1.0e5;
const CAPITAL_POWER: f64 = 0.5;
const CAPITAL_MAX: f64 = 4.0;
const CAPITAL_DRAW: f64 = 1.0;
const CAPITAL_DRAW_MIN: f64 = 0.7;
const LAW_GROWTH: f64 = 0.015;
pub const WAR_MOD_MAX: f64 = 2.5;
pub const MOTIVE_EXTRA: f64 = 3.0;
const COLONY: f64 = 0.06;
const COLONY_AT: f64 = 1.0;
const COLONY_COST: f64 = 0.5;
const COLONY_KM: (f64, f64) = (150.0, 1200.0);
const COLONY_GAP_KM: f64 = 120.0;
const COLONY_PEOPLE: (f64, f64, f64) = (150.0, 0.04, 600.0);

/// What an order does: factors (1 = no change) and amounts (0 = no change).
#[derive(Debug, Clone, Copy)]
pub struct Mods {
    pub war: f64,
    pub join: f64,
    pub subdue: f64,
    pub reach: f64,
    pub sea_join: f64,
    pub span: f64,
    pub levy: f64,
    pub defence: f64,
    pub coup: f64,
    pub crisis: f64,
    pub fade: f64,
    pub dist: f64,
    pub rise: f64,
    pub peace: f64,
    pub tax: f64,
    pub collect: f64,
    pub holy: f64,
    pub faith: f64,
    pub upkeep: f64,
    pub learn: f64,
    pub trade: f64,
    pub border: f64,
    pub growth: f64,
    pub farm: f64,
    pub raid: f64,
    pub hire: f64,
    pub debt: f64,
    pub roam: f64,
    pub wealth: f64,
}

impl Mods {
    pub const NEUTRAL: Mods = Mods {
        war: 1.0, join: 1.0, subdue: 1.0, reach: 1.0, sea_join: 1.0, span: 1.0, levy: 1.0, defence: 1.0, coup: 1.0,
        crisis: 1.0, fade: 1.0, dist: 1.0, rise: 1.0, peace: 1.0, tax: 1.0, collect: 1.0, holy: 1.0, faith: 1.0,
        upkeep: 1.0, learn: 1.0, trade: 1.0, border: 1.0, growth: 1.0, farm: 1.0, raid: 0.0, hire: 0.0, debt: 0.0,
        roam: 0.0, wealth: 0.0,
    };

    fn apply(&mut self, row: &[(&str, f64)]) {
        for &(key, v) in row {
            match key {
                "war" => self.war *= v,
                "join" => self.join *= v,
                "subdue" => self.subdue *= v,
                "reach" => self.reach *= v,
                "sea_join" => self.sea_join *= v,
                "span" => self.span *= v,
                "levy" => self.levy *= v,
                "defence" => self.defence *= v,
                "coup" => self.coup *= v,
                "crisis" => self.crisis *= v,
                "fade" => self.fade *= v,
                "dist" => self.dist *= v,
                "rise" => self.rise *= v,
                "peace" => self.peace *= v,
                "tax" => self.tax *= v,
                "collect" => self.collect *= v,
                "holy" => self.holy *= v,
                "faith" => self.faith *= v,
                "upkeep" => self.upkeep *= v,
                "learn" => self.learn *= v,
                "trade" => self.trade *= v,
                "border" => self.border *= v,
                "growth" => self.growth *= v,
                "farm" => self.farm *= v,
                "raid" => self.raid += v,
                "hire" => self.hire += v,
                "debt" => self.debt += v,
                "roam" => self.roam += v,
                "wealth" => self.wealth += v,
                _ => unreachable!("an effect nobody reads: {key}"),
            }
        }
    }
}

type Row = &'static [(&'static str, f64)];

struct Need {
    tech: &'static [&'static str],
    any: &'static [&'static [&'static str]],
    towns: Option<(usize, usize)>,
    stay_towns: Option<usize>,
    faith: bool,
    zeal: Option<f64>,
    port: bool,
    /// herders' country: (farming low, high, grass, staying high, staying grass)
    land: Option<(f64, f64, f64, f64, f64)>,
    wealth_or: Option<(f64, &'static [&'static str])>,
    ambition: Option<f64>,
}

const NO_NEED: Need = Need {
    tech: &[], any: &[], towns: None, stay_towns: None, faith: false, zeal: None, port: false, land: None,
    wealth_or: None, ambition: None,
};

struct Weight {
    base: f64,
    /// rose, rising, fall, civil war
    how: [f64; 4],
    wealth: f64,
    unity: f64,
    span: f64,
    zeal: f64,
    unrest: f64,
    ambition: f64,
    warlike: f64,
    coast: f64,
    grass: f64,
    wins: f64,
    setback: f64,
    size: f64,
    know: Row,
}

const EVEN: Weight = Weight {
    base: 1.0, how: [1.0; 4], wealth: 0.0, unity: 0.0, span: 0.0, zeal: 0.0, unrest: 0.0, ambition: 0.0,
    warlike: 0.0, coast: 0.0, grass: 0.0, wins: 0.0, setback: 0.0, size: 0.0, know: &[],
};

struct Kind {
    id: &'static str,
    need: Need,
    weight: Weight,
    /// what a regime makes of an institution known at the capital
    inst: &'static [(&'static str, Row)],
    revolt: f64,
    mods: Row,
}

struct Regime {
    kind: Kind,
    title: &'static str,
    succession: &'static str,
    term: i64,
}

const REGIMES: [Regime; 8] = [
    Regime { title: "chief", succession: "heir", term: 0, kind: Kind {
        id: "tribal",
        need: Need { towns: Some((1, 6)), stay_towns: Some(8), ..NO_NEED },
        weight: Weight { base: 1.2, how: [1.5, 0.8, 1.0, 0.6], unity: 1.5, size: -0.5,
            know: &[("code-of-law", -0.8), ("bureaucracy", -0.8)], ..EVEN },
        inst: &[], revolt: 1.0,
        mods: &[("fade", 0.92), ("span", 0.7), ("levy", 1.15), ("tax", 0.5), ("collect", 0.7), ("upkeep", 0.45),
            ("join", 0.9), ("debt", 0.0), ("learn", 0.85), ("trade", 1.05), ("growth", 0.97), ("wealth", -0.02)] } },
    Regime { title: "king", succession: "heir", term: 0, kind: Kind {
        id: "feudal",
        need: NO_NEED,
        weight: Weight { base: 1.6, how: [1.5, 0.6, 1.3, 1.2], span: 1.5, size: 0.3,
            know: &[("civil-service", -0.6), ("parliament", -0.5), ("constitution", -1.0)], ..EVEN },
        inst: &[("courts", &[("rise", 0.9), ("dist", 0.93)]), ("standing-army", &[("levy", 1.05)])], revolt: 1.0,
        mods: &[("dist", 1.4), ("span", 1.4), ("levy", 1.1), ("tax", 0.7), ("collect", 0.65), ("rise", 1.25),
            ("defence", 1.05), ("debt", 0.3), ("upkeep", 0.8), ("learn", 0.97), ("farm", 1.03), ("growth", 1.0),
            ("wealth", -0.01)] } },
    Regime { title: "high councillor", succession: "elected", term: 30, kind: Kind {
        id: "oligarchy",
        need: Need { tech: &["writing"], ..NO_NEED },
        weight: Weight { base: 0.7, how: [0.6, 1.4, 1.0, 0.9], wealth: 2.0, unrest: -0.5,
            know: &[("guilds", 0.5), ("banking", 0.3)], ..EVEN },
        inst: &[("guilds", &[("wealth", 0.008)]), ("census", &[("collect", 1.04)])], revolt: 1.0,
        mods: &[("fade", 0.94), ("levy", 0.95), ("coup", 0.7), ("crisis", 0.8), ("war", 0.9), ("debt", 1.5),
            ("hire", 0.2), ("collect", 1.05), ("rise", 0.9), ("learn", 1.12), ("trade", 0.95), ("growth", 1.02),
            ("wealth", 0.02)] } },
    Regime { title: "doge", succession: "elected", term: 20, kind: Kind {
        id: "merchant",
        need: Need { tech: &["writing"], any: &[&["banking", "minting"], &["seafaring", "shipbuilding"]],
            towns: Some((1, 12)), stay_towns: Some(16), ..NO_NEED },
        weight: Weight { base: 0.5, how: [0.6, 1.6, 1.0, 0.8], wealth: 4.0, size: -0.8, coast: 1.0, unrest: -0.8,
            know: &[("guilds", 1.0), ("banking", 0.5)], ..EVEN },
        inst: &[("guilds", &[("wealth", 0.012), ("trade", 0.95), ("border", 0.95)]),
            ("banking", &[("collect", 1.05)])], revolt: 1.0,
        mods: &[("war", 0.6), ("levy", 0.6), ("tax", 1.25), ("collect", 1.2), ("fade", 0.88), ("coup", 0.5),
            ("crisis", 0.6), ("peace", 1.3), ("reach", 0.9), ("sea_join", 1.3), ("hire", 0.8), ("debt", 3.0),
            ("upkeep", 1.1), ("learn", 1.2), ("trade", 0.85), ("border", 0.95), ("growth", 1.04),
            ("wealth", 0.04)] } },
    Regime { title: "president", succession: "elected", term: 12, kind: Kind {
        id: "republic",
        need: Need { tech: &["writing", "code-of-law"], any: &[&["philosophy", "parliament", "constitution"]],
            ..NO_NEED },
        weight: Weight { base: 1.2, how: [1.0, 2.0, 0.8, 1.0], unity: 1.0, unrest: -0.3,
            know: &[("courts", 0.3), ("parliament", 1.0), ("constitution", 1.2)], ..EVEN },
        inst: &[("parliament", &[("coup", 0.8), ("fade", 0.95)]), ("constitution", &[("crisis", 0.7), ("coup", 0.8)]),
            ("courts", &[("rise", 0.9)])], revolt: 2.0,
        mods: &[("fade", 0.85), ("levy", 0.8), ("war", 0.8), ("coup", 0.3), ("crisis", 0.4), ("tax", 0.9),
            ("collect", 1.15), ("peace", 1.2), ("rise", 0.7), ("debt", 1.5), ("hire", 0.4), ("learn", 1.2),
            ("trade", 0.92), ("growth", 1.03), ("wealth", 0.02)] } },
    Regime { title: "general secretary", succession: "elected", term: 20, kind: Kind {
        id: "commune",
        need: Need { tech: &["bureaucracy", "printing"], ..NO_NEED },
        weight: Weight { base: 0.8, how: [0.6, 2.5, 0.8, 1.0], unity: 1.0, unrest: 0.8,
            know: &[("civil-service", 0.5), ("census", 0.3)], ..EVEN },
        inst: &[("civil-service", &[("collect", 1.05), ("dist", 0.93)]), ("census", &[("collect", 1.04)])],
        revolt: 2.5,
        mods: &[("fade", 0.82), ("levy", 1.2), ("coup", 0.6), ("crisis", 0.6), ("tax", 0.85), ("collect", 1.2),
            ("dist", 0.9), ("debt", 1.0), ("upkeep", 0.9), ("learn", 1.08), ("farm", 1.02), ("growth", 0.98),
            ("wealth", -0.02)] } },
    Regime { title: "dictator", succession: "strongest", term: 0, kind: Kind {
        id: "dictatorship",
        need: NO_NEED,
        weight: Weight { base: 0.5, how: [0.5, 0.8, 1.6, 1.8], unrest: 1.5, size: 0.3,
            know: &[("standing-army", 0.6), ("constitution", -0.8)], ..EVEN },
        inst: &[("standing-army", &[("coup", 0.8), ("levy", 1.05)])], revolt: 2.0,
        mods: &[("levy", 1.15), ("war", 1.15), ("tax", 0.9), ("collect", 0.9), ("coup", 1.5), ("crisis", 1.0),
            ("debt", 0.5), ("rise", 0.9), ("upkeep", 0.9), ("learn", 0.9), ("growth", 0.97), ("wealth", -0.015)] } },
    Regime { title: "high priest", succession: "chosen", term: 0, kind: Kind {
        id: "theocracy",
        need: Need { faith: true, zeal: Some(0.6), ..NO_NEED },
        weight: Weight { base: 0.4, how: [0.8, 1.0, 1.0, 1.0], zeal: 5.0,
            know: &[("universities", -0.4), ("constitution", -0.8)], ..EVEN },
        inst: &[("courts", &[("faith", 0.9)])], revolt: 1.0,
        mods: &[("holy", 1.6), ("faith", 0.4), ("fade", 0.92), ("coup", 0.8), ("crisis", 0.8), ("war", 1.05),
            ("tax", 0.9), ("debt", 0.8), ("learn", 0.88), ("growth", 1.0), ("wealth", -0.01)] } },
];

const STANCES: [Kind; 6] = [
    Kind { id: "neutral", need: NO_NEED, weight: Weight { base: 1.5, ..EVEN }, inst: &[], revolt: 1.0, mods: &[] },
    Kind { id: "expansionist", need: Need { ambition: Some(0.35), ..NO_NEED },
        weight: Weight { base: 0.5, how: [1.3, 1.0, 1.0, 1.0], ambition: 3.0, warlike: 1.0, wins: 0.3, setback: -2.0,
            ..EVEN },
        inst: &[], revolt: 1.0,
        mods: &[("war", 1.6), ("join", 1.5), ("subdue", 2.0), ("reach", 1.1), ("levy", 1.1), ("peace", 0.7),
            ("upkeep", 1.1), ("growth", 0.98)] },
    Kind { id: "isolationist", need: NO_NEED,
        weight: Weight { base: 0.5, how: [1.0, 1.0, 2.0, 1.3], ambition: -2.5, setback: 3.0, ..EVEN },
        inst: &[], revolt: 1.0,
        mods: &[("war", 0.25), ("join", 0.6), ("subdue", 0.3), ("tax", 1.1), ("peace", 1.3), ("defence", 1.1),
            ("fade", 0.95), ("learn", 0.92), ("border", 1.25), ("growth", 1.01), ("wealth", -0.01)] },
    Kind { id: "colonialist", need: Need { tech: &["seafaring", "shipbuilding"], port: true, ..NO_NEED },
        weight: Weight { base: 0.6, wealth: 3.0, ambition: 1.0, coast: 0.0, ..EVEN },
        inst: &[], revolt: 1.0,
        mods: &[("sea_join", 4.0), ("reach", 1.4), ("war", 0.9), ("tax", 1.05), ("join", 1.2), ("upkeep", 1.05),
            ("learn", 1.05), ("border", 0.9), ("wealth", 0.015)] },
    Kind { id: "city_state", need: Need { towns: Some((1, 3)), stay_towns: Some(5),
            wealth_or: Some((0.55, &["merchant", "oligarchy"])), ..NO_NEED },
        weight: Weight { base: 2.0, wealth: 2.0, ..EVEN },
        inst: &[], revolt: 1.0,
        mods: &[("war", 0.5), ("join", 0.2), ("subdue", 0.1), ("defence", 1.4), ("tax", 1.2), ("hire", 0.5),
            ("peace", 1.3), ("collect", 1.1), ("learn", 1.1), ("border", 0.9), ("growth", 1.03), ("wealth", 0.02)] },
    Kind { id: "nomadic", need: Need { any: &[&["riding", "herding"]], land: Some((0.0, 0.55, 0.3, 0.8, 0.2)),
            ..NO_NEED },
        weight: Weight { base: 1.5, how: [1.2, 1.0, 1.0, 1.0], grass: 4.0, warlike: 0.5, ..EVEN },
        inst: &[], revolt: 1.0,
        mods: &[("reach", 1.8), ("span", 3.0), ("defence", 0.75), ("war", 1.3), ("subdue", 1.2), ("levy", 1.2),
            ("tax", 0.6), ("collect", 0.6), ("fade", 0.9), ("raid", 1.2), ("roam", 0.05), ("upkeep", 0.45),
            ("learn", 0.92), ("growth", 0.95), ("wealth", -0.02)] },
];

const INSTITUTIONS: [&str; 15] = ["customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation",
    "standing-army", "civil-service", "guilds", "banking", "universities", "parliament", "constitution",
    "public-health", "quarantine"];

fn institution_mods(id: &str) -> Row {
    match id {
        "customary-law" => &[("fade", 0.98)],
        "courts" => &[("fade", 0.96), ("rise", 0.93)],
        "code-of-law" => &[("rise", 0.96)],
        "census" => &[("collect", 1.03)],
        "taxation" => &[("collect", 1.03), ("tax", 1.03)],
        "bureaucracy" => &[("span", 1.1)],
        "civil-service" => &[("span", 1.15), ("coup", 0.9), ("collect", 1.04)],
        "standing-army" => &[("levy", 1.05), ("upkeep", 1.05)],
        "guilds" => &[("wealth", 0.006), ("trade", 0.98)],
        "universities" => &[("learn", 1.06)],
        "parliament" => &[("coup", 0.85), ("crisis", 0.85), ("rise", 0.95)],
        "constitution" => &[("coup", 0.8), ("crisis", 0.8), ("fade", 0.97)],
        _ => &[],
    }
}

fn regime(id: &str) -> Option<&'static Regime> {
    REGIMES.iter().find(|r| r.kind.id == id)
}

fn stance_of(id: &str) -> Option<&'static Kind> {
    STANCES.iter().find(|s| s.id == id)
}

/// The regime's and stance's modifiers together, and those of the institutions known.
pub fn mods_of(regime_id: &str, stance_id: &str, inst: &[&str]) -> Mods {
    let mut out = Mods::NEUTRAL;
    let r = regime(regime_id);
    out.apply(r.map_or(&[], |r| r.kind.mods));
    out.apply(stance_of(stance_id).map_or(&[], |s| s.mods));
    for &t in inst {
        out.apply(institution_mods(t));
        if let Some(row) = r.and_then(|r| r.kind.inst.iter().find(|x| x.0 == t)) {
            out.apply(row.1);
        }
    }
    out
}

/// The standing order of a realm and its money (nothing of it while politics is off).
#[derive(Debug, Clone, Default)]
pub struct Order {
    pub regime: String,
    pub stance: String,
    pub regime_log: Vec<(i64, String)>,
    pub stance_log: Vec<(i64, String)>,
    pub treasury: f64,
    pub flows: BTreeMap<String, f64>,
    /// (income, expenses) of the turn so far, and of the last whole one
    pub turn: (f64, f64),
    pub last: Option<(f64, f64)>,
    /// a year's income
    pub income: f64,
    pub bankrupt: bool,
    /// the year hired swords were taken on (-1: none)
    pub hired: i64,
    /// marriages into the realm: (realm, house, year, the ruler who married)
    pub kin: Vec<(usize, String, i64, usize)>,
    pub setback: i64,
    pub broke_year: Option<i64>,
    pub inst: Vec<&'static str>,
}

/// What a regime or stance is judged on.
struct Facts {
    towns: usize,
    wealth: f64,
    farming: f64,
    coast: bool,
    port: bool,
    grass: f64,
    zeal: f64,
    ambition: f64,
    faith: i64,
    unrest: f64,
    unity: f64,
    span: f64,
    warlike: f64,
    wins: i64,
    setback: f64,
    regime: String,
    capital: usize,
}

fn flow(order: &mut Order, kind: &str, amount: f64) {
    if amount == 0.0 {
        return;
    }
    order.treasury += amount;
    *order.flows.entry(kind.to_string()).or_insert(0.0) += amount;
    if amount > 0.0 {
        order.turn.0 += amount;
    } else {
        order.turn.1 -= amount;
    }
}

fn know(now: &Now, place: usize, tech: &str) -> bool {
    now.coin.is_some_and(|c| c.knows(place, tech))
}

impl Realms {
    // ── reading the tables ──
    pub fn mods(&self, r: usize) -> Mods {
        let order = &self.realms[r].order;
        mods_of(&order.regime, &order.stance, &order.inst)
    }

    fn institutions(&self, r: usize, now: &Now) -> Vec<&'static str> {
        let capital = self.realms[r].capital;
        INSTITUTIONS.into_iter().filter(|t| know(now, capital, t)).collect()
    }

    /// How the realm's ruler is chosen.
    pub fn succession(&self, r: usize) -> &'static str {
        regime(&self.realms[r].order.regime).map_or("heir", |x| x.succession)
    }

    pub fn term(&self, r: usize) -> i64 {
        regime(&self.realms[r].order.regime).map_or(0, |x| x.term)
    }

    pub fn ruler_title(&self, r: usize) -> &'static str {
        regime(&self.realms[r].order.regime).map_or("ruler", |x| x.title)
    }

    // ── development: what the order does to the towns ──
    /// 1 while bankrupt, then fading to 0 after the realm last went bankrupt.
    pub fn drag(&self, r: usize, year: i64) -> f64 {
        let order = &self.realms[r].order;
        if order.bankrupt {
            return 1.0;
        }
        order.broke_year.map_or(0.0, |b| (1.0 - (year - b) as f64 / BROKE_DRAG_YEARS).max(0.0))
    }

    /// (learn, trade, border, growth, farm: factors; wealth: added) the realm's order puts on its towns.
    pub fn realm_effect(&self, r: usize, year: i64, law: bool) -> Mods {
        let mut m = self.mods(r);
        let drag = self.drag(r, year);
        let unrest = self.realms[r].unrest;
        let mut growth = m.growth
            * (1.0 - BROKE_DRAG_GROWTH * drag)
            * (1.0 - UNREST_DRAG * ((unrest - UNREST_DRAG_FROM) / (1.0 - UNREST_DRAG_FROM)).clamp(0.0, 1.0))
            * (1.0 - TAX_DRAG * (m.tax - TAX_FREE).max(0.0));
        if !self.at_war(r).is_empty() {
            growth *= 1.0 + WAR_GROWTH;
        }
        if law {
            growth *= 1.0 + LAW_GROWTH;
        }
        m.growth = growth;
        m.wealth -= BROKE_DRAG_WEALTH * drag;
        m
    }

    /// (places) one of the realm-order effects on each place: its realm's, neutral for a free town. `law`: whether a
    /// realm's capital knows a code of law.
    pub fn place_effect(&self, pick: impl Fn(&Mods) -> f64, n: usize, law: &dyn Fn(usize) -> bool) -> Vec<f64> {
        let neutral = pick(&Mods::NEUTRAL);
        let mut out = vec![neutral; n];
        if self.realms.is_empty() {
            return out;
        }
        let per: Vec<f64> = (0..self.realms.len())
            .map(|r| {
                let realm = &self.realms[r];
                if realm.ended.is_some() || realm.order.regime.is_empty() {
                    neutral
                } else {
                    pick(&self.realm_effect(r, self.year, law(realm.capital)))
                }
            })
            .collect();
        for (x, &o) in out.iter_mut().zip(&self.owner) {
            if let Some(&v) = usize::try_from(o).ok().and_then(|o| per.get(o)) {
                *x = v;
            }
        }
        out
    }

    /// (places) the seat of a realm draws court, soldiers, rents and trade from all its towns: a capital's aim grows
    /// with the people of the realm's other towns, and they pay for it.
    pub fn capital_pull(&self, sizes: &[f64]) -> Vec<f64> {
        let mut out = vec![1.0; sizes.len()];
        let m = sizes.len().min(self.owner.len());
        if self.realms.is_empty() || m == 0 {
            return out;
        }
        let owner = &self.owner[..m];
        let mut total = vec![0.0; self.realms.len()];
        for (i, &o) in owner.iter().enumerate() {
            if let Ok(o) = usize::try_from(o) {
                total[o] += sizes[i];
            }
        }
        let mut draw = vec![1.0; self.realms.len()];
        for (r, realm) in self.realms.iter().enumerate() {
            let cap = realm.capital;
            if realm.ended.is_some() || cap >= m || owner[cap] != r as i64 {
                continue;
            }
            let rest = (total[r] - sizes[cap]).max(0.0);
            out[cap] = (1.0 + CAPITAL_GAIN * pow(rest / CAPITAL_REF, CAPITAL_POWER)).min(CAPITAL_MAX);
            if rest > 0.0 {
                draw[r] = (1.0 - CAPITAL_DRAW * (out[cap] - 1.0) * sizes[cap] / rest).max(CAPITAL_DRAW_MIN);
            }
        }
        for (i, &o) in owner.iter().enumerate() {
            if let Ok(o) = usize::try_from(o) {
                if out[i] == 1.0 {
                    out[i] = draw[o];
                }
            }
        }
        out
    }

    /// Cost factor of each trade hop between places `a` and `b`.
    pub fn hop_factor(&self, hops: &[(usize, usize)], law: &dyn Fn(usize) -> bool) -> Vec<f64> {
        let mut out = vec![1.0; hops.len()];
        if hops.is_empty() || self.owner.is_empty() || self.realms.is_empty() {
            return out;
        }
        let per: Vec<(f64, f64)> = (0..self.realms.len())
            .map(|r| {
                let realm = &self.realms[r];
                if realm.ended.is_some() || realm.order.regime.is_empty() {
                    (1.0, 1.0)
                } else {
                    let m = self.realm_effect(r, self.year, law(realm.capital));
                    (m.trade, m.border)
                }
            })
            .collect();
        let owner = |p: usize| self.owner.get(p).and_then(|&o| usize::try_from(o).ok());
        for (x, &(a, b)) in out.iter_mut().zip(hops) {
            let (ra, rb) = (owner(a), owner(b));
            *x = match ra {
                Some(ra) if rb == Some(ra) => per[ra].0,
                _ => ra.map_or(1.0, |r| per[r].1) * rb.map_or(1.0, |r| per[r].1),
            };
        }
        out
    }

    // ── facts about a realm ──
    fn facts(&self, w: &World, r: usize, year: i64, now: &Now) -> Facts {
        let realm = &self.realms[r];
        let cap = realm.capital;
        let row = now.towns.towns[cap].row;
        let l = w.size;
        let (mut total, mut farmers) = (0.0, 0.0);
        for s in 0..self.folk.len() {
            let pop = now.peoples.people.pop[s * l + row];
            total += pop;
            farmers += pop * f64::from(now.peoples.people.farming[s * l + row]);
        }
        let ruler = realm.ruler.map(|x| &self.rulers[x]);
        let members = self.members(r);
        let folk = self.folk[realm.species];
        Facts {
            towns: members.len(),
            wealth: self.land.wealth.get(r).copied().unwrap_or(0.5),
            farming: if total > 0.0 { farmers / total } else { 0.0 },
            coast: w.coast[row],
            port: w.coast[row] || members.iter().any(|&i| w.coast[now.towns.towns[i].row]),
            grass: (w.pasture[row] * (1.2 - w.soil[row])).clamp(0.0, 1.0),
            zeal: ruler.map_or(0.3, |x| x.traits[3]),
            ambition: ruler.map_or(0.5, |x| x.traits[1]),
            faith: realm.faith,
            unrest: realm.unrest,
            unity: folk.unity,
            span: folk.span,
            warlike: folk.warlike,
            wins: ruler.map_or(0, |x| x.deeds.won),
            setback: if year - realm.order.setback < SETBACK_YEARS { 1.0 } else { 0.0 },
            regime: realm.order.regime.clone(),
            capital: cap,
        }
    }

    fn ok(need: &Need, f: &Facts, now: &Now, staying: bool) -> bool {
        let known = |t: &str| know(now, f.capital, t);
        if !need.tech.iter().all(|t| known(t)) || !need.any.iter().all(|g| g.iter().any(|t| known(t))) {
            return false;
        }
        if let Some((lo, mut hi)) = need.towns {
            if staying {
                hi = need.stay_towns.unwrap_or(hi);
            }
            if !(lo <= f.towns && f.towns <= hi) {
                return false;
            }
        }
        if need.faith && f.faith < 0 {
            return false;
        }
        if need.zeal.is_some_and(|z| f.zeal < z - if staying { 0.15 } else { 0.0 }) {
            return false;
        }
        if need.port && !f.port {
            return false;
        }
        if let Some((lo, mut hi, mut grass, stay_hi, stay_grass)) = need.land {
            if staying {
                (hi, grass) = (stay_hi, stay_grass);
            }
            if !((lo <= f.farming && f.farming <= hi) || f.grass >= grass) {
                return false;
            }
        }
        if let Some((floor, regimes)) = need.wealth_or {
            if f.wealth < floor - if staying { 0.1 } else { 0.0 } && !regimes.contains(&f.regime.as_str()) {
                return false;
            }
        }
        !need.ambition.is_some_and(|floor| f.ambition < floor)
    }

    fn weight(kind: &Kind, f: &Facts, how: &str, now: &Now) -> f64 {
        let w = &kind.weight;
        let how = ["rose", "rising", "fall", "civil war"].iter().position(|&h| h == how).map_or(1.0, |h| w.how[h]);
        let mut x = w.base * how;
        let mut known = 0.0;
        for &(t, v) in w.know {
            if know(now, f.capital, t) {
                known += v;
            }
        }
        x *= exp(w.wealth * (f.wealth - 0.5) + w.unity * f.unity + w.span * (f.span - 1.0) + w.zeal * (f.zeal - 0.5)
            + w.unrest * f.unrest + w.ambition * (f.ambition - 0.5) + w.warlike * (f.warlike - 1.0)
            + w.coast * f.coast as u8 as f64 + w.grass * f.grass + w.wins * f.wins.min(6) as f64
            + w.setback * f.setback + known);
        x *= pow(f.towns.max(1) as f64 / 6.0, w.size);
        x.max(0.0)
    }

    /// One of `table`, weighted by circumstances, among those whose needs are met.
    #[allow(clippy::too_many_arguments)]
    fn pick(table: impl Iterator<Item = &'static Kind>, f: &Facts, how: &str, u: f64, current: Option<&str>,
            parent: Option<&str>, exclude: Option<&str>, revolt: bool, now: &Now)
            -> Option<&'static str> {
        let (mut ids, mut ws) = (Vec::new(), Vec::new());
        for kind in table {
            if exclude == Some(kind.id) || !Self::ok(&kind.need, f, now, current == Some(kind.id)) {
                continue;
            }
            let mut w = Self::weight(kind, f, how, now);
            if revolt {
                w *= kind.revolt;
            }
            if current == Some(kind.id) {
                w *= STICKY;
            }
            if parent == Some(kind.id) {
                w *= match how {
                    "civil war" => 3.0,
                    "rising" => 0.4,
                    _ => 1.0,
                };
            }
            ids.push(kind.id);
            ws.push(w);
        }
        let total: f64 = ws.iter().sum();
        if ids.is_empty() || total <= 0.0 {
            return None;
        }
        let mut cum = 0.0;
        for (id, w) in ids.iter().zip(&ws) {
            cum += w;
            if cum / total > u {
                return Some(id);
            }
        }
        ids.last().copied()
    }

    fn pick_regime(f: &Facts, how: &str, u: f64, current: Option<&str>, parent: Option<&str>, exclude: Option<&str>,
                   revolt: bool, now: &Now) -> Option<&'static str> {
        Self::pick(REGIMES.iter().map(|r| &r.kind), f, how, u, current, parent, exclude, revolt, now)
    }

    fn pick_stance(f: &Facts, how: &str, u: f64, current: Option<&str>, exclude: Option<&str>, now: &Now)
                   -> Option<&'static str> {
        Self::pick(STANCES.iter(), f, how, u, current, None, exclude, false, now)
    }

    // ── founding ──
    /// Give a new realm its regime, stance and treasury.
    pub(crate) fn order_found(&mut self, w: &World, year: i64, r: usize, how: &str, parent: Option<usize>,
                              joining: &[usize], now: &Now) {
        self.realms[r].order = Order {
            regime: "feudal".to_string(),
            stance: "neutral".to_string(),
            hired: -1,
            setback: -999,
            ..Order::default()
        };
        self.realms[r].union = None;
        self.realms[r].order.inst = self.institutions(r, now);
        let mut f = self.facts(w, r, year, now);
        f.unrest = 0.0;
        let towns: Vec<usize> = std::iter::once(self.realms[r].capital).chain(joining.iter().copied()).collect();
        if let Some(coin) = now.coin {
            let sum: f64 = towns.iter().map(|&j| coin.wealth().get(j).copied().unwrap_or(0.5)).sum();
            f.wealth = sum / towns.len() as f64;
        }
        let before = parent.map(|p| self.realms[p].order.regime.clone());
        let draws = Draws::new(self.seed, "politics.found", year, 0);
        let u = |k: usize| draws.uniform((r * 4 + k) as u64);
        let regime = Self::pick_regime(&f, how, u(0), None, before.as_deref(), None, false, now).unwrap_or("feudal");
        f.regime = regime.to_string();
        let stance = Self::pick_stance(&f, how, u(1), None, None, now).unwrap_or("neutral");
        let people: f64 = towns
            .iter()
            .map(|&j| now.towns.towns[j].market.max(now.towns.towns[j].size))
            .sum();
        let order = &mut self.realms[r].order;
        order.regime = regime.to_string();
        order.stance = stance.to_string();
        order.regime_log = vec![(year, regime.to_string())];
        order.stance_log = vec![(year, stance.to_string())];
        let m = mods_of(regime, stance, &order.inst);
        flow(order, "endowment", ENDOW * TAX_UNIT * people * 0.9 * 0.55 * m.tax * m.collect);
        order.income = TAX_UNIT * people * 0.9 * 0.55 * m.tax * m.collect;
    }

    // ── money ──
    /// The treasury as a multiple of a year's income.
    pub fn years(&self, r: usize) -> Option<f64> {
        let order = &self.realms[r].order;
        (order.income > 1e-9).then(|| order.treasury / order.income)
    }

    fn debt_limit(&self, r: usize, now: &Now) -> f64 {
        let bank = if know(now, self.realms[r].capital, "banking") { DEBT_BANKING } else { DEBT_NO_BANKING };
        self.mods(r).debt.max(0.0) * bank * self.realms[r].order.income
    }

    fn collection(&self, r: usize, now: &Now) -> f64 {
        let cap = self.realms[r].capital;
        let mut known = 0.0;
        for (t, v) in COLLECT_TECH {
            if know(now, cap, t) {
                known += v;
            }
        }
        (COLLECT_BASE + known).min(1.2) * self.mods(r).collect
    }

    /// A turn's accounts for every living realm (after the wars, before strain).
    pub(crate) fn money(&mut self, w: &World, year: i64, now: &Now) {
        for r in 0..self.realms.len() {
            if self.realms[r].ended.is_some() || self.realms[r].order.regime.is_empty() {
                continue;
            }
            self.realms[r].order.inst = self.institutions(r, now);
            let m = self.mods(r);
            let members = self.members(r);
            if members.is_empty() {
                continue;
            }
            let people = self.land.people.get(r).copied().unwrap_or(0.0);
            let wealth = self.land.wealth.get(r).copied().unwrap_or(0.5);
            let arms = self.land.arms.get(r).copied().unwrap_or(0.0);
            // collection falls with distance: the people-weighted mean over the members
            let cap_row = now.towns.towns[self.realms[r].capital].row;
            let (mut reached, mut weights) = (0.0, 0.0);
            for &i in &members {
                let town = &now.towns.towns[i];
                let weight = town.size.max(1.0);
                reached += exp(-km(w, cap_row, town.row) / COLLECT_KM) * weight;
                weights += weight;
            }
            let reach = reached / weights;
            let income = TAX_UNIT * m.tax * people * (0.4 + wealth) * self.collection(r, now) * reach;
            let every = EVERY as f64;
            self.realms[r].order.income = income;
            flow(&mut self.realms[r].order, "taxes", income * every);
            let species = self.realms[r].species;
            let soldiers = crate::realms::LEVY * people * self.folk[species].warlike * m.levy;
            let war = !self.at_war(r).is_empty();
            let held = STANDING + if war { MOBILISED - STANDING } else { 0.0 };
            // economise before the debt, not after it: at war or with little in hand
            let lean = war || self.realms[r].order.treasury < THRIFT_AT * income;
            let thrift = (1.0 - AUSTERITY * self.drag(r, year)) * (1.0 - if lean { DEBT_THRIFT } else { 0.0 });
            let mut keep =
                soldiers * held * SOLDIER_COST * (1.0 + ARMS_COST * arms) * m.upkeep * every * thrift;
            // a court cannot keep more soldiers than its taxes pay for
            keep = keep.min(if war { UPKEEP_WAR } else { UPKEEP_PEACE } * income * every);
            if war {
                keep = keep.max(UPKEEP_WAR_MIN * income * every);
            }
            let order = &mut self.realms[r].order;
            flow(order, "upkeep", -keep);
            flow(order, "admin", -ADMIN * income * every * (1.0 - if lean { DEBT_THRIFT } else { 0.0 }));
            order.hired = -1;
            if war && !order.bankrupt {
                self.hire(year, r, income, m);
            }
            let order = &mut self.realms[r].order;
            let t = order.treasury;
            if t > 0.0 && !war {
                flow(order, "works", -WORKS * (t - RESERVE * income).max(0.0));
            } else if t < 0.0 {
                flow(order, "interest", INTEREST * t);
            }
            self.bankruptcy(year, r, income, now);
            let order = &mut self.realms[r].order;
            order.last = Some(order.turn);
            order.turn = (0.0, 0.0);
        }
    }

    fn hire(&mut self, year: i64, r: usize, income: f64, m: Mods) {
        if self.realms[r].order.treasury < HIRE_AT * income || income <= 0.0 {
            return;
        }
        let p = HIRE_BASE + m.hire;
        if p <= 0.0 || Draws::new(self.seed, "politics.hire", year, 0).uniform(r as u64) >= p {
            return;
        }
        flow(&mut self.realms[r].order, "hired swords", -HIRE_COST * income * EVERY as f64);
        self.realms[r].order.hired = year;
        for x in self.at_war(r) {
            let war = &mut self.wars[x];
            if war.hired.contains(&r) {
                continue;
            }
            war.hired.push(r);
            let other = if war.a == r { war.b } else { war.a };
            let record = Record {
                year,
                kind: "hired",
                realms: vec![r, other],
                causes: vec![war.annal],
                figures: json!({"cost_years": round_to(HIRE_COST * EVERY as f64, 2)}),
                ..Default::default()
            };
            self.note(record);
        }
    }

    fn bankruptcy(&mut self, year: i64, r: usize, income: f64, now: &Now) {
        let limit = self.debt_limit(r, now);
        let t = self.realms[r].order.treasury;
        if self.realms[r].order.bankrupt {
            if t >= RECOVER_AT * income {
                self.realms[r].order.bankrupt = false;
            } else {
                self.unrest(r, BROKE_UNREST, None, year);
                let floor = -(limit + DEBT_FLOOR * income);
                if t < floor {
                    flow(&mut self.realms[r].order, "default", floor - t);
                }
            }
        } else if t < -limit {
            self.realms[r].order.bankrupt = true;
            self.realms[r].order.broke_year = Some(year);
            let debt = -t;
            let war = !self.at_war(r).is_empty();
            let record = Record {
                year,
                kind: "bankruptcy",
                realms: vec![r],
                rulers: self.realms[r].ruler.into_iter().collect(),
                figures: json!({"debt_years": round_to(debt / income.max(1e-9), 2), "at_war": war}),
                causes: crate::realms::recent(&self.realms[r], year, 2),
                why: vec![if war { "war" } else { "spending" }.to_string()],
                ..Default::default()
            };
            let aid = self.note(record);
            flow(&mut self.realms[r].order, "default", debt * (1.0 - DEFAULT_KEEP));
            self.unrest(r, 0.25, Some(aid), year);
        }
        // a bankrupt realm is forced to peace
        if self.realms[r].order.bankrupt {
            let draws = Draws::new(self.seed, "politics.broke_peace", year, 0);
            for x in self.at_war(r) {
                if draws.uniform(x as u64) < BROKE_PEACE {
                    self.peace(year, x, "broke");
                }
            }
        }
    }

    // ── war hooks ──
    /// The motives politics adds to a war of `att` on `dfn`; `edge` is the attacker's might over the defender's at the
    /// front, `rich` how much wealthier the defender's town is than the attacker's capital.
    pub(crate) fn war_motives(&self, att: usize, dfn: usize, mut motive: f64, why: &mut Vec<String>, edge: f64,
                              rich: f64) -> f64 {
        let m = self.mods(att);
        let years = self.years(att);
        let their = self.years(dfn);
        let prize = rich > PLUNDER_RICH || their.is_some_and(|y| y >= PLUNDER_HOARD);
        let order = &self.realms[att].order;
        let push = |why: &mut Vec<String>, tag: &str| why.push(tag.to_string());
        if order.bankrupt || years.is_some_and(|y| y < 0.0) {
            motive += PLUNDER_MOTIVE;
            push(why, "plunder");
        } else if years.is_some_and(|y| y < PLUNDER_THIN) && prize && edge < PLUNDER_EDGE {
            motive += PLUNDER_THIN_MOTIVE;
            push(why, "plunder");
        } else if years.is_some_and(|y| y >= HIRE_MOTIVE_AT)
            && m.hire + HIRE_BASE > 0.3
            && edge < HIRE_TIPS
            && edge * (1.0 + HIRE_MIGHT) >= HIRE_LEVEL
        {
            motive += HIRE_MOTIVE;
            push(why, "hire");
        }
        if m.raid > 0.0 {
            motive += m.raid;
            push(why, "raid");
            if prize && !why.iter().any(|x| x == "plunder") {
                motive += PLUNDER_RAID_MOTIVE;
                push(why, "plunder");
            }
        }
        if order.stance == "expansionist" {
            push(why, "expansion");
        }
        if m.holy != 1.0 && why.iter().any(|x| x == "other faith") {
            motive += 0.4 * (m.holy - 1.0);
        }
        motive
    }

    pub(crate) fn married(&self, a: usize, b: usize, year: i64) -> bool {
        [(a, b), (b, a)]
            .iter()
            .any(|&(x, y)| self.realms[x].order.kin.iter().any(|k| k.0 == y && year - k.2 <= MARRIAGE_YEARS))
    }

    /// The house that married into the realm and still has a claim (the newest): (realm, house).
    pub(crate) fn claimant(&self, r: usize, year: i64) -> Option<(usize, String)> {
        let mut best: Option<&(usize, String, i64, usize)> = None;
        for k in &self.realms[r].order.kin {
            if year - k.2 <= CLAIM_YEARS && best.is_none_or(|b| k.2 > b.2) {
                best = Some(k);
            }
        }
        best.map(|k| (k.0, k.1.clone()))
    }

    pub(crate) fn hired_factor(&self, r: usize, year: i64) -> f64 {
        let h = self.realms[r].order.hired;
        if h >= 0 && year - h <= EVERY {
            1.0 + HIRE_MIGHT
        } else {
            1.0
        }
    }

    pub(crate) fn levy_factor(&self, r: usize) -> f64 {
        if self.realms[r].order.bankrupt {
            BROKE_MIGHT
        } else {
            1.0
        }
    }

    pub(crate) fn campaign_cost(&mut self, r: usize, soldiers: f64, took: bool) {
        let m = self.mods(r);
        let mut cost = soldiers * SOLDIER_COST * CAMPAIGN * m.upkeep * (1.0 - AUSTERITY * self.drag(r, self.year));
        // an army the treasury cannot pay forages and presses what it needs
        cost = cost.min(CAMPAIGN_MAX * self.realms[r].order.income.max(0.0));
        flow(&mut self.realms[r].order, "campaign", -cost * (1.0 + if took { SIEGE } else { 0.0 }));
    }

    /// A town taken: its wealth, in coin, to the taker.
    pub(crate) fn plunder(&mut self, r: usize, i: usize, now: &Now, sacked: bool) {
        if self.politics.is_none() {
            return;
        }
        let wealth = now.coin.map_or(0.5, |c| c.wealth().get(i).copied().unwrap_or(0.5));
        let town = &now.towns.towns[i];
        let value = TAX_UNIT * town.market.max(town.size) * (0.4 + wealth);
        let amount = PLUNDER_YEARS * value * if sacked { 2.0 } else { 1.0 };
        flow(&mut self.realms[r].order, "plunder", amount);
    }

    /// After a war lost, the loser pays the winner a share of its treasury.
    pub(crate) fn tribute(&mut self, year: i64, x: usize, how: &str) {
        let war = &self.wars[x];
        if self.politics.is_none() || how != "peace" || war.won == war.lost {
            return;
        }
        let (a, b, annal) = (war.a, war.b, war.annal);
        let (win, lose) = if war.won > war.lost { (a, b) } else { (b, a) };
        let loot = win == a && war.why.iter().any(|y| y == "plunder");
        if self.realms[win].order.regime.is_empty() || self.realms[lose].order.regime.is_empty() {
            return;
        }
        let (held, income) = (self.realms[lose].order.treasury, self.realms[lose].order.income);
        if held <= 0.0 && !loot {
            return;
        }
        let mut amount =
            (TRIBUTE * held.max(0.0)).min(TRIBUTE_MAX * self.realms[win].order.income * EVERY as f64);
        if loot {
            // the plunder it came for, from the loser's coffers
            amount = amount.max((LOOT * income).min(held.max(0.0) + 0.3 * income));
        }
        if amount < 0.1 * income || amount <= 0.0 {
            return;
        }
        flow(&mut self.realms[lose].order, "tribute paid", -amount);
        let kind = if loot { "plunder" } else { "tribute" };
        flow(&mut self.realms[win].order, kind, amount);
        let how = if loot { "plunder" } else { "war" };
        let income = self.realms[lose].order.income;
        self.note(Record {
            year,
            kind: "tribute",
            realms: vec![win, lose],
            causes: vec![annal],
            figures: json!({"years": round_to(amount / income.max(1e-9), 2), "how": how}),
            why: vec![how.to_string()],
            ..Default::default()
        });
    }

    /// A losing realm with a full treasury may buy peace.
    pub(crate) fn bribe(&mut self, year: i64, x: usize, loser: usize) -> bool {
        let war = &self.wars[x];
        let order = &self.realms[loser].order;
        let income = order.income;
        if order.regime.is_empty() || income <= 0.0 || order.treasury < BRIBE_AT * income || war.turns < 2 {
            return false;
        }
        let (a, b, annal) = (war.a, war.b, war.annal);
        let u = Draws::new(self.seed, "politics.bribe", year, 0).uniform(x as u64);
        if u >= BRIBE * self.mods(loser).peace {
            return false;
        }
        let win = if loser == a { b } else { a };
        let amount = BRIBE_COST * income * EVERY as f64;
        flow(&mut self.realms[loser].order, "bribe paid", -amount);
        if !self.realms[win].order.regime.is_empty() {
            flow(&mut self.realms[win].order, "tribute", amount);
        }
        self.note(Record {
            year,
            kind: "tribute",
            realms: vec![win, loser],
            causes: vec![annal],
            figures: json!({"years": round_to(amount / income, 2), "how": "bribe"}),
            why: vec!["bribe".to_string()],
            ..Default::default()
        });
        true
    }

    /// (factor, amount) a realm's unrest is moved by this turn beyond the ordinary: a dictator's strength.
    pub(crate) fn order_strain(&self, r: usize) -> (f64, f64) {
        let realm = &self.realms[r];
        let (mut factor, mut add) = (1.0, 0.0);
        if let (true, Some(x)) = (realm.order.regime == "dictatorship", realm.ruler) {
            let t = &self.rulers[x].traits;
            let s = 0.5 * (t[5] + t[0]);
            if s >= 0.55 {
                factor = 0.85;
            } else if s < 0.45 {
                add = 0.04 * (0.45 - s) / 0.45;
            }
        }
        (factor, add)
    }

    pub(crate) fn crisis_factor(&self, r: usize, ruler: usize) -> f64 {
        let t = &self.rulers[ruler].traits;
        if self.realms[r].order.regime == "dictatorship" && 0.5 * (t[5] + t[0]) < 0.4 {
            2.0
        } else {
            1.0
        }
    }

    /// Nomadic realms' capitals move now and then.
    pub(crate) fn roam(&mut self, year: i64, now: &Now) {
        for r in 0..self.realms.len() {
            if self.realms[r].ended.is_some() || self.realms[r].order.regime.is_empty() {
                continue;
            }
            let chance = self.mods(r).roam;
            if chance <= 0.0 {
                continue;
            }
            let draws = Draws::new(self.seed, "politics.roam", year, 0);
            if draws.uniform((r * 2) as u64) >= chance {
                continue;
            }
            let old = self.realms[r].capital;
            let members: Vec<usize> = self
                .members(r)
                .into_iter()
                .filter(|&i| i != old && crate::realms::standing(i, now.towns))
                .collect();
            if members.is_empty() {
                continue;
            }
            let new = members[(draws.uniform((r * 2 + 1) as u64) * members.len() as f64) as usize % members.len()];
            self.realms[r].capital = new;
            self.loyal[new] = self.loyal[new].max(0.8);
            self.note(Record {
                year,
                kind: "capital_moved",
                realms: vec![r],
                settlements: vec![old, new],
                figures: json!({"why": "roamed"}),
                ..Default::default()
            });
        }
    }

    // ── changes of regime and stance ──
    #[allow(clippy::too_many_arguments)]
    fn set_regime(&mut self, year: i64, r: usize, new: &str, how: &str, causes: Vec<usize>, why: Vec<String>,
                  now: &Now) {
        let old = self.realms[r].order.regime.clone();
        self.realms[r].order.regime = new.to_string();
        self.realms[r].order.regime_log.push((year, new.to_string()));
        let record = Record {
            year,
            kind: "regime_changed",
            realms: vec![r],
            rulers: self.realms[r].ruler.into_iter().collect(),
            figures: json!({"from": old, "to": new, "how": how}),
            causes,
            why,
            ..Default::default()
        };
        let aid = self.note(record);
        // a ruler of the old order does not stay on by right in a regime that chooses its rulers
        let elects = |id: &str| regime(id).is_some_and(|x| x.succession == "elected");
        if how == "reform" && elects(new) && !elects(&old) {
            self.term_ends(year, r, "reform", vec![aid], now);
        }
    }

    fn set_stance(&mut self, year: i64, r: usize, new: &str, causes: Vec<usize>, why: Vec<String>) {
        let old = self.realms[r].order.stance.clone();
        self.realms[r].order.stance = new.to_string();
        self.realms[r].order.stance_log.push((year, new.to_string()));
        let record = Record {
            year,
            kind: "stance_changed",
            realms: vec![r],
            rulers: self.realms[r].ruler.into_iter().collect(),
            figures: json!({"from": old, "to": new}),
            causes,
            why,
            ..Default::default()
        };
        self.note(record);
    }

    /// A ruler was overthrown by unrest or a coup: perhaps a new order, perhaps a strongman.
    pub(crate) fn after_overthrow(&mut self, w: &World, year: i64, r: usize, causes: Vec<usize>, now: &Now) {
        if self.realms[r].ended.is_some() || self.realms[r].order.regime.is_empty() {
            return;
        }
        let draws = Draws::new(self.seed, "politics.revolution", year, 0);
        let u: [f64; 3] = std::array::from_fn(|k| draws.uniform((r * 4 + k) as u64));
        let f = self.facts(w, r, year, now);
        let current = self.realms[r].order.regime.clone();
        if u[0] < REVOLUTION {
            let new = Self::pick_regime(&f, "rising", u[1], Some(&current), None, Some(&current), true, now);
            if let Some(new) = new {
                self.set_regime(year, r, new, "revolution", causes, vec!["unrest".into()], now);
                return;
            }
        }
        if current != "dictatorship" && u[2] < DICTATOR {
            self.set_regime(year, r, "dictatorship", "coup", causes, vec!["unrest".into()], now);
        }
    }

    pub(crate) fn after_conquest(&mut self, year: i64, r: usize, causes: Vec<usize>, now: &Now) {
        let realm = &self.realms[r];
        if realm.ended.is_some() || realm.order.regime.is_empty() || self.members(r).len() < CONQUEST_AT {
            return;
        }
        let draws = Draws::new(self.seed, "politics.conquest", year, 0);
        let u = [draws.uniform((r * 2) as u64), draws.uniform((r * 2 + 1) as u64)];
        let current = self.realms[r].order.regime.as_str();
        if u[0] < CONQUEST && current != "dictatorship" && current != "feudal" {
            let new = if u[1] < 0.6 { "dictatorship" } else { "feudal" };
            self.set_regime(year, r, new, "conquest", causes, vec!["conquest".into()], now);
        }
    }

    /// Every turn after strain: what a realm needs is lost (at once), or it looks again (by chance).
    pub(crate) fn review(&mut self, w: &World, year: i64, now: &Now) {
        let rate = self.politics.unwrap_or(1.0);
        for r in 0..self.realms.len() {
            if self.realms[r].ended.is_some() || self.realms[r].order.regime.is_empty() {
                continue;
            }
            let mut f = self.facts(w, r, year, now);
            let draws = Draws::new(self.seed, "politics.review", year, 0);
            let u: [f64; 6] = std::array::from_fn(|k| draws.uniform((r * 8 + k) as u64));
            // the regime
            let current = self.realms[r].order.regime.clone();
            let Some(reg) = regime(&current) else { continue };
            let (mut how, mut why, mut new): (&str, &str, Option<&str>) = ("", "", None);
            if !Self::ok(&reg.kind.need, &f, now, true) {
                how = "forced";
                let need = &reg.kind.need;
                let large = need.towns.is_some_and(|(_, hi)| f.towns > need.stay_towns.unwrap_or(hi));
                why = if large { "too large" } else { "lost learning" };
                new = Some(
                    Self::pick_regime(&f, "rose", u[0], None, None, Some(&current), false, now).unwrap_or("feudal"),
                );
                if current == "tribal" && f.towns > 6 {
                    (new, why) = (Some("feudal"), "growth");
                }
            } else if f.towns >= EMPIRE_AT && reg.succession == "elected" && u[1] < OVERSTRETCH {
                (how, why, new) = ("conquest", "empire", Some("dictatorship"));
            } else if f.unrest < 0.5 && u[2] < REFORM * rate {
                let pick = Self::pick_regime(&f, "rose", u[3], Some(&current), None, None, false, now);
                if let Some(pick) = pick.filter(|&p| p != current) {
                    how = "reform";
                    why = if f.wealth > 0.58 && (pick == "merchant" || pick == "oligarchy") {
                        "wealth"
                    } else {
                        "new learning"
                    };
                    new = Some(pick);
                }
            }
            if let Some(new) = new.filter(|&n| n != current) {
                let causes = crate::realms::recent(&self.realms[r], year, 2);
                self.set_regime(year, r, new, how, causes, vec![why.to_string()], now);
                f.regime = new.to_string();
            }
            // the stance
            let current = self.realms[r].order.stance.clone();
            let Some(st) = stance_of(&current) else { continue };
            let mut new = None;
            let mut why: Vec<String> = Vec::new();
            if !Self::ok(&st.need, &f, now, true) {
                let need = &st.need;
                let large = need.towns.is_some() && f.towns > need.stay_towns.unwrap_or(99);
                why.push(if large { "too large" } else { "no longer possible" }.to_string());
                new = Some(Self::pick_stance(&f, "rose", u[4], None, Some(&current), now).unwrap_or("neutral"));
            } else if u[5] < STANCE_REVIEW * rate {
                let roll = Draws::new(self.seed, "politics.stance", year, 0).uniform(r as u64);
                let pick = Self::pick_stance(&f, "rose", roll, Some(&current), None, now);
                if let Some(pick) = pick.filter(|&p| p != current) {
                    new = Some(pick);
                    if f.setback != 0.0 {
                        why.push("after defeat".into());
                    }
                    if f.wealth > 0.6 && pick == "colonialist" {
                        why.push("wealth".into());
                    }
                    if pick == "expansionist" {
                        why.push("ambition".into());
                    }
                }
            }
            if let Some(new) = new.filter(|&n| n != current) {
                let causes = crate::realms::recent(&self.realms[r], year, 2);
                self.set_stance(year, r, new, causes, why);
            }
        }
    }

    // ── colonies at new sites ──
    /// A number for each piece of land joined by land edges: what lies across water.
    fn landmass(w: &World) -> Vec<usize> {
        crate::wordcraft::components(
            w.size,
            w.edges.iter().filter(|e| !e.sea).map(|e| (e.src as usize, e.dst as usize)),
        )
    }

    /// A colonialist realm with coin in hand founds a town on an empty coast across the water from one of its ports.
    pub(crate) fn colonies(&mut self, w: &World, year: i64, now: &mut Now) {
        let rate = self.politics.unwrap_or(1.0);
        let mut mass: Option<Vec<usize>> = None;
        for r in 0..self.realms.len() {
            let realm = &self.realms[r];
            let order = &realm.order;
            if realm.ended.is_some() || order.stance != "colonialist" || order.bankrupt {
                continue;
            }
            let income = order.income;
            if income <= 0.0 || order.treasury < COLONY_AT * income {
                continue;
            }
            let species = realm.species;
            if Draws::new(self.seed, "realms.colony", year, 0).uniform((r * 2) as u64) >= COLONY * rate {
                continue;
            }
            let ports: Vec<usize> = self
                .members(r)
                .into_iter()
                .filter(|&i| w.coast[now.towns.towns[i].row] && crate::realms::standing(i, now.towns))
                .collect();
            if ports.is_empty() {
                continue;
            }
            let mass = mass.get_or_insert_with(|| Self::landmass(w));
            let lived: Vec<usize> =
                now.towns.towns.iter().filter(|t| t.abandoned < 0).map(|t| t.row).collect();
            let cand: Vec<usize> = (0..w.size).filter(|&x| w.coast[x] && !w.ice[x] && !w.drowned[x]).collect();
            if cand.is_empty() {
                continue;
            }
            let site = Draws::new(self.seed, "realms.colony_site", year, 0);
            // ((row, score), port, km)
            let mut best: Option<(usize, f64, usize, f64)> = None;
            for &i in &ports {
                let prow = now.towns.towns[i].row;
                // (an empty coast: no place near it)
                let mut here: Option<(f64, usize, f64)> = None;
                for &row in &cand {
                    let d = km(w, prow, row);
                    if !(d >= COLONY_KM.0 && d <= COLONY_KM.1 && mass[row] != mass[prow]) {
                        continue;
                    }
                    if lived.iter().any(|&other| km(w, row, other) < COLONY_GAP_KM) {
                        continue;
                    }
                    // (people the land supports, by way of life: the best of them)
                    let supports = (0..16).fold(0.0f64, |most, m| most.max(w.capacity[m * w.size + row]));
                    let score = supports * (1.0 + 0.3 * site.uniform(row as u64));
                    if here.is_none_or(|h| score > h.0) {
                        here = Some((score, row, d));
                    }
                }
                if let Some((score, row, d)) = here {
                    if best.is_none_or(|b| score > b.1) {
                        best = Some((row, score, i, d));
                    }
                }
            }
            let Some((row, _, port, far)) = best.filter(|b| b.1 > 0.0) else { continue };
            let people =
                (COLONY_PEOPLE.1 * now.towns.towns[port].size).clamp(COLONY_PEOPLE.0, COLONY_PEOPLE.2);
            let founded =
                now.towns.found_at(w, row, year, species, people, "colony", now.peoples, now.comm, now.below);
            let Some(j) = founded else { continue };
            self.grow(now.towns.towns.len());
            self.near.resize(now.towns.towns.len(), Vec::new());
            (self.owner[j], self.loyal[j], self.joined[j]) = (r as i64, 0.7, year);
            (self.taken_by[j], self.lost_by[j]) = (-1, -1);
            flow(&mut self.realms[r].order, "colony", -COLONY_COST * income);
            let ruler = self.realms[r].ruler;
            if let Some(x) = ruler {
                self.rulers[x].deeds.joined += 1;
            }
            self.note(Record {
                year,
                kind: "colony_founded",
                realms: vec![r],
                settlements: vec![j, port],
                rulers: ruler.into_iter().collect(),
                figures: json!({"km": whole(far), "people": whole(people), "row": row}),
                ..Default::default()
            });
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Mods { war, join, subdue, reach, sea_join, span, levy, defence, coup, crisis, fade, dist, rise, peace, tax, collect, holy, faith, upkeep, learn, trade, border, growth, farm, raid, hire, debt, roam, wealth });
crate::snap_struct!(Order { regime, stance, regime_log, stance_log, treasury, flows, turn, last, income, bankrupt, hired, kin, setback, broke_year, inst });
crate::snap_struct!(Facts { towns, wealth, farming, coast, port, grass, zeal, ambition, faith, unrest, unity, span, warlike, wins, setback, regime, capital });
