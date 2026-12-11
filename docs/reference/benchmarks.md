# Benchmarks: stylized facts of real history to score a run

A run of the simulator is not meant to replay Earth, but a fantasy history reads as plausible when its broad
statistics are similar to real pre-industrial history. This page lists the facts we score against, the range we treat
as "like history", and the sources. `histsim/ensemble.py` measures the same quantities on each run (`stylized()`,
keys `bench: ...`). Each ensemble report ends with a scoring table (`score()`) that gives each benchmark's range, each
seed's value, the mean and a verdict: **within**, **below** or **above**, with the number of seeds within.

The ranges are wide on purpose. The sources disagree, and the simulated world (its size, its number of peoples, its
4,000 years) is not Earth. A verdict outside the range is something to look into, not proof of a fault.

| Measure (ensemble key `bench: ...`) | Range | Real-history basis |
|---|---|---|
| rank-size exponent | 0.8–1.3 | Zipf's law for cities: the size of the city of rank r falls as r^-q with q near 1. Across 73 countries Soo (2005) found a mean Pareto exponent of about 1.1. Gabaix (1999) explains the law. De Vries (1984) found flatter hierarchies (q < 1) in early-modern Europe, the closest data to a pre-industrial world. |
| primacy (largest / second town of a realm) | 1.5–4 | Jefferson (1939), "The law of the primate city": the largest city of a country is typically two to three times the size of the second. Some states are strongly primate (London, Paris), and some are flat. |
| urban share (towns of 5,000+) | 0.05–0.15 | Bairoch (1988): in traditional agrarian societies about 8–13 % of people lived in towns of 5,000 or more. De Vries (1984): Europe was about 6 % urban in 1500 and 10 % in 1800. Song China and the Roman Empire may have reached 10–20 %. |
| realm lifetime median (years) | 80–300 | Arbesman (2011), using Taagepera's 41 empires from 3000 BCE to 600 CE: lifetimes fit an exponential distribution with a mean of about 220 years (median about 150). Ciliberti (2025, *Cliodynamics*) used a larger set and found a median of 210 years and a standard deviation of about the mean, again near-exponential. Taagepera (1978, 1979) gives the size and duration data. The run counts realms that ended; realms still standing are left out. |
| realms ended within 100 years (share) | 0.25–0.65 | An exponential with a mean of 150–250 years ends 33–49 % of states within a century. Small, short-lived polities are more common than in empire lists, so the upper end is wider. |
| wars per realm-century | 1–10 | Levy (1983), *War in the Modern Great Power System 1495–1975*, records 119 great-power wars in 481 years among about 6 powers, roughly 9 war participations per power per century in early-modern Europe. Lesser and more isolated states fought fewer. The run counts each war twice, once for each side, divided by the summed lifetimes of all realms in centuries. |
| tech spread lag median (years) | 200–1500 | The time from a technology's first find to its use across most of a region. Bronze took about 1,000–1,500 years from the Near East (c. 3300 BCE) to Britain and Scandinavia (c. 2000–1800 BCE). Iron took about 500–800 years from Anatolia (c. 1200 BCE) to north-western Europe and China. Writing spread over millennia. Printing reached about 250 European towns within 50 years of 1450 (Dittmar 2011). Comin and Hobijn (2010) put modern cross-country adoption lags at about 45 years. The run measures years from the first find to the first frame in which half of all living places know it, as a median over the technologies that got that far. Per-technology lags are reported for the key technologies. |
| tech spread lag median, towns of 1000+ (years) | 200–1500 | The same lag counted over places of 1,000 people or more only (`SPREAD_TOWN`; round 6). Historical spread is mostly told of towns: Dittmar's 250 printing towns, the bronze and iron dates of excavated settlements, not of every hamlet. The all-places measure is kept beside it, since hamlets that never learn a technology are a fact of the model too. Read from the frames' per-place `know` bits. |
| worst plague deaths (share) | 0.25–0.6 | The Black Death (1346–53) killed about 30–50 % of Europe's people (Ziegler 1969; Herlihy 1997), up to 60 % by Benedictow (2004). The Justinianic plague and the 1520s smallpox epidemics in the Americas were of similar or greater scale. The run takes the largest single plague (annals `plague`, or the events log's plagues). Where the record carries `share` (the `[disease]` part, from round 5's fix-up), that is the dead over the people of the lands it reached (each stricken place and the country round it, counted once), as the Black Death's 30–50 % is of Europe, not of the world; older records fall back to a share of the world's people that year. A run with no great pandemic scores "below". |
| famines per realm-century | 0.5–3 | Ó Gráda (2009), *Famine: A Short History*, and Campbell (2010) on medieval England: a pre-modern state met a major famine every few decades. Examples are England's Great Famine of 1315–17 and the famines of the 1290s and 1430s. Mallory (1926) counted 1,828 famines in China in 2,019 years over all of its provinces. The run counts annals `famine` records divided by realm-centuries, and also reports famines per century world-wide. |

Method notes (round 5 fix-up). The rank-size exponent is fitted by least squares of log size on log rank over the largest 100 living places (`RANK_TOP`), the upper tail where Zipf's law is stated, not over every hamlet; that is the usual practice (cities above a size threshold, or the top N), so the measure stands. Its low values (0.6–0.65) were the model's: towns grew to what their own land, trade and market gave, and nothing drew a realm's wealth to its seat. Capitals now draw on their realm (`politics.capital_pull`).

Also reported, without a range: the mean and quartiles of realm lifetimes, the number of realms ended, the summed
realm-centuries, the largest town's share of all town people, the number of technologies that spread to half the
places, and `annals: <kind>`, a count of every annals kind in the run.

## Sources

- Arbesman, S. (2011). The life-spans of empires. *Historical Methods* 44(3): 127–129.
- Bairoch, P. (1988). *Cities and Economic Development: From the Dawn of History to the Present*. University of Chicago Press.
- Benedictow, O. J. (2004). *The Black Death 1346–1353: The Complete History*. Boydell.
- Campbell, B. M. S. (2010). Nature as historical protagonist: environment and society in pre-industrial England. *Economic History Review* 63(2): 281–314.
- Ciliberti, S. (2025). On the life-spans of empires. *Cliodynamics* 16(2).
- Comin, D. and Hobijn, B. (2010). An exploration of technology diffusion. *American Economic Review* 100(5): 2031–2059.
- de Vries, J. (1984). *European Urbanization 1500–1800*. Methuen.
- Dittmar, J. (2011). Information technology and economic change: the impact of the printing press. *Quarterly Journal of Economics* 126(3): 1133–1172.
- Gabaix, X. (1999). Zipf's law for cities: an explanation. *Quarterly Journal of Economics* 114(3): 739–767.
- Herlihy, D. (1997). *The Black Death and the Transformation of the West*. Harvard University Press.
- Jefferson, M. (1939). The law of the primate city. *Geographical Review* 29(2): 226–232.
- Levy, J. S. (1983). *War in the Modern Great Power System, 1495–1975*. University Press of Kentucky.
- Mallory, W. H. (1926). *China: Land of Famine*. American Geographical Society.
- Ó Gráda, C. (2009). *Famine: A Short History*. Princeton University Press.
- Soo, K. T. (2005). Zipf's law for cities: a cross-country investigation. *Regional Science and Urban Economics* 35(3): 239–263.
- Taagepera, R. (1978, 1979). Size and duration of empires: systematics of size; growth-decline curves, 3000 to 600 B.C. and 600 B.C. to 600 A.D. *Social Science Research* 7: 180–196; 8: 115–138; *Social Science History* 3: 115–138.
- Turchin, P. et al. (2015). Seshat: the Global History Databank. *Cliodynamics* 6(1). Polity durations from Seshat are a later source for these ranges.
- Ziegler, P. (1969). *The Black Death*. Collins.

Web check: Arbesman's figure and the Ciliberti replication were confirmed through
[Gwern's copy of Arbesman 2011](https://Www.Gwern.net/doc/history/2011-arbesman.pdf) and
[Cliodynamics](https://escholarship.org/uc/cliodynamics/16/2). The other ranges come from the cited works as they are
commonly summarised. Check them against the originals before publishing any claim.
