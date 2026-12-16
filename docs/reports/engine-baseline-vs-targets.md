# Engine baseline against the research targets

16 December 2026. Step 0 of `docs/simulation-development-plan.md`. Measured with `core/examples/measure.rs` on worlds `poc`,
`wet` and `second`, seeds 1 and 2, 3,000 years each, realistic mode (every added part off), engine at the commit after step 0.
Six runs: small numbers, read as a first look, not as a baseline to test against (that needs the 48-run ensemble).
Targets are the measured ones from `docs/research/histsim-dossier/decisions-and-targets.md` (v5); the populations differ
(western Eurasia and China, human lifespans), so these are diagnostics, not pass marks.

| Measure | This engine (six runs) | Target | Reading |
|---|---|---|---|
| Realm founding-to-end, median | 45, 65, 175, 235, 235 y (one run had no realm end) | median 210, mean 298 (Ciliberti) | inside the band in half the runs; two worlds with many short realms |
| Mature-size duration D, median | 30, 50, 70, 135, 140, 295 y | median 130, mean 215 (Taagepera, 41 large empires) | low where realms are small; the sample is not comparable until size is scaled to the map |
| Reign tenure, mean | 21 to 28 y (44 in one run) | 21.6 / 12.4 / 9.1 y by succession law (Kokkonen and Sundell) | near the primogeniture figure; no short reigns |
| Reigns ended by deposition | 1 to 5% (overthrown or in battle) | 16% (primogeniture), 49% (election), 57% (agnatic seniority) | **far too peaceful**: succession is the largest gap |
| Succeeded as heir | 14 to 63% | son succeeds 56 / 25 / 22% | not comparable yet (heir is not always a son) |
| Interstate wars, gaps | dispersion (variance / mean squared of gaps) 0.5 to 10; 1.0 is Poisson | Poisson after 1500 (Cirillo and Taleb) | clumped in the busiest runs |
| War duration | median 5 y in every run | mean about 15 months, 17% three years or more (Powell) | **cannot be judged**: realms step every 5 years, so no war is shorter than 5 |
| War endings | peace 70 to 95%, rest fell, broke, no front | settlement 64% soft prior | no total-victory ending is told as such |
| Records with a cause | 13 to 28% | any event traces to a root in three hops | the three-hop test passes trivially (97 to 99.8% within three links, longest chain 5 to 10) because most records are roots: 72 to 87% have no recorded cause. This is the deferred "no reason known" work |

## What the map looks like (the user's observations)

At the end of 3,000 years the share of habitable land inside a realm's market territory (rows served by a town a realm holds)
is 11% in realistic mode (dry grass 8%, mountain 7%). People live on 40% of habitable land. Towns are all human lowland, with highland towns where they delve; **no forest
folk town forms in any run** (they have no hold), and halls under the mountains average six a run (zero in two worlds).

## Added parts (this session): the same runs with the modes on

Means over the same six worlds and seeds; realistic is today's engine, which the default scenario keeps.

| | Realistic | Enhanced | Fantastical |
|---|---|---|---|
| Realms founded | 39 | 73 | 229 |
| of them confederacies | 0 | 20 | 162 |
| Standing at the end | 22 | 23 | 29 |
| Confederacies standing | 0 | 1.2 | 7.8 |
| Median confederacy life (y) | | 50 to 80 | 70 to 85 |
| Living towns | 504 | 1,318 | 1,325 |
| Forest folk towns | 0 | 123 | 123 |
| Highland towns | 33 | 111 | 119 |
| Halls under mountains | 6 | 12 | 56 |
| Land inside a realm's territory or claim | 11% | 20% | 24% |
| of dry grass / of mountain | 8% / 7% | 16% / 16% | 21% / 19% |
| Wars | 84 | 126 | 208 |

Read with care: realistic territory counts market areas only; the others add claims. Realm counts rise partly through
churn (a confederacy falls after about 55 years and its hub founds another after a rest of 40). Seeds differ a great deal,
so with six runs a side only large shifts are real.

Checked: the realistic run of `poc` seed 1 equals the run recorded before any added part, field for field (the reach figure
excepted, whose definition changed); `cargo test --release` passes, including the state round trip with enhanced and
fantastical on.
