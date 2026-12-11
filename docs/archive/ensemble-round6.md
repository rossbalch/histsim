# Round 6 ensemble: sixteen worlds, three histories each (9 December 2026)

Final code of round 6 (climate controls, the round 5 fixes and the fix-up). Seeds 1 to 3, 4,000 years each, 48 histories. The full per-world tables, with the benchmark section, follow the summary.

## Summary

Benchmark means within range: 80 of 100 on the ten Earth-like worlds (76 before the fix-up), 43 of 60 on the six climate worlds (30 before). The extreme worlds are reported, not tuned toward Earth's history.

| world | climate (temperature, rainfall) | people (M) | places | realms ever | wars | bankruptcies | outside range (mean) |
|---|---|---|---|---|---|---|---|
| poc2 | 0, 0 | 88 | 1,590 | 71 | 295 | 8.3 | realm lifetime 304 (just above), ended within 100 y 0.24 |
| second2 | 0, 0 | 53 | 260 | 16 | 59 | 0.3 | most: one small one-species world |
| third2 | 0, 0 | 125 | 2,310 | 87 | 270 | 7.3 | none |
| fourth | 0, 0 | 80 | 1,700 | 74 | 372 | 14.7 | realm lifetime 339 |
| fifth | 0, 0 | 98 | 1,400 | 51 | 173 | 4.7 | primacy 4.05, worst plague 0.24 |
| sixth | 0, 0 | 41 | 961 | 39 | 103 | 2 | wars 0.87, tech lag 1,640 (towns-only 467 within) |
| seventh | 0, 0 | 111 | 2,270 | 128 | 527 | 43 | tech lag 1,510 (towns-only 750 within), famines 0.50 |
| wet | 0, wet | 34 | 408 | 56 | 89 | 2 | wars 0.83 |
| tilted | 0, 0 (tilt) | 107 | 1,310 | 68 | 299 | 7.7 | primacy 4.41 |
| large | 0, 0 | 340 | 2,820 | 135 | 651 | 18.3 | rank-size 0.74 |
| frost | -0.85, 0 | 2.8 | 13 | 1.7 | 0 | 0 | a few hunting towns, almost no states |
| boreal | -0.4, +0.3 | 76 | 1,080 | 38 | 137 | 5.7 | worst plague 0.25 (edge) |
| hothouse | +0.8, +0.6 | 96 | 1,550 | 64 | 300 | 5 | primacy 4.46 |
| dune | +0.8, -0.85 | 11 | 133 | 11 | 33 | 1.7 | few towns, long-lived oasis realms, few wars |
| randomA | drawn +0.847, -0.174 | 208 | 2,830 | 182 | 1,000 | 20.7 | rank-size 0.75, famines 0.47 |
| randomB | drawn +0.514, -0.684 | 5.2 | 40 | 2.3 | 0.7 | 0 | few towns, almost no states |


## poc2: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 64.7 | 98.1 | 101 | 88 | 16.6 | 64.7 | 101 |
| languages | 379 | 265 | 423 | 356 | 66.6 | 265 | 423 |
| places | 1056 | 1793 | 1917 | 1.59e+03 | 380 | 1056 | 1917 |
| size gini | 0.804 | 0.803 | 0.785 | 0.798 | 0.00858 | 0.785 | 0.804 |
| top 10% share | 0.724 | 0.736 | 0.704 | 0.721 | 0.0132 | 0.704 | 0.736 |
| realms standing | 27 | 32 | 33 | 30.7 | 2.62 | 27 | 33 |
| realms ever | 60 | 88 | 64 | 70.7 | 12.4 | 60 | 88 |
| wars | 139 | 352 | 395 | 295 | 112 | 139 | 395 |
| realms ever: human | 52 | 81 | 63 | 65.3 | 12 | 52 | 81 |
| realms ever: highland | 8 | 7 | 0 | 5 | 3.56 | 0 | 8 |
| realms ever: forest | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| wars: stronger | 100 | 282 | 273 | 218 | 83.8 | 100 | 282 |
| wars: other faith | 76 | 189 | 183 | 149 | 51.9 | 76 | 189 |
| wars: lost lands | 22 | 96 | 150 | 89.3 | 52.5 | 22 | 150 |
| wars: rich neighbour | 15 | 31 | 37 | 27.7 | 9.29 | 15 | 37 |
| wars: covets | 39 | 61 | 87 | 62.3 | 19.6 | 39 | 87 |
| wars: better arms | 54 | 144 | 167 | 122 | 48.8 | 54 | 167 |
| wars: feud | 1 | 16 | 9 | 8.67 | 6.13 | 1 | 16 |
| realms: regime tribal | 1 | 4 | 1 | 2 | 1.41 | 1 | 4 |
| realms: regime feudal | 7 | 2 | 6 | 5 | 2.16 | 2 | 7 |
| realms: regime oligarchy | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: regime merchant | 3 | 3 | 5 | 3.67 | 0.943 | 3 | 5 |
| realms: regime republic | 10 | 12 | 10 | 10.7 | 0.943 | 10 | 12 |
| realms: regime commune | 3 | 1 | 1 | 1.67 | 0.943 | 1 | 3 |
| realms: regime dictatorship | 3 | 9 | 10 | 7.33 | 3.09 | 3 | 10 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 10 | 12 | 19 | 13.7 | 3.86 | 10 | 19 |
| realms: stance expansionist | 2 | 2 | 0 | 1.33 | 0.943 | 0 | 2 |
| realms: stance isolationist | 8 | 5 | 3 | 5.33 | 2.05 | 3 | 8 |
| realms: stance colonialist | 4 | 4 | 5 | 4.33 | 0.471 | 4 | 5 |
| realms: stance city_state | 1 | 4 | 4 | 3 | 1.41 | 1 | 4 |
| realms: stance nomadic | 2 | 5 | 2 | 3 | 1.41 | 2 | 5 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.86 | 1.87 | 1.75 | 1.83 | 0.0526 | 1.75 | 1.87 |
| regime changes | 102 | 244 | 248 | 198 | 67.9 | 102 | 248 |
| stance changes | 107 | 210 | 173 | 163 | 42.6 | 107 | 210 |
| coups | 6 | 17 | 9 | 10.7 | 4.64 | 6 | 17 |
| marriages | 26 | 70 | 97 | 64.3 | 29.3 | 26 | 97 |
| bankruptcies | 1 | 13 | 11 | 8.33 | 5.25 | 1 | 13 |
| defections | 2 | 20 | 17 | 13 | 7.87 | 2 | 20 |
| tributes and bribes | 93 | 240 | 281 | 205 | 80.7 | 93 | 281 |
| hirings of swords | 4 | 8 | 3 | 5 | 2.16 | 3 | 8 |
| development: wealth, tribal | 0.548 | 0.382 | 0.682 | 0.537 | 0.123 | 0.382 | 0.682 |
| development: technologies, tribal | 34 | 26 | 60 | 40 | 14.5 | 26 | 60 |
| development: wealth, feudal | 0.454 | 0.483 | 0.412 | 0.449 | 0.0292 | 0.412 | 0.483 |
| development: technologies, feudal | 83.1 | 77 | 87.7 | 82.6 | 4.37 | 77 | 87.7 |
| development: wealth, oligarchy | - | 0.442 | - | 0.442 | 0 | 0.442 | 0.442 |
| development: technologies, oligarchy | - | 64 | - | 64 | 0 | 64 | 64 |
| development: wealth, merchant | 0.864 | 0.828 | 0.713 | 0.802 | 0.0645 | 0.713 | 0.864 |
| development: technologies, merchant | 118 | 113 | 100 | 110 | 7.34 | 100 | 118 |
| development: wealth, republic | 0.553 | 0.502 | 0.584 | 0.546 | 0.034 | 0.502 | 0.584 |
| development: technologies, republic | 114 | 117 | 118 | 117 | 1.85 | 114 | 118 |
| development: wealth, commune | 0.537 | 0.552 | 0.32 | 0.47 | 0.106 | 0.32 | 0.552 |
| development: technologies, commune | 109 | 120 | 84 | 104 | 15.1 | 84 | 120 |
| development: wealth, dictatorship | 0.625 | 0.498 | 0.512 | 0.545 | 0.0569 | 0.498 | 0.625 |
| development: technologies, dictatorship | 120 | 109 | 105 | 111 | 6.35 | 105 | 120 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 20 | 30 | 24 | 24.7 | 4.11 | 20 | 30 |
| realms ever: regime feudal | 27 | 45 | 37 | 36.3 | 7.36 | 27 | 45 |
| realms ever: regime oligarchy | 9 | 12 | 20 | 13.7 | 4.64 | 9 | 20 |
| realms ever: regime merchant | 21 | 40 | 19 | 26.7 | 9.46 | 19 | 40 |
| realms ever: regime republic | 19 | 33 | 32 | 28 | 6.38 | 19 | 33 |
| realms ever: regime commune | 4 | 10 | 17 | 10.3 | 5.31 | 4 | 17 |
| realms ever: regime dictatorship | 16 | 24 | 26 | 22 | 4.32 | 16 | 26 |
| realms ever: regime theocracy | 3 | 4 | 7 | 4.67 | 1.7 | 3 | 7 |
| realms ever: stance neutral | 36 | 52 | 48 | 45.3 | 6.8 | 36 | 52 |
| realms ever: stance expansionist | 24 | 35 | 33 | 30.7 | 4.78 | 24 | 35 |
| realms ever: stance isolationist | 33 | 42 | 28 | 34.3 | 5.79 | 28 | 42 |
| realms ever: stance colonialist | 7 | 14 | 10 | 10.3 | 2.87 | 7 | 14 |
| realms ever: stance city_state | 14 | 30 | 17 | 20.3 | 6.94 | 14 | 30 |
| realms ever: stance nomadic | 13 | 20 | 10 | 14.3 | 4.19 | 10 | 20 |
| successions by claim | 9 | 20 | 26 | 18.3 | 7.04 | 9 | 26 |
| wars: plunder | 10 | 41 | 47 | 32.7 | 16.2 | 10 | 47 |
| wars: hire | 3 | 7 | 5 | 5 | 1.63 | 3 | 7 |
| wars: raid | 8 | 11 | 46 | 21.7 | 17.2 | 8 | 46 |
| wars: expansion | 13 | 35 | 33 | 27 | 9.93 | 13 | 35 |
| wars: a side hired swords (not a reason) | 4 | 8 | 3 | 5 | 2.16 | 3 | 8 |
| colonial joins | 4 | 27 | 38 | 23 | 14.2 | 4 | 38 |
| plunder carried off at a peace | 2 | 17 | 24 | 14.3 | 9.18 | 2 | 24 |
| wealth sd | 0.184 | 0.149 | 0.159 | 0.164 | 0.0145 | 0.149 | 0.184 |
| wealth gini | 0.2 | 0.158 | 0.177 | 0.178 | 0.017 | 0.158 | 0.2 |
| places knowing smelting | 1037 | 1769 | 1861 | 1.56e+03 | 369 | 1037 | 1861 |
| first smelting | 1570 | 1530 | 1210 | 1.44e+03 | 161 | 1210 | 1570 |
| places knowing bronze-working | 1025 | 1716 | 1801 | 1.51e+03 | 348 | 1025 | 1801 |
| first bronze-working | 1680 | 1560 | 1340 | 1.53e+03 | 141 | 1340 | 1680 |
| places knowing iron-working | 943 | 1572 | 1641 | 1.39e+03 | 314 | 943 | 1641 |
| first iron-working | 2220 | 2010 | 1640 | 1.96e+03 | 240 | 1640 | 2220 |
| places knowing steelmaking | 837 | 1485 | 1494 | 1.27e+03 | 308 | 837 | 1494 |
| first steelmaking | 2460 | 2250 | 1940 | 2.22e+03 | 214 | 1940 | 2460 |
| places knowing papermaking | 961 | 1699 | 1765 | 1.48e+03 | 364 | 961 | 1765 |
| first papermaking | 1620 | 1350 | 1160 | 1.38e+03 | 189 | 1160 | 1620 |
| places knowing minting | 953 | 1761 | 1801 | 1.5e+03 | 391 | 953 | 1801 |
| first minting | 1900 | 1560 | 1630 | 1.7e+03 | 147 | 1560 | 1900 |
| places knowing shipbuilding | 1034 | 1762 | 1873 | 1.56e+03 | 372 | 1034 | 1873 |
| first shipbuilding | 1640 | 1620 | 1540 | 1.6e+03 | 43.2 | 1540 | 1640 |
| annals: abandoned | 398 | 493 | 352 | 414 | 58.7 | 352 | 493 |
| annals: bankruptcy | 1 | 13 | 11 | 8.33 | 5.25 | 1 | 13 |
| annals: battle | 177 | 435 | 517 | 376 | 145 | 177 | 517 |
| annals: capital_moved | 48 | 126 | 67 | 80.3 | 33.2 | 48 | 126 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 32 | 34 | 33 | 33 | 0.816 | 32 | 34 |
| annals: colony_founded | 8 | 40 | 17 | 21.7 | 13.5 | 8 | 40 |
| annals: converted | 346 | 830 | 883 | 686 | 242 | 346 | 883 |
| annals: coup | 6 | 17 | 9 | 10.7 | 4.64 | 6 | 17 |
| annals: crowned | 1578 | 3020 | 2866 | 2.49e+03 | 647 | 1578 | 3020 |
| annals: defection | 2 | 20 | 17 | 13 | 7.87 | 2 | 20 |
| annals: delta_grown | 29 | 29 | 29 | 29 | 0 | 29 | 29 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 1963 | 2870 | 2906 | 2.58e+03 | 436 | 1963 | 2906 |
| annals: earthquake | 170 | 175 | 177 | 174 | 2.94 | 170 | 177 |
| annals: eruption | 63 | 56 | 44 | 54.3 | 7.85 | 44 | 63 |
| annals: faith_died | 173 | 437 | 328 | 313 | 108 | 173 | 437 |
| annals: faith_founded | 187 | 427 | 328 | 314 | 98.5 | 187 | 427 |
| annals: faith_split | 13 | 35 | 41 | 29.7 | 12 | 13 | 41 |
| annals: famine | 195 | 410 | 381 | 329 | 95.3 | 195 | 410 |
| annals: flood | 106 | 100 | 141 | 116 | 18.1 | 100 | 141 |
| annals: founded | 1178 | 2024 | 2060 | 1.75e+03 | 408 | 1178 | 2060 |
| annals: glacier_advance | 63 | 37 | 41 | 47 | 11.4 | 37 | 63 |
| annals: glacier_retreat | 43 | 37 | 40 | 40 | 2.45 | 37 | 43 |
| annals: heir_named | 477 | 852 | 772 | 700 | 161 | 477 | 852 |
| annals: hired | 4 | 8 | 3 | 5 | 2.16 | 3 | 8 |
| annals: institution | 319 | 434 | 446 | 400 | 57.2 | 319 | 446 |
| annals: joined | 438 | 819 | 855 | 704 | 189 | 438 | 855 |
| annals: marriage | 26 | 70 | 97 | 64.3 | 29.3 | 26 | 97 |
| annals: migration | 12 | 17 | 16 | 15 | 2.16 | 12 | 17 |
| annals: mining | 131 | 164 | 11 | 102 | 65.7 | 11 | 164 |
| annals: named | 1178 | 2024 | 2060 | 1.75e+03 | 408 | 1178 | 2060 |
| annals: peace | 163 | 394 | 418 | 325 | 115 | 163 | 418 |
| annals: personal_union | 14 | 24 | 20 | 19.3 | 4.11 | 14 | 24 |
| annals: plague | 22 | 29 | 31 | 27.3 | 3.86 | 22 | 31 |
| annals: razed | 38 | 70 | 75 | 61 | 16.4 | 38 | 75 |
| annals: realm_fell | 32 | 50 | 27 | 36.3 | 9.88 | 27 | 50 |
| annals: realm_founded | 60 | 88 | 64 | 70.7 | 12.4 | 60 | 88 |
| annals: regime_changed | 102 | 244 | 248 | 198 | 67.9 | 102 | 248 |
| annals: resettled | 276 | 262 | 209 | 249 | 28.9 | 209 | 276 |
| annals: rising | 75 | 475 | 225 | 258 | 165 | 75 | 475 |
| annals: river_moved | 12 | 13 | 26 | 17 | 6.38 | 12 | 26 |
| annals: ruler_died | 1013 | 1861 | 1802 | 1.56e+03 | 387 | 1013 | 1861 |
| annals: ruler_left | 506 | 1076 | 1001 | 861 | 253 | 506 | 1076 |
| annals: sacked | 242 | 545 | 479 | 422 | 130 | 242 | 545 |
| annals: sea_fell | 9 | 18 | 20 | 15.7 | 4.78 | 9 | 20 |
| annals: sea_rose | 5 | 21 | 24 | 16.7 | 8.34 | 5 | 24 |
| annals: stance_changed | 107 | 210 | 173 | 163 | 42.6 | 107 | 210 |
| annals: struck | 2591 | 3756 | 2276 | 2.87e+03 | 637 | 2276 | 3756 |
| annals: subdued | 528 | 1015 | 1070 | 871 | 244 | 528 | 1070 |
| annals: succession_crisis | 116 | 234 | 226 | 192 | 53.8 | 116 | 234 |
| annals: sundered | 6 | 8 | 12 | 8.67 | 2.49 | 6 | 12 |
| annals: taken | 128 | 308 | 334 | 257 | 91.6 | 128 | 334 |
| annals: tribute | 93 | 240 | 281 | 205 | 80.7 | 93 | 281 |
| annals: war | 139 | 352 | 395 | 295 | 112 | 139 | 395 |
| bench: rank-size exponent | 0.938 | 0.755 | 0.883 | 0.859 | 0.0768 | 0.755 | 0.938 |
| bench: urban share (towns of 5000+) | 0.127 | 0.146 | 0.115 | 0.129 | 0.0128 | 0.115 | 0.146 |
| bench: largest town share of town people | 0.06 | 0.0531 | 0.0556 | 0.0562 | 0.00285 | 0.0531 | 0.06 |
| bench: primacy (largest / second town of a realm) | 3.83 | 3.09 | 2.66 | 3.2 | 0.482 | 2.66 | 3.83 |
| bench: realms ended | 33 | 56 | 31 | 40 | 11.3 | 31 | 56 |
| bench: realm lifetime median (years) | 235 | 252 | 425 | 304 | 85.7 | 235 | 425 |
| bench: realm lifetime mean (years) | 322 | 410 | 578 | 436 | 106 | 322 | 578 |
| bench: realm lifetime quartiles (years) | 90-535 | 95-536 | 170-818 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.303 | 0.268 | 0.161 | 0.244 | 0.0603 | 0.161 | 0.303 |
| bench: realm-centuries | 323 | 592 | 546 | 487 | 118 | 323 | 592 |
| bench: wars per realm-century | 0.86 | 1.19 | 1.45 | 1.16 | 0.24 | 0.86 | 1.45 |
| bench: famines per century (world) | 4.88 | 10.2 | 9.53 | 8.22 | 2.38 | 4.88 | 10.2 |
| bench: famines per realm-century | 0.604 | 0.692 | 0.697 | 0.664 | 0.0431 | 0.604 | 0.697 |
| bench: worst plague deaths (share) | 0.406 | 0.295 | 0.377 | 0.359 | 0.047 | 0.295 | 0.406 |
| bench: technologies spread to half the places | 113 | 113 | 115 | 114 | 0.943 | 113 | 115 |
| bench: tech spread lag median (years) | 890 | 700 | 830 | 807 | 79.3 | 700 | 890 |
| bench: technologies spread to half the towns (1000+) | 114 | 117 | 117 | 116 | 1.41 | 114 | 117 |
| bench: tech spread lag median, towns of 1000+ (years) | 585 | 580 | 460 | 542 | 57.8 | 460 | 585 |
| bench: spread lag smelting (years) | 580 | 620 | 490 | 563 | 54.4 | 490 | 620 |
| bench: spread lag bronze-working (years) | 970 | 840 | 810 | 873 | 69.4 | 810 | 970 |
| bench: spread lag iron-working (years) | 830 | 690 | 960 | 827 | 110 | 690 | 960 |
| bench: spread lag steelmaking (years) | 1040 | 700 | 910 | 883 | 140 | 700 | 1040 |
| bench: spread lag papermaking (years) | 930 | 600 | 390 | 640 | 222 | 390 | 930 |
| bench: spread lag minting (years) | 850 | 890 | 520 | 753 | 166 | 520 | 890 |
| bench: spread lag shipbuilding (years) | 1060 | 730 | 510 | 767 | 226 | 510 | 1060 |
| cards | 1311 | 2527 | 2456 | 2.1e+03 | 557 | 1311 | 2527 |
| cards: ruler | 199 | 485 | 464 | 383 | 130 | 199 | 485 |
| cards: rare or better | 115 | 240 | 226 | 194 | 55.9 | 115 | 240 |
| bonds | 5847 | 30857 | 24425 | 2.04e+04 | 1.06e+04 | 5847 | 30857 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.938 | 0.755 | 0.883 | 0.859 | within | 2/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 3.83 | 3.09 | 2.66 | 3.2 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.127 | 0.146 | 0.115 | 0.129 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 235 | 252 | 425 | 304 | above | 2/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.303 | 0.268 | 0.161 | 0.244 | below | 2/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0.86 | 1.19 | 1.45 | 1.16 | within | 2/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 890 | 700 | 830 | 807 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 585 | 580 | 460 | 542 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.406 | 0.295 | 0.377 | 0.359 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.604 | 0.692 | 0.697 | 0.664 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## second2: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 65 | 61.3 | 31.7 | 52.7 | 14.9 | 31.7 | 65 |
| languages | 175 | 186 | 261 | 207 | 38.2 | 175 | 261 |
| places | 314 | 291 | 175 | 260 | 60.8 | 175 | 314 |
| size gini | 0.823 | 0.856 | 0.802 | 0.827 | 0.022 | 0.802 | 0.856 |
| top 10% share | 0.772 | 0.799 | 0.739 | 0.77 | 0.0247 | 0.739 | 0.799 |
| realms standing | 10 | 10 | 7 | 9 | 1.41 | 7 | 10 |
| realms ever | 24 | 16 | 8 | 16 | 6.53 | 8 | 24 |
| wars | 91 | 81 | 6 | 59.3 | 37.9 | 6 | 91 |
| realms ever: human | 24 | 16 | 8 | 16 | 6.53 | 8 | 24 |
| wars: stronger | 71 | 62 | 4 | 45.7 | 29.7 | 4 | 71 |
| wars: other faith | 45 | 35 | 2 | 27.3 | 18.4 | 2 | 45 |
| wars: lost lands | 31 | 25 | 0 | 18.7 | 13.4 | 0 | 31 |
| wars: rich neighbour | 15 | 6 | 2 | 7.67 | 5.44 | 2 | 15 |
| wars: covets | 24 | 18 | 2 | 14.7 | 9.29 | 2 | 24 |
| wars: better arms | 35 | 22 | 1 | 19.3 | 14 | 1 | 35 |
| wars: feud | 4 | 2 | 0 | 2 | 1.63 | 0 | 4 |
| realms: regime tribal | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime feudal | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime oligarchy | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: regime merchant | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime republic | 5 | 4 | 3 | 4 | 0.816 | 3 | 5 |
| realms: regime commune | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime dictatorship | 2 | 6 | 2 | 3.33 | 1.89 | 2 | 6 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 2 | 5 | 5 | 4 | 1.41 | 2 | 5 |
| realms: stance expansionist | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: stance isolationist | 4 | 4 | 1 | 3 | 1.41 | 1 | 4 |
| realms: stance colonialist | 2 | 0 | 1 | 1 | 0.816 | 0 | 2 |
| realms: stance city_state | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance nomadic | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.94 | 1.94 | 1.92 | 1.93 | 0.00794 | 1.92 | 1.94 |
| regime changes | 83 | 73 | 21 | 59 | 27.2 | 21 | 83 |
| stance changes | 74 | 79 | 16 | 56.3 | 28.6 | 16 | 79 |
| coups | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| marriages | 23 | 24 | 2 | 16.3 | 10.1 | 2 | 24 |
| bankruptcies | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| defections | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| tributes and bribes | 63 | 63 | 5 | 43.7 | 27.3 | 5 | 63 |
| hirings of swords | 4 | 1 | 0 | 1.67 | 1.7 | 0 | 4 |
| development: wealth, tribal | - | - | - | - | - | - | - |
| development: technologies, tribal | - | - | - | - | - | - | - |
| development: wealth, feudal | - | - | - | - | - | - | - |
| development: technologies, feudal | - | - | - | - | - | - | - |
| development: wealth, oligarchy | 0.573 | - | - | 0.573 | 0 | 0.573 | 0.573 |
| development: technologies, oligarchy | 118 | - | - | 118 | 0 | 118 | 118 |
| development: wealth, merchant | 0.404 | - | 0.686 | 0.545 | 0.141 | 0.404 | 0.686 |
| development: technologies, merchant | 115 | - | 100 | 108 | 7.5 | 100 | 115 |
| development: wealth, republic | 0.541 | 0.56 | 0.524 | 0.542 | 0.0148 | 0.524 | 0.56 |
| development: technologies, republic | 119 | 118 | 110 | 116 | 3.94 | 110 | 119 |
| development: wealth, commune | 0.42 | - | 0.496 | 0.458 | 0.038 | 0.42 | 0.496 |
| development: technologies, commune | 120 | - | 111 | 116 | 4.5 | 111 | 120 |
| development: wealth, dictatorship | 0.508 | 0.499 | 0.548 | 0.519 | 0.0211 | 0.499 | 0.548 |
| development: technologies, dictatorship | 115 | 119 | 115 | 116 | 1.96 | 115 | 119 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 3 | 2 | 2 | 2.33 | 0.471 | 2 | 3 |
| realms ever: regime feudal | 5 | 7 | 3 | 5 | 1.63 | 3 | 7 |
| realms ever: regime oligarchy | 7 | 3 | 1 | 3.67 | 2.49 | 1 | 7 |
| realms ever: regime merchant | 14 | 6 | 2 | 7.33 | 4.99 | 2 | 14 |
| realms ever: regime republic | 20 | 16 | 5 | 13.7 | 6.34 | 5 | 20 |
| realms ever: regime commune | 4 | 5 | 3 | 4 | 0.816 | 3 | 5 |
| realms ever: regime dictatorship | 5 | 7 | 2 | 4.67 | 2.05 | 2 | 7 |
| realms ever: regime theocracy | 1 | 2 | 0 | 1 | 0.816 | 0 | 2 |
| realms ever: stance neutral | 20 | 15 | 6 | 13.7 | 5.79 | 6 | 20 |
| realms ever: stance expansionist | 8 | 12 | 2 | 7.33 | 4.11 | 2 | 12 |
| realms ever: stance isolationist | 14 | 8 | 5 | 9 | 3.74 | 5 | 14 |
| realms ever: stance colonialist | 4 | 6 | 2 | 4 | 1.63 | 2 | 6 |
| realms ever: stance city_state | 9 | 3 | 1 | 4.33 | 3.4 | 1 | 9 |
| realms ever: stance nomadic | 5 | 6 | 1 | 4 | 2.16 | 1 | 6 |
| successions by claim | 13 | 6 | 1 | 6.67 | 4.92 | 1 | 13 |
| wars: plunder | 15 | 6 | 2 | 7.67 | 5.44 | 2 | 15 |
| wars: hire | 3 | 1 | 0 | 1.33 | 1.25 | 0 | 3 |
| wars: raid | 26 | 18 | 1 | 15 | 10.4 | 1 | 26 |
| wars: expansion | 13 | 7 | 2 | 7.33 | 4.5 | 2 | 13 |
| wars: a side hired swords (not a reason) | 4 | 1 | 0 | 1.67 | 1.7 | 0 | 4 |
| colonial joins | 0 | 1 | 2 | 1 | 0.816 | 0 | 2 |
| plunder carried off at a peace | 5 | 0 | 1 | 2 | 2.16 | 0 | 5 |
| wealth sd | 0.145 | 0.15 | 0.136 | 0.144 | 0.00589 | 0.136 | 0.15 |
| wealth gini | 0.155 | 0.17 | 0.145 | 0.156 | 0.0101 | 0.145 | 0.17 |
| places knowing smelting | 311 | 288 | 173 | 257 | 60.4 | 173 | 311 |
| first smelting | 1310 | 1420 | 2700 | 1.81e+03 | 631 | 1310 | 2700 |
| places knowing bronze-working | 310 | 288 | 173 | 257 | 60.1 | 173 | 310 |
| first bronze-working | 1310 | 1470 | 2700 | 1.83e+03 | 621 | 1310 | 2700 |
| places knowing iron-working | 305 | 287 | 173 | 255 | 58.4 | 173 | 305 |
| first iron-working | 1570 | 1680 | 2910 | 2.05e+03 | 607 | 1570 | 2910 |
| places knowing steelmaking | 305 | 283 | 173 | 254 | 57.7 | 173 | 305 |
| first steelmaking | 1810 | 1860 | 3180 | 2.28e+03 | 634 | 1810 | 3180 |
| places knowing papermaking | 283 | 273 | 169 | 242 | 51.5 | 169 | 283 |
| first papermaking | 1260 | 1160 | 2650 | 1.69e+03 | 680 | 1160 | 2650 |
| places knowing minting | 310 | 288 | 173 | 257 | 60.1 | 173 | 310 |
| first minting | 1360 | 1490 | 2700 | 1.85e+03 | 603 | 1360 | 2700 |
| places knowing shipbuilding | 308 | 288 | 173 | 256 | 59.5 | 173 | 308 |
| first shipbuilding | 1540 | 1200 | 2580 | 1.77e+03 | 587 | 1200 | 2580 |
| annals: abandoned | 108 | 49 | 9 | 55.3 | 40.7 | 9 | 108 |
| annals: bankruptcy | 1 | - | - | 1 | 0 | 1 | 1 |
| annals: battle | 117 | 120 | 7 | 81.3 | 52.6 | 7 | 120 |
| annals: capital_moved | 30 | 41 | 3 | 24.7 | 16 | 3 | 41 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 25 | 26 | 25 | 25.3 | 0.471 | 25 | 26 |
| annals: converted | 137 | 130 | 7 | 91.3 | 59.7 | 7 | 137 |
| annals: coup | 1 | 1 | - | 1 | 0 | 1 | 1 |
| annals: crowned | 1151 | 1385 | 285 | 940 | 473 | 285 | 1385 |
| annals: defection | 1 | 1 | - | 1 | 0 | 1 | 1 |
| annals: delta_grown | 40 | 40 | 40 | 40 | 0 | 40 | 40 |
| annals: discovery | 117 | 117 | 117 | 117 | 0 | 117 | 117 |
| annals: discovery_realm | 519 | 374 | 320 | 404 | 84 | 320 | 519 |
| annals: earthquake | 217 | 220 | 219 | 219 | 1.25 | 217 | 220 |
| annals: eruption | 63 | 55 | 44 | 54 | 7.79 | 44 | 63 |
| annals: faith_died | 54 | 91 | 6 | 50.3 | 34.8 | 6 | 91 |
| annals: faith_founded | 40 | 76 | 7 | 41 | 28.2 | 7 | 76 |
| annals: faith_split | 24 | 27 | 5 | 18.7 | 9.74 | 5 | 27 |
| annals: famine | 101 | 81 | 17 | 66.3 | 35.8 | 17 | 101 |
| annals: flood | 197 | 193 | 247 | 212 | 24.6 | 193 | 247 |
| annals: founded | 340 | 316 | 180 | 279 | 70.5 | 180 | 340 |
| annals: glacier_advance | 50 | 40 | 41 | 43.7 | 4.5 | 40 | 50 |
| annals: glacier_retreat | 38 | 43 | 46 | 42.3 | 3.3 | 38 | 46 |
| annals: heir_named | 64 | 74 | 80 | 72.7 | 6.6 | 64 | 80 |
| annals: hired | 4 | 1 | - | 2.5 | 1.5 | 1 | 4 |
| annals: institution | 85 | 46 | 56 | 62.3 | 16.5 | 46 | 85 |
| annals: joined | 132 | 134 | 59 | 108 | 34.9 | 59 | 134 |
| annals: marriage | 23 | 24 | 2 | 16.3 | 10.1 | 2 | 24 |
| annals: migration | 5 | 10 | 9 | 8 | 2.16 | 5 | 10 |
| annals: mining | 1 | 1 | 1 | 1 | 0 | 1 | 1 |
| annals: named | 340 | 316 | 180 | 279 | 70.5 | 180 | 340 |
| annals: peace | 105 | 87 | 6 | 66 | 43.1 | 6 | 105 |
| annals: personal_union | 2 | - | 4 | 3 | 1 | 2 | 4 |
| annals: plague | 15 | 36 | 1 | 17.3 | 14.4 | 1 | 36 |
| annals: razed | 13 | 17 | 5 | 11.7 | 4.99 | 5 | 17 |
| annals: realm_fell | 14 | 6 | - | 10 | 4 | 6 | 14 |
| annals: realm_founded | 24 | 16 | 8 | 16 | 6.53 | 8 | 24 |
| annals: regime_changed | 83 | 73 | 21 | 59 | 27.2 | 21 | 83 |
| annals: resettled | 82 | 24 | 4 | 36.7 | 33.1 | 4 | 82 |
| annals: rising | 28 | 12 | 6 | 15.3 | 9.29 | 6 | 28 |
| annals: river_moved | 18 | 7 | 20 | 15 | 5.72 | 7 | 20 |
| annals: ruler_died | 521 | 504 | 175 | 400 | 159 | 175 | 521 |
| annals: ruler_left | 606 | 865 | 102 | 524 | 317 | 102 | 865 |
| annals: sacked | 86 | 73 | 23 | 60.7 | 27.2 | 23 | 86 |
| annals: sea_fell | 18 | 23 | 24 | 21.7 | 2.62 | 18 | 24 |
| annals: sea_rose | 11 | 24 | 23 | 19.3 | 5.91 | 11 | 24 |
| annals: stance_changed | 74 | 79 | 16 | 56.3 | 28.6 | 16 | 79 |
| annals: struck | 570 | 312 | 18 | 300 | 226 | 18 | 570 |
| annals: subdued | 167 | 139 | 69 | 125 | 41.2 | 69 | 167 |
| annals: succession_crisis | 50 | 56 | 24 | 43.3 | 13.9 | 24 | 56 |
| annals: sundered | 4 | 5 | 2 | 3.67 | 1.25 | 2 | 5 |
| annals: taken | 75 | 75 | 5 | 51.7 | 33 | 5 | 75 |
| annals: tribute | 63 | 63 | 5 | 43.7 | 27.3 | 5 | 63 |
| annals: war | 91 | 81 | 6 | 59.3 | 37.9 | 6 | 91 |
| bench: rank-size exponent | 1.17 | 1.05 | 1.3 | 1.17 | 0.105 | 1.05 | 1.3 |
| bench: urban share (towns of 5000+) | 0.0353 | 0.064 | 0.0262 | 0.0418 | 0.0161 | 0.0262 | 0.064 |
| bench: largest town share of town people | 0.128 | 0.295 | 0.235 | 0.219 | 0.0692 | 0.128 | 0.295 |
| bench: primacy (largest / second town of a realm) | 1.93 | 2.7 | 5.15 | 3.26 | 1.37 | 1.93 | 5.15 |
| bench: realms ended | 14 | 6 | 1 | 7 | 5.35 | 1 | 14 |
| bench: realm lifetime median (years) | 465 | 458 | 375 | 432 | 40.8 | 375 | 465 |
| bench: realm lifetime mean (years) | 548 | 556 | 375 | 493 | 83.5 | 375 | 556 |
| bench: realm lifetime quartiles (years) | 182-864 | 396-590 | - | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.0714 | 0.167 | 0 | 0.0794 | 0.0683 | 0 | 0.167 |
| bench: realm-centuries | 202 | 222 | 56.5 | 160 | 73.9 | 56.5 | 222 |
| bench: wars per realm-century | 0.899 | 0.728 | 0.212 | 0.613 | 0.292 | 0.212 | 0.899 |
| bench: famines per century (world) | 2.52 | 2.02 | 0.425 | 1.66 | 0.896 | 0.425 | 2.52 |
| bench: famines per realm-century | 0.499 | 0.364 | 0.301 | 0.388 | 0.0827 | 0.301 | 0.499 |
| bench: worst plague deaths (share) | 0.143 | 0.169 | 0.137 | 0.15 | 0.0139 | 0.137 | 0.169 |
| bench: technologies spread to half the places | 117 | 117 | 112 | 115 | 2.36 | 112 | 117 |
| bench: tech spread lag median (years) | 120 | 100 | 100 | 107 | 9.43 | 100 | 120 |
| bench: technologies spread to half the towns (1000+) | 117 | 117 | 114 | 116 | 1.41 | 114 | 117 |
| bench: tech spread lag median, towns of 1000+ (years) | 110 | 80 | 75 | 88.3 | 15.5 | 75 | 110 |
| bench: spread lag smelting (years) | 290 | 80 | 100 | 157 | 94.6 | 80 | 290 |
| bench: spread lag bronze-working (years) | 340 | 30 | 100 | 157 | 133 | 30 | 340 |
| bench: spread lag iron-working (years) | 280 | 70 | 140 | 163 | 87.3 | 70 | 280 |
| bench: spread lag steelmaking (years) | 190 | 140 | 120 | 150 | 29.4 | 120 | 190 |
| bench: spread lag papermaking (years) | 290 | 40 | 200 | 177 | 103 | 40 | 290 |
| bench: spread lag minting (years) | 290 | 110 | 100 | 167 | 87.3 | 100 | 290 |
| bench: spread lag shipbuilding (years) | 110 | 50 | 70 | 76.7 | 24.9 | 50 | 110 |
| cards | 262 | 246 | 91 | 200 | 77.1 | 91 | 262 |
| cards: ruler | 105 | 95 | 24 | 74.7 | 36.1 | 24 | 105 |
| cards: rare or better | 16 | 9 | 12 | 12.3 | 2.87 | 9 | 16 |
| bonds | 872 | 1208 | 120 | 733 | 455 | 120 | 1208 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 1.17 | 1.05 | 1.3 | 1.17 | within | 2/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 1.93 | 2.7 | 5.15 | 3.26 | within | 2/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0353 | 0.064 | 0.0262 | 0.0418 | below | 1/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 465 | 458 | 375 | 432 | above | 0/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.0714 | 0.167 | 0 | 0.0794 | below | 0/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0.899 | 0.728 | 0.212 | 0.613 | below | 0/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 120 | 100 | 100 | 107 | below | 0/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 110 | 80 | 75 | 88.3 | below | 0/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.143 | 0.169 | 0.137 | 0.15 | below | 0/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.499 | 0.364 | 0.301 | 0.388 | below | 0/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## third2: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 140 | 95.7 | 139 | 125 | 20.8 | 95.7 | 140 |
| languages | 598 | 511 | 358 | 489 | 99.2 | 358 | 598 |
| places | 2527 | 1739 | 2673 | 2.31e+03 | 410 | 1739 | 2673 |
| size gini | 0.815 | 0.827 | 0.788 | 0.81 | 0.0163 | 0.788 | 0.827 |
| top 10% share | 0.748 | 0.771 | 0.708 | 0.742 | 0.026 | 0.708 | 0.771 |
| realms standing | 66 | 44 | 55 | 55 | 8.98 | 44 | 66 |
| realms ever | 114 | 61 | 86 | 87 | 21.6 | 61 | 114 |
| wars | 320 | 156 | 333 | 270 | 80.5 | 156 | 333 |
| realms ever: human | 93 | 46 | 85 | 74.7 | 20.5 | 46 | 93 |
| realms ever: highland | 12 | 13 | 1 | 8.67 | 5.44 | 1 | 13 |
| realms ever: forest | 9 | 2 | 0 | 3.67 | 3.86 | 0 | 9 |
| wars: stronger | 246 | 105 | 245 | 199 | 66.2 | 105 | 246 |
| wars: other faith | 173 | 72 | 97 | 114 | 42.9 | 72 | 173 |
| wars: lost lands | 78 | 33 | 86 | 65.7 | 23.3 | 33 | 86 |
| wars: rich neighbour | 7 | 9 | 31 | 15.7 | 10.9 | 7 | 31 |
| wars: covets | 52 | 39 | 65 | 52 | 10.6 | 39 | 65 |
| wars: better arms | 176 | 91 | 142 | 136 | 34.9 | 91 | 176 |
| wars: feud | 22 | 5 | 5 | 10.7 | 8.01 | 5 | 22 |
| realms: regime tribal | 12 | 10 | 7 | 9.67 | 2.05 | 7 | 12 |
| realms: regime feudal | 10 | 8 | 18 | 12 | 4.32 | 8 | 18 |
| realms: regime oligarchy | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime merchant | 9 | 5 | 4 | 6 | 2.16 | 4 | 9 |
| realms: regime republic | 20 | 9 | 14 | 14.3 | 4.5 | 9 | 20 |
| realms: regime commune | 5 | 1 | 0 | 2 | 2.16 | 0 | 5 |
| realms: regime dictatorship | 9 | 11 | 11 | 10.3 | 0.943 | 9 | 11 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 27 | 23 | 31 | 27 | 3.27 | 23 | 31 |
| realms: stance expansionist | 6 | 1 | 3 | 3.33 | 2.05 | 1 | 6 |
| realms: stance isolationist | 18 | 8 | 13 | 13 | 4.08 | 8 | 18 |
| realms: stance colonialist | 6 | 5 | 4 | 5 | 0.816 | 4 | 6 |
| realms: stance city_state | 5 | 3 | 1 | 3 | 1.63 | 1 | 5 |
| realms: stance nomadic | 4 | 4 | 3 | 3.67 | 0.471 | 3 | 4 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.78 | 1.67 | 1.78 | 1.74 | 0.0532 | 1.67 | 1.78 |
| regime changes | 215 | 112 | 218 | 182 | 49.3 | 112 | 218 |
| stance changes | 180 | 105 | 197 | 161 | 40 | 105 | 197 |
| coups | 12 | 14 | 13 | 13 | 0.816 | 12 | 14 |
| marriages | 74 | 44 | 67 | 61.7 | 12.8 | 44 | 74 |
| bankruptcies | 9 | 3 | 10 | 7.33 | 3.09 | 3 | 10 |
| defections | 14 | 7 | 15 | 12 | 3.56 | 7 | 15 |
| tributes and bribes | 203 | 101 | 231 | 178 | 55.9 | 101 | 231 |
| hirings of swords | 8 | 5 | 3 | 5.33 | 2.05 | 3 | 8 |
| development: wealth, tribal | 0.336 | 0.389 | 0.421 | 0.382 | 0.035 | 0.336 | 0.421 |
| development: technologies, tribal | 33.5 | 29.8 | 58.1 | 40.5 | 12.6 | 29.8 | 58.1 |
| development: wealth, feudal | 0.42 | 0.346 | 0.446 | 0.404 | 0.0427 | 0.346 | 0.446 |
| development: technologies, feudal | 72.4 | 46.5 | 81.9 | 66.9 | 15 | 46.5 | 81.9 |
| development: wealth, oligarchy | 0.667 | - | 0.675 | 0.671 | 0.004 | 0.667 | 0.675 |
| development: technologies, oligarchy | 102 | - | 56 | 79 | 23 | 56 | 102 |
| development: wealth, merchant | 0.625 | 0.586 | 0.663 | 0.625 | 0.0317 | 0.586 | 0.663 |
| development: technologies, merchant | 109 | 114 | 98.5 | 107 | 6.34 | 98.5 | 114 |
| development: wealth, republic | 0.551 | 0.514 | 0.539 | 0.535 | 0.0154 | 0.514 | 0.551 |
| development: technologies, republic | 110 | 114 | 113 | 112 | 1.55 | 110 | 114 |
| development: wealth, commune | 0.479 | 0.489 | - | 0.484 | 0.0051 | 0.479 | 0.489 |
| development: technologies, commune | 109 | 118 | - | 113 | 4.6 | 109 | 118 |
| development: wealth, dictatorship | 0.488 | 0.483 | 0.493 | 0.488 | 0.00387 | 0.483 | 0.493 |
| development: technologies, dictatorship | 109 | 106 | 101 | 105 | 3 | 101 | 109 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 46 | 27 | 37 | 36.7 | 7.76 | 27 | 46 |
| realms ever: regime feudal | 45 | 32 | 51 | 42.7 | 7.93 | 32 | 51 |
| realms ever: regime oligarchy | 19 | 7 | 14 | 13.3 | 4.92 | 7 | 19 |
| realms ever: regime merchant | 32 | 10 | 13 | 18.3 | 9.74 | 10 | 32 |
| realms ever: regime republic | 37 | 19 | 32 | 29.3 | 7.59 | 19 | 37 |
| realms ever: regime commune | 15 | 8 | 16 | 13 | 3.56 | 8 | 16 |
| realms ever: regime dictatorship | 29 | 22 | 31 | 27.3 | 3.86 | 22 | 31 |
| realms ever: regime theocracy | 8 | 5 | 1 | 4.67 | 2.87 | 1 | 8 |
| realms ever: stance neutral | 72 | 41 | 64 | 59 | 13.1 | 41 | 72 |
| realms ever: stance expansionist | 39 | 24 | 36 | 33 | 6.48 | 24 | 39 |
| realms ever: stance isolationist | 52 | 26 | 44 | 40.7 | 10.9 | 26 | 52 |
| realms ever: stance colonialist | 10 | 10 | 13 | 11 | 1.41 | 10 | 13 |
| realms ever: stance city_state | 27 | 7 | 15 | 16.3 | 8.22 | 7 | 27 |
| realms ever: stance nomadic | 11 | 12 | 11 | 11.3 | 0.471 | 11 | 12 |
| successions by claim | 18 | 13 | 18 | 16.3 | 2.36 | 13 | 18 |
| wars: plunder | 18 | 15 | 31 | 21.3 | 6.94 | 15 | 31 |
| wars: hire | 1 | 2 | 4 | 2.33 | 1.25 | 1 | 4 |
| wars: raid | 8 | 13 | 25 | 15.3 | 7.13 | 8 | 25 |
| wars: expansion | 40 | 19 | 46 | 35 | 11.6 | 19 | 46 |
| wars: a side hired swords (not a reason) | 8 | 4 | 3 | 5 | 2.16 | 3 | 8 |
| colonial joins | 31 | 18 | 32 | 27 | 6.38 | 18 | 32 |
| plunder carried off at a peace | 5 | 4 | 14 | 7.67 | 4.5 | 4 | 14 |
| wealth sd | 0.165 | 0.151 | 0.168 | 0.161 | 0.00721 | 0.151 | 0.168 |
| wealth gini | 0.184 | 0.169 | 0.189 | 0.181 | 0.00865 | 0.169 | 0.189 |
| places knowing smelting | 2344 | 1655 | 2525 | 2.17e+03 | 375 | 1655 | 2525 |
| first smelting | 1100 | 1910 | 1970 | 1.66e+03 | 397 | 1100 | 1970 |
| places knowing bronze-working | 2312 | 1542 | 2176 | 2.01e+03 | 336 | 1542 | 2312 |
| first bronze-working | 1570 | 2200 | 2080 | 1.95e+03 | 273 | 1570 | 2200 |
| places knowing iron-working | 2219 | 1392 | 1726 | 1.78e+03 | 340 | 1392 | 2219 |
| first iron-working | 1820 | 2510 | 2440 | 2.26e+03 | 310 | 1820 | 2510 |
| places knowing steelmaking | 2068 | 1237 | 1429 | 1.58e+03 | 355 | 1237 | 2068 |
| first steelmaking | 2210 | 2760 | 2770 | 2.58e+03 | 262 | 2210 | 2770 |
| places knowing papermaking | 2222 | 1516 | 2421 | 2.05e+03 | 388 | 1516 | 2421 |
| first papermaking | 870 | 2100 | 1920 | 1.63e+03 | 542 | 870 | 2100 |
| places knowing minting | 2290 | 1564 | 2174 | 2.01e+03 | 318 | 1564 | 2290 |
| first minting | 1680 | 2340 | 2110 | 2.04e+03 | 274 | 1680 | 2340 |
| places knowing shipbuilding | 2318 | 1675 | 2540 | 2.18e+03 | 367 | 1675 | 2540 |
| first shipbuilding | 1510 | 1330 | 1980 | 1.61e+03 | 274 | 1330 | 1980 |
| annals: abandoned | 3424 | 327 | 340 | 1.36e+03 | 1.46e+03 | 327 | 3424 |
| annals: bankruptcy | 9 | 3 | 10 | 7.33 | 3.09 | 3 | 10 |
| annals: battle | 412 | 206 | 420 | 346 | 99 | 206 | 420 |
| annals: capital_moved | 70 | 84 | 75 | 76.3 | 5.79 | 70 | 84 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 30 | 31 | 31 | 30.7 | 0.471 | 30 | 31 |
| annals: colony_founded | 37 | 13 | 26 | 25.3 | 9.81 | 13 | 37 |
| annals: converted | 546 | 229 | 369 | 381 | 130 | 229 | 546 |
| annals: coup | 12 | 14 | 13 | 13 | 0.816 | 12 | 14 |
| annals: crowned | 2737 | 1312 | 2819 | 2.29e+03 | 692 | 1312 | 2819 |
| annals: defection | 14 | 7 | 15 | 12 | 3.56 | 7 | 15 |
| annals: delta_grown | 30 | 30 | 30 | 30 | 0 | 30 | 30 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 3197 | 1791 | 3724 | 2.9e+03 | 816 | 1791 | 3724 |
| annals: earthquake | 215 | 218 | 218 | 217 | 1.41 | 215 | 218 |
| annals: eruption | 60 | 48 | 37 | 48.3 | 9.39 | 37 | 60 |
| annals: faith_died | 248 | 122 | 229 | 200 | 55.5 | 122 | 248 |
| annals: faith_founded | 273 | 128 | 251 | 217 | 63.8 | 128 | 273 |
| annals: faith_split | 20 | 19 | 21 | 20 | 0.816 | 19 | 21 |
| annals: famine | 581 | 320 | 426 | 442 | 107 | 320 | 581 |
| annals: flood | 117 | 112 | 156 | 128 | 19.7 | 112 | 156 |
| annals: founded | 3535 | 1917 | 2850 | 2.77e+03 | 663 | 1917 | 3535 |
| annals: glacier_advance | 64 | 49 | 57 | 56.7 | 6.13 | 49 | 64 |
| annals: glacier_retreat | 45 | 44 | 48 | 45.7 | 1.7 | 44 | 48 |
| annals: heir_named | 858 | 555 | 1041 | 818 | 200 | 555 | 1041 |
| annals: hired | 8 | 5 | 3 | 5.33 | 2.05 | 3 | 8 |
| annals: institution | 505 | 292 | 568 | 455 | 118 | 292 | 568 |
| annals: joined | 1431 | 764 | 1096 | 1.1e+03 | 272 | 764 | 1431 |
| annals: marriage | 74 | 44 | 67 | 61.7 | 12.8 | 44 | 74 |
| annals: migration | 11 | 16 | 15 | 14 | 2.16 | 11 | 16 |
| annals: mining | 221 | 202 | 38 | 154 | 82.2 | 38 | 221 |
| annals: named | 3535 | 1917 | 2850 | 2.77e+03 | 663 | 1917 | 3535 |
| annals: peace | 356 | 162 | 355 | 291 | 91.2 | 162 | 356 |
| annals: personal_union | 24 | 12 | 20 | 18.7 | 4.99 | 12 | 24 |
| annals: plague | 23 | 20 | 20 | 21 | 1.41 | 20 | 23 |
| annals: razed | 102 | 70 | 84 | 85.3 | 13.1 | 70 | 102 |
| annals: realm_fell | 45 | 16 | 29 | 30 | 11.9 | 16 | 45 |
| annals: realm_founded | 114 | 61 | 86 | 87 | 21.6 | 61 | 114 |
| annals: regime_changed | 215 | 112 | 218 | 182 | 49.3 | 112 | 218 |
| annals: resettled | 2417 | 149 | 163 | 910 | 1.07e+03 | 149 | 2417 |
| annals: rising | 320 | 125 | 190 | 212 | 81.1 | 125 | 320 |
| annals: river_moved | 15 | 14 | 27 | 18.7 | 5.91 | 14 | 27 |
| annals: ruler_died | 1832 | 1002 | 2034 | 1.62e+03 | 447 | 1002 | 2034 |
| annals: ruler_left | 793 | 249 | 700 | 581 | 238 | 249 | 793 |
| annals: sacked | 720 | 360 | 557 | 546 | 147 | 360 | 720 |
| annals: sea_fell | 21 | 39 | 39 | 33 | 8.49 | 21 | 39 |
| annals: sea_rose | 12 | 43 | 42 | 32.3 | 14.4 | 12 | 43 |
| annals: stance_changed | 180 | 105 | 197 | 161 | 40 | 105 | 197 |
| annals: struck | 16322 | 1312 | 1442 | 6.36e+03 | 7.05e+03 | 1312 | 16322 |
| annals: subdued | 1782 | 948 | 1304 | 1.34e+03 | 342 | 948 | 1782 |
| annals: succession_crisis | 220 | 124 | 246 | 197 | 52.5 | 124 | 246 |
| annals: sundered | 10 | 11 | 8 | 9.67 | 1.25 | 8 | 11 |
| annals: taken | 277 | 136 | 280 | 231 | 67.2 | 136 | 280 |
| annals: tribute | 203 | 101 | 231 | 178 | 55.9 | 101 | 231 |
| annals: war | 320 | 156 | 333 | 270 | 80.5 | 156 | 333 |
| bench: rank-size exponent | 0.793 | 1.02 | 0.727 | 0.847 | 0.126 | 0.727 | 1.02 |
| bench: urban share (towns of 5000+) | 0.108 | 0.108 | 0.115 | 0.11 | 0.00353 | 0.108 | 0.115 |
| bench: largest town share of town people | 0.0512 | 0.122 | 0.0485 | 0.0738 | 0.0338 | 0.0485 | 0.122 |
| bench: primacy (largest / second town of a realm) | 2.99 | 4.45 | 3.1 | 3.51 | 0.663 | 2.99 | 4.45 |
| bench: realms ended | 48 | 17 | 31 | 32 | 12.7 | 17 | 48 |
| bench: realm lifetime median (years) | 125 | 150 | 220 | 165 | 40.2 | 125 | 220 |
| bench: realm lifetime mean (years) | 230 | 259 | 307 | 265 | 31.8 | 230 | 307 |
| bench: realm lifetime quartiles (years) | 59-299 | 70-315 | 102-415 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.417 | 0.412 | 0.258 | 0.362 | 0.0736 | 0.258 | 0.417 |
| bench: realm-centuries | 559 | 307 | 562 | 476 | 120 | 307 | 562 |
| bench: wars per realm-century | 1.14 | 1.02 | 1.18 | 1.12 | 0.0716 | 1.02 | 1.18 |
| bench: famines per century (world) | 14.5 | 8 | 10.7 | 11.1 | 2.68 | 8 | 14.5 |
| bench: famines per realm-century | 1.04 | 1.04 | 0.758 | 0.947 | 0.134 | 0.758 | 1.04 |
| bench: worst plague deaths (share) | 0.252 | 0.311 | 0.391 | 0.318 | 0.0568 | 0.252 | 0.391 |
| bench: technologies spread to half the places | 108 | 107 | 100 | 105 | 3.56 | 100 | 108 |
| bench: tech spread lag median (years) | 1.2e+03 | 730 | 820 | 915 | 201 | 730 | 1.2e+03 |
| bench: technologies spread to half the towns (1000+) | 114 | 110 | 111 | 112 | 1.7 | 110 | 114 |
| bench: tech spread lag median, towns of 1000+ (years) | 755 | 535 | 610 | 633 | 91.3 | 535 | 755 |
| bench: spread lag smelting (years) | 900 | 890 | 680 | 823 | 101 | 680 | 900 |
| bench: spread lag bronze-working (years) | 1280 | 850 | 870 | 1e+03 | 198 | 850 | 1280 |
| bench: spread lag iron-working (years) | 1430 | 890 | 960 | 1.09e+03 | 240 | 890 | 1430 |
| bench: spread lag steelmaking (years) | 1290 | 890 | 980 | 1.05e+03 | 171 | 890 | 1290 |
| bench: spread lag papermaking (years) | 1180 | 550 | 630 | 787 | 280 | 550 | 1180 |
| bench: spread lag minting (years) | 1220 | 760 | 840 | 940 | 201 | 760 | 1220 |
| bench: spread lag shipbuilding (years) | 540 | 20 | 670 | 410 | 281 | 20 | 670 |
| cards | 2786 | 1758 | 2707 | 2.42e+03 | 467 | 1758 | 2786 |
| cards: ruler | 556 | 326 | 435 | 439 | 93.9 | 326 | 556 |
| cards: rare or better | 387 | 188 | 266 | 280 | 81.9 | 188 | 387 |
| bonds | 24802 | 18634 | 23703 | 2.24e+04 | 2.69e+03 | 18634 | 24802 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.793 | 1.02 | 0.727 | 0.847 | within | 1/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 2.99 | 4.45 | 3.1 | 3.51 | within | 2/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.108 | 0.108 | 0.115 | 0.11 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 125 | 150 | 220 | 165 | within | 3/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.417 | 0.412 | 0.258 | 0.362 | within | 3/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.14 | 1.02 | 1.18 | 1.12 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 1.2e+03 | 730 | 820 | 915 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 755 | 535 | 610 | 633 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.252 | 0.311 | 0.391 | 0.318 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 1.04 | 1.04 | 0.758 | 0.947 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## fourth: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 52.8 | 97.9 | 88.1 | 79.6 | 19.4 | 52.8 | 97.9 |
| languages | 246 | 237 | 234 | 239 | 5.1 | 234 | 246 |
| places | 1272 | 1823 | 2017 | 1.7e+03 | 316 | 1272 | 2017 |
| size gini | 0.831 | 0.845 | 0.857 | 0.845 | 0.0107 | 0.831 | 0.857 |
| top 10% share | 0.759 | 0.777 | 0.781 | 0.772 | 0.00937 | 0.759 | 0.781 |
| realms standing | 24 | 33 | 29 | 28.7 | 3.68 | 24 | 33 |
| realms ever | 45 | 101 | 77 | 74.3 | 22.9 | 45 | 101 |
| wars | 241 | 500 | 374 | 372 | 106 | 241 | 500 |
| realms ever: human | 37 | 91 | 62 | 63.3 | 22.1 | 37 | 91 |
| realms ever: highland | 0 | 2 | 0 | 0.667 | 0.943 | 0 | 2 |
| realms ever: forest | 8 | 8 | 15 | 10.3 | 3.3 | 8 | 15 |
| wars: stronger | 161 | 364 | 294 | 273 | 84.2 | 161 | 364 |
| wars: other faith | 74 | 264 | 160 | 166 | 77.7 | 74 | 264 |
| wars: lost lands | 78 | 155 | 111 | 115 | 31.5 | 78 | 155 |
| wars: rich neighbour | 21 | 68 | 8 | 32.3 | 25.8 | 8 | 68 |
| wars: covets | 28 | 131 | 75 | 78 | 42.1 | 28 | 131 |
| wars: better arms | 48 | 176 | 153 | 126 | 55.7 | 48 | 176 |
| wars: feud | 23 | 32 | 21 | 25.3 | 4.78 | 21 | 32 |
| realms: regime tribal | 2 | 2 | 2 | 2 | 0 | 2 | 2 |
| realms: regime feudal | 8 | 3 | 8 | 6.33 | 2.36 | 3 | 8 |
| realms: regime oligarchy | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| realms: regime merchant | 3 | 5 | 2 | 3.33 | 1.25 | 2 | 5 |
| realms: regime republic | 4 | 11 | 9 | 8 | 2.94 | 4 | 11 |
| realms: regime commune | 0 | 0 | 2 | 0.667 | 0.943 | 0 | 2 |
| realms: regime dictatorship | 6 | 11 | 6 | 7.67 | 2.36 | 6 | 11 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 12 | 15 | 12 | 13 | 1.41 | 12 | 15 |
| realms: stance expansionist | 3 | 2 | 0 | 1.67 | 1.25 | 0 | 3 |
| realms: stance isolationist | 4 | 11 | 5 | 6.67 | 3.09 | 4 | 11 |
| realms: stance colonialist | 2 | 2 | 4 | 2.67 | 0.943 | 2 | 4 |
| realms: stance city_state | 2 | 2 | 3 | 2.33 | 0.471 | 2 | 3 |
| realms: stance nomadic | 1 | 1 | 5 | 2.33 | 1.89 | 1 | 5 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.94 | 1.92 | 1.73 | 1.86 | 0.0946 | 1.73 | 1.94 |
| regime changes | 113 | 231 | 224 | 189 | 54.1 | 113 | 231 |
| stance changes | 119 | 229 | 177 | 175 | 44.9 | 119 | 229 |
| coups | 15 | 16 | 40 | 23.7 | 11.6 | 15 | 40 |
| marriages | 50 | 91 | 87 | 76 | 18.5 | 50 | 91 |
| bankruptcies | 14 | 19 | 11 | 14.7 | 3.3 | 11 | 19 |
| defections | 3 | 23 | 25 | 17 | 9.93 | 3 | 25 |
| tributes and bribes | 158 | 319 | 257 | 245 | 66.3 | 158 | 319 |
| hirings of swords | 11 | 22 | 13 | 15.3 | 4.78 | 11 | 22 |
| development: wealth, tribal | 0.346 | 0.376 | 0.307 | 0.343 | 0.028 | 0.307 | 0.376 |
| development: technologies, tribal | 36 | 68.5 | 28 | 44.2 | 17.5 | 28 | 68.5 |
| development: wealth, feudal | 0.423 | 0.327 | 0.41 | 0.387 | 0.0425 | 0.327 | 0.423 |
| development: technologies, feudal | 53.2 | 15 | 55.9 | 41.4 | 18.7 | 15 | 55.9 |
| development: wealth, oligarchy | 0.502 | 0.544 | - | 0.523 | 0.021 | 0.502 | 0.544 |
| development: technologies, oligarchy | 45 | 124 | - | 84.5 | 39.5 | 45 | 124 |
| development: wealth, merchant | 0.826 | 0.688 | 0.914 | 0.809 | 0.0932 | 0.688 | 0.914 |
| development: technologies, merchant | 117 | 119 | 122 | 119 | 2.2 | 117 | 122 |
| development: wealth, republic | 0.691 | 0.557 | 0.692 | 0.646 | 0.0635 | 0.557 | 0.692 |
| development: technologies, republic | 119 | 117 | 119 | 118 | 0.763 | 117 | 119 |
| development: wealth, commune | - | - | 0.689 | 0.689 | 0 | 0.689 | 0.689 |
| development: technologies, commune | - | - | 117 | 117 | 0 | 117 | 117 |
| development: wealth, dictatorship | 0.488 | 0.544 | 0.581 | 0.538 | 0.038 | 0.488 | 0.581 |
| development: technologies, dictatorship | 72.3 | 122 | 103 | 99 | 20.3 | 72.3 | 122 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 15 | 34 | 26 | 25 | 7.79 | 15 | 34 |
| realms ever: regime feudal | 27 | 42 | 36 | 35 | 6.16 | 27 | 42 |
| realms ever: regime oligarchy | 11 | 14 | 12 | 12.3 | 1.25 | 11 | 14 |
| realms ever: regime merchant | 16 | 37 | 33 | 28.7 | 9.1 | 16 | 37 |
| realms ever: regime republic | 14 | 38 | 32 | 28 | 10.2 | 14 | 38 |
| realms ever: regime commune | 5 | 7 | 12 | 8 | 2.94 | 5 | 12 |
| realms ever: regime dictatorship | 19 | 29 | 23 | 23.7 | 4.11 | 19 | 29 |
| realms ever: regime theocracy | 0 | 12 | 5 | 5.67 | 4.92 | 0 | 12 |
| realms ever: stance neutral | 30 | 61 | 43 | 44.7 | 12.7 | 30 | 61 |
| realms ever: stance expansionist | 26 | 42 | 32 | 33.3 | 6.6 | 26 | 42 |
| realms ever: stance isolationist | 22 | 47 | 29 | 32.7 | 10.5 | 22 | 47 |
| realms ever: stance colonialist | 4 | 11 | 11 | 8.67 | 3.3 | 4 | 11 |
| realms ever: stance city_state | 15 | 36 | 29 | 26.7 | 8.73 | 15 | 36 |
| realms ever: stance nomadic | 13 | 19 | 20 | 17.3 | 3.09 | 13 | 20 |
| successions by claim | 6 | 22 | 13 | 13.7 | 6.55 | 6 | 22 |
| wars: plunder | 36 | 77 | 31 | 48 | 20.6 | 31 | 77 |
| wars: hire | 1 | 9 | 6 | 5.33 | 3.3 | 1 | 9 |
| wars: raid | 65 | 77 | 40 | 60.7 | 15.4 | 40 | 77 |
| wars: expansion | 45 | 73 | 41 | 53 | 14.2 | 41 | 73 |
| wars: a side hired swords (not a reason) | 11 | 21 | 13 | 15 | 4.32 | 11 | 21 |
| colonial joins | 3 | 21 | 14 | 12.7 | 7.41 | 3 | 21 |
| plunder carried off at a peace | 15 | 33 | 11 | 19.7 | 9.57 | 11 | 33 |
| wealth sd | 0.218 | 0.196 | 0.235 | 0.216 | 0.0157 | 0.196 | 0.235 |
| wealth gini | 0.264 | 0.238 | 0.28 | 0.26 | 0.0171 | 0.238 | 0.28 |
| places knowing smelting | 782 | 1608 | 1550 | 1.31e+03 | 376 | 782 | 1608 |
| first smelting | 1540 | 1040 | 1350 | 1.31e+03 | 206 | 1040 | 1540 |
| places knowing bronze-working | 645 | 1498 | 1298 | 1.15e+03 | 364 | 645 | 1498 |
| first bronze-working | 1970 | 1110 | 1520 | 1.53e+03 | 351 | 1110 | 1970 |
| places knowing iron-working | 496 | 1310 | 1098 | 968 | 345 | 496 | 1310 |
| first iron-working | 2250 | 2140 | 1850 | 2.08e+03 | 169 | 1850 | 2250 |
| places knowing steelmaking | 450 | 1182 | 997 | 876 | 311 | 450 | 1182 |
| first steelmaking | 2450 | 2310 | 2150 | 2.3e+03 | 123 | 2150 | 2450 |
| places knowing papermaking | 628 | 1200 | 942 | 923 | 234 | 628 | 1200 |
| first papermaking | 1280 | 1340 | 1040 | 1.22e+03 | 130 | 1040 | 1340 |
| places knowing minting | 604 | 1473 | 1280 | 1.12e+03 | 373 | 604 | 1473 |
| first minting | 1570 | 1120 | 1440 | 1.38e+03 | 189 | 1120 | 1570 |
| places knowing shipbuilding | 940 | 1602 | 1621 | 1.39e+03 | 317 | 940 | 1621 |
| first shipbuilding | 1220 | 830 | 1100 | 1.05e+03 | 163 | 830 | 1220 |
| annals: abandoned | 6376 | 2435 | 1285 | 3.37e+03 | 2.18e+03 | 1285 | 6376 |
| annals: bankruptcy | 14 | 19 | 11 | 14.7 | 3.3 | 11 | 19 |
| annals: battle | 303 | 644 | 469 | 472 | 139 | 303 | 644 |
| annals: capital_moved | 81 | 153 | 142 | 125 | 31.7 | 81 | 153 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 24 | 23 | 24 | 23.7 | 0.471 | 23 | 24 |
| annals: colony_founded | 1 | 37 | 33 | 23.7 | 16.1 | 1 | 37 |
| annals: converted | 284 | 950 | 686 | 640 | 274 | 284 | 950 |
| annals: coup | 15 | 16 | 40 | 23.7 | 11.6 | 15 | 40 |
| annals: crowned | 1459 | 2926 | 2568 | 2.32e+03 | 625 | 1459 | 2926 |
| annals: defection | 3 | 23 | 25 | 17 | 9.93 | 3 | 25 |
| annals: delta_grown | 29 | 29 | 29 | 29 | 0 | 29 | 29 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 1340 | 3405 | 1928 | 2.22e+03 | 869 | 1340 | 3405 |
| annals: earthquake | 106 | 109 | 101 | 105 | 3.3 | 101 | 109 |
| annals: eruption | 63 | 53 | 44 | 53.3 | 7.76 | 44 | 63 |
| annals: faith_died | 110 | 408 | 316 | 278 | 125 | 110 | 408 |
| annals: faith_founded | 114 | 402 | 301 | 272 | 119 | 114 | 402 |
| annals: faith_split | 14 | 49 | 31 | 31.3 | 14.3 | 14 | 49 |
| annals: famine | 220 | 378 | 291 | 296 | 64.6 | 220 | 378 |
| annals: flood | 106 | 99 | 141 | 115 | 18.4 | 99 | 141 |
| annals: founded | 2228 | 2473 | 2546 | 2.42e+03 | 136 | 2228 | 2546 |
| annals: glacier_advance | 48 | 40 | 42 | 43.3 | 3.4 | 40 | 48 |
| annals: glacier_retreat | 38 | 39 | 42 | 39.7 | 1.7 | 38 | 42 |
| annals: heir_named | 379 | 736 | 723 | 613 | 165 | 379 | 736 |
| annals: hired | 11 | 22 | 13 | 15.3 | 4.78 | 11 | 22 |
| annals: institution | 192 | 512 | 300 | 335 | 133 | 192 | 512 |
| annals: joined | 968 | 816 | 1083 | 956 | 109 | 816 | 1083 |
| annals: marriage | 50 | 91 | 87 | 76 | 18.5 | 50 | 91 |
| annals: migration | 13 | 18 | 13 | 14.7 | 2.36 | 13 | 18 |
| annals: mining | 7 | 111 | 19 | 45.7 | 46.5 | 7 | 111 |
| annals: named | 2228 | 2473 | 2546 | 2.42e+03 | 136 | 2228 | 2546 |
| annals: peace | 253 | 555 | 413 | 407 | 123 | 253 | 555 |
| annals: personal_union | 20 | 26 | 20 | 22 | 2.83 | 20 | 26 |
| annals: plague | 22 | 31 | 31 | 28 | 4.24 | 22 | 31 |
| annals: razed | 76 | 85 | 94 | 85 | 7.35 | 76 | 94 |
| annals: realm_fell | 17 | 63 | 47 | 42.3 | 19.1 | 17 | 63 |
| annals: realm_founded | 45 | 101 | 77 | 74.3 | 22.9 | 45 | 101 |
| annals: regime_changed | 113 | 231 | 224 | 189 | 54.1 | 113 | 231 |
| annals: resettled | 5423 | 1785 | 756 | 2.65e+03 | 2e+03 | 756 | 5423 |
| annals: rising | 128 | 552 | 585 | 422 | 208 | 128 | 585 |
| annals: river_moved | 8 | 13 | 26 | 15.7 | 7.59 | 8 | 26 |
| annals: ruler_died | 902 | 1812 | 1640 | 1.45e+03 | 395 | 902 | 1812 |
| annals: ruler_left | 513 | 1015 | 852 | 793 | 209 | 513 | 1015 |
| annals: sacked | 390 | 661 | 713 | 588 | 142 | 390 | 713 |
| annals: sea_fell | 16 | 37 | 33 | 28.7 | 9.1 | 16 | 37 |
| annals: sea_rose | 9 | 34 | 31 | 24.7 | 11.1 | 9 | 34 |
| annals: stance_changed | 119 | 229 | 177 | 175 | 44.9 | 119 | 229 |
| annals: struck | 23340 | 10195 | 4466 | 1.27e+04 | 7.9e+03 | 4466 | 23340 |
| annals: subdued | 1366 | 1110 | 1611 | 1.36e+03 | 205 | 1110 | 1611 |
| annals: succession_crisis | 109 | 216 | 201 | 175 | 47.3 | 109 | 216 |
| annals: sundered | 7 | 5 | 3 | 5 | 1.63 | 3 | 7 |
| annals: taken | 205 | 437 | 341 | 328 | 95.2 | 205 | 437 |
| annals: tribute | 158 | 319 | 257 | 245 | 66.3 | 158 | 319 |
| annals: war | 241 | 500 | 374 | 372 | 106 | 241 | 500 |
| bench: rank-size exponent | 0.92 | 0.817 | 0.819 | 0.852 | 0.0482 | 0.817 | 0.92 |
| bench: urban share (towns of 5000+) | 0.0698 | 0.143 | 0.146 | 0.12 | 0.0352 | 0.0698 | 0.146 |
| bench: largest town share of town people | 0.202 | 0.0583 | 0.0446 | 0.102 | 0.071 | 0.0446 | 0.202 |
| bench: primacy (largest / second town of a realm) | 2.56 | 2.05 | 1.81 | 2.14 | 0.31 | 1.81 | 2.56 |
| bench: realms ended | 21 | 68 | 48 | 45.7 | 19.3 | 21 | 68 |
| bench: realm lifetime median (years) | 560 | 238 | 220 | 339 | 156 | 220 | 560 |
| bench: realm lifetime mean (years) | 571 | 309 | 425 | 435 | 107 | 309 | 571 |
| bench: realm lifetime quartiles (years) | 140-925 | 48-462 | 45-522 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.19 | 0.382 | 0.375 | 0.316 | 0.0888 | 0.19 | 0.382 |
| bench: realm-centuries | 357 | 626 | 570 | 518 | 116 | 357 | 626 |
| bench: wars per realm-century | 1.35 | 1.6 | 1.31 | 1.42 | 0.127 | 1.31 | 1.6 |
| bench: famines per century (world) | 5.5 | 9.45 | 7.28 | 7.41 | 1.62 | 5.5 | 9.45 |
| bench: famines per realm-century | 0.616 | 0.604 | 0.511 | 0.577 | 0.0471 | 0.511 | 0.616 |
| bench: worst plague deaths (share) | 0.384 | 0.305 | 0.27 | 0.32 | 0.0479 | 0.27 | 0.384 |
| bench: technologies spread to half the places | 37 | 112 | 40 | 63 | 34.7 | 37 | 112 |
| bench: tech spread lag median (years) | 1.34e+03 | 1.45e+03 | 1.24e+03 | 1.34e+03 | 83.8 | 1.24e+03 | 1.45e+03 |
| bench: technologies spread to half the towns (1000+) | 114 | 119 | 117 | 117 | 2.05 | 114 | 119 |
| bench: tech spread lag median, towns of 1000+ (years) | 370 | 750 | 590 | 570 | 156 | 370 | 750 |
| bench: spread lag smelting (years) | 1210 | 1610 | 1100 | 1.31e+03 | 219 | 1100 | 1610 |
| bench: spread lag bronze-working (years) | 1580 | 1790 | 1330 | 1.57e+03 | 188 | 1330 | 1790 |
| bench: spread lag shipbuilding (years) | 1330 | 1820 | 1000 | 1.38e+03 | 337 | 1000 | 1820 |
| cards | 1189 | 2775 | 2268 | 2.08e+03 | 661 | 1189 | 2775 |
| cards: ruler | 204 | 457 | 392 | 351 | 107 | 204 | 457 |
| cards: rare or better | 156 | 375 | 311 | 281 | 91.9 | 156 | 375 |
| bonds | 13296 | 34716 | 43345 | 3.05e+04 | 1.26e+04 | 13296 | 43345 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.92 | 0.817 | 0.819 | 0.852 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 2.56 | 2.05 | 1.81 | 2.14 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0698 | 0.143 | 0.146 | 0.12 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 560 | 238 | 220 | 339 | above | 2/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.19 | 0.382 | 0.375 | 0.316 | within | 2/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.35 | 1.6 | 1.31 | 1.42 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 1.34e+03 | 1.45e+03 | 1.24e+03 | 1.34e+03 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 370 | 750 | 590 | 570 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.384 | 0.305 | 0.27 | 0.32 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.616 | 0.604 | 0.511 | 0.577 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## fifth: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 98.7 | 112 | 84.2 | 98.4 | 11.5 | 84.2 | 112 |
| languages | 292 | 284 | 261 | 279 | 13.1 | 261 | 292 |
| places | 1467 | 1628 | 1107 | 1.4e+03 | 218 | 1107 | 1628 |
| size gini | 0.811 | 0.795 | 0.824 | 0.81 | 0.0119 | 0.795 | 0.824 |
| top 10% share | 0.745 | 0.719 | 0.762 | 0.742 | 0.0179 | 0.719 | 0.762 |
| realms standing | 30 | 36 | 30 | 32 | 2.83 | 30 | 36 |
| realms ever | 49 | 53 | 52 | 51.3 | 1.7 | 49 | 53 |
| wars | 147 | 156 | 215 | 173 | 30.2 | 147 | 215 |
| realms ever: human | 49 | 44 | 52 | 48.3 | 3.3 | 44 | 52 |
| realms ever: highland | 0 | 8 | 0 | 2.67 | 3.77 | 0 | 8 |
| realms ever: forest | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| wars: stronger | 115 | 118 | 142 | 125 | 12.1 | 115 | 142 |
| wars: other faith | 63 | 34 | 92 | 63 | 23.7 | 34 | 92 |
| wars: lost lands | 44 | 30 | 77 | 50.3 | 19.7 | 30 | 77 |
| wars: rich neighbour | 14 | 7 | 6 | 9 | 3.56 | 6 | 14 |
| wars: covets | 34 | 25 | 44 | 34.3 | 7.76 | 25 | 44 |
| wars: better arms | 65 | 78 | 95 | 79.3 | 12.3 | 65 | 95 |
| wars: feud | 6 | 5 | 4 | 5 | 0.816 | 4 | 6 |
| realms: regime tribal | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| realms: regime feudal | 6 | 7 | 8 | 7 | 0.816 | 6 | 8 |
| realms: regime oligarchy | 3 | 3 | 0 | 2 | 1.41 | 0 | 3 |
| realms: regime merchant | 1 | 3 | 4 | 2.67 | 1.25 | 1 | 4 |
| realms: regime republic | 13 | 9 | 14 | 12 | 2.16 | 9 | 14 |
| realms: regime commune | 0 | 2 | 1 | 1 | 0.816 | 0 | 2 |
| realms: regime dictatorship | 6 | 10 | 3 | 6.33 | 2.87 | 3 | 10 |
| realms: regime theocracy | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: stance neutral | 12 | 22 | 17 | 17 | 4.08 | 12 | 22 |
| realms: stance expansionist | 0 | 4 | 1 | 1.67 | 1.7 | 0 | 4 |
| realms: stance isolationist | 11 | 5 | 4 | 6.67 | 3.09 | 4 | 11 |
| realms: stance colonialist | 2 | 0 | 3 | 1.67 | 1.25 | 0 | 3 |
| realms: stance city_state | 3 | 1 | 2 | 2 | 0.816 | 1 | 3 |
| realms: stance nomadic | 2 | 4 | 3 | 3 | 0.816 | 2 | 4 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.9 | 1.81 | 1.85 | 1.86 | 0.0356 | 1.81 | 1.9 |
| regime changes | 107 | 138 | 157 | 134 | 20.6 | 107 | 157 |
| stance changes | 101 | 142 | 101 | 115 | 19.3 | 101 | 142 |
| coups | 7 | 6 | 7 | 6.67 | 0.471 | 6 | 7 |
| marriages | 31 | 36 | 45 | 37.3 | 5.79 | 31 | 45 |
| bankruptcies | 7 | 3 | 4 | 4.67 | 1.7 | 3 | 7 |
| defections | 6 | 6 | 3 | 5 | 1.41 | 3 | 6 |
| tributes and bribes | 95 | 114 | 158 | 122 | 26.4 | 95 | 158 |
| hirings of swords | 4 | 3 | 2 | 3 | 0.816 | 2 | 4 |
| development: wealth, tribal | 0.326 | 0.403 | - | 0.365 | 0.0385 | 0.326 | 0.403 |
| development: technologies, tribal | 58 | 30 | - | 44 | 14 | 30 | 58 |
| development: wealth, feudal | 0.423 | 0.488 | 0.42 | 0.443 | 0.0315 | 0.42 | 0.488 |
| development: technologies, feudal | 70.7 | 84.3 | 69.1 | 74.7 | 6.81 | 69.1 | 84.3 |
| development: wealth, oligarchy | 0.617 | 0.514 | - | 0.566 | 0.0515 | 0.514 | 0.617 |
| development: technologies, oligarchy | 97.7 | 87.3 | - | 92.5 | 5.17 | 87.3 | 97.7 |
| development: wealth, merchant | 0.73 | 0.61 | 0.725 | 0.689 | 0.0553 | 0.61 | 0.73 |
| development: technologies, merchant | 118 | 109 | 118 | 115 | 4.24 | 109 | 118 |
| development: wealth, republic | 0.551 | 0.487 | 0.583 | 0.54 | 0.0402 | 0.487 | 0.583 |
| development: technologies, republic | 113 | 107 | 117 | 112 | 4.16 | 107 | 117 |
| development: wealth, commune | - | 0.507 | 0.397 | 0.452 | 0.055 | 0.397 | 0.507 |
| development: technologies, commune | - | 115 | 95 | 105 | 10 | 95 | 115 |
| development: wealth, dictatorship | 0.495 | 0.507 | 0.55 | 0.518 | 0.0236 | 0.495 | 0.55 |
| development: technologies, dictatorship | 98.3 | 113 | 118 | 110 | 8.44 | 98.3 | 118 |
| development: wealth, theocracy | - | 0.421 | - | 0.421 | 0 | 0.421 | 0.421 |
| development: technologies, theocracy | - | 55 | - | 55 | 0 | 55 | 55 |
| realms ever: regime tribal | 17 | 18 | 13 | 16 | 2.16 | 13 | 18 |
| realms ever: regime feudal | 27 | 34 | 28 | 29.7 | 3.09 | 27 | 34 |
| realms ever: regime oligarchy | 8 | 15 | 10 | 11 | 2.94 | 8 | 15 |
| realms ever: regime merchant | 13 | 13 | 19 | 15 | 2.83 | 13 | 19 |
| realms ever: regime republic | 19 | 24 | 27 | 23.3 | 3.3 | 19 | 27 |
| realms ever: regime commune | 3 | 11 | 8 | 7.33 | 3.3 | 3 | 11 |
| realms ever: regime dictatorship | 18 | 20 | 17 | 18.3 | 1.25 | 17 | 20 |
| realms ever: regime theocracy | 5 | 8 | 3 | 5.33 | 2.05 | 3 | 8 |
| realms ever: stance neutral | 34 | 39 | 37 | 36.7 | 2.05 | 34 | 39 |
| realms ever: stance expansionist | 20 | 29 | 16 | 21.7 | 5.44 | 16 | 29 |
| realms ever: stance isolationist | 25 | 33 | 21 | 26.3 | 4.99 | 21 | 33 |
| realms ever: stance colonialist | 4 | 5 | 10 | 6.33 | 2.62 | 4 | 10 |
| realms ever: stance city_state | 15 | 12 | 17 | 14.7 | 2.05 | 12 | 17 |
| realms ever: stance nomadic | 6 | 8 | 8 | 7.33 | 0.943 | 6 | 8 |
| successions by claim | 7 | 12 | 11 | 10 | 2.16 | 7 | 12 |
| wars: plunder | 16 | 10 | 11 | 12.3 | 2.62 | 10 | 16 |
| wars: hire | 2 | 1 | 6 | 3 | 2.16 | 1 | 6 |
| wars: raid | 11 | 2 | 7 | 6.67 | 3.68 | 2 | 11 |
| wars: expansion | 22 | 28 | 16 | 22 | 4.9 | 16 | 28 |
| wars: a side hired swords (not a reason) | 4 | 3 | 2 | 3 | 0.816 | 2 | 4 |
| colonial joins | 2 | 2 | 8 | 4 | 2.83 | 2 | 8 |
| plunder carried off at a peace | 4 | 2 | 7 | 4.33 | 2.05 | 2 | 7 |
| wealth sd | 0.157 | 0.152 | 0.15 | 0.153 | 0.00317 | 0.15 | 0.157 |
| wealth gini | 0.171 | 0.172 | 0.158 | 0.167 | 0.00606 | 0.158 | 0.172 |
| places knowing smelting | 1301 | 1547 | 1077 | 1.31e+03 | 192 | 1077 | 1547 |
| first smelting | 2230 | 2210 | 1950 | 2.13e+03 | 128 | 1950 | 2230 |
| places knowing bronze-working | 1192 | 1454 | 1045 | 1.23e+03 | 169 | 1045 | 1454 |
| first bronze-working | 2420 | 2480 | 2230 | 2.38e+03 | 107 | 2230 | 2480 |
| places knowing iron-working | 1070 | 1240 | 933 | 1.08e+03 | 126 | 933 | 1240 |
| first iron-working | 2620 | 2750 | 2480 | 2.62e+03 | 110 | 2480 | 2750 |
| places knowing steelmaking | 937 | 1070 | 827 | 945 | 99.4 | 827 | 1070 |
| first steelmaking | 2830 | 3080 | 2790 | 2.9e+03 | 128 | 2790 | 3080 |
| places knowing papermaking | 1324 | 1529 | 1018 | 1.29e+03 | 210 | 1018 | 1529 |
| first papermaking | 2160 | 2120 | 1700 | 1.99e+03 | 208 | 1700 | 2160 |
| places knowing minting | 1168 | 1401 | 1054 | 1.21e+03 | 144 | 1054 | 1401 |
| first minting | 2440 | 2280 | 2150 | 2.29e+03 | 119 | 2150 | 2440 |
| places knowing shipbuilding | 1363 | 1586 | 1077 | 1.34e+03 | 208 | 1077 | 1586 |
| first shipbuilding | 2300 | 2210 | 2190 | 2.23e+03 | 47.8 | 2190 | 2300 |
| annals: abandoned | 187 | 199 | 145 | 177 | 23.2 | 145 | 199 |
| annals: bankruptcy | 7 | 3 | 4 | 4.67 | 1.7 | 3 | 7 |
| annals: battle | 204 | 199 | 270 | 224 | 32.4 | 199 | 270 |
| annals: capital_moved | 39 | 58 | 47 | 48 | 7.79 | 39 | 58 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 40 | 40 | 40 | 40 | 0 | 40 | 40 |
| annals: colony_founded | 7 | 1 | 2 | 3.33 | 2.62 | 1 | 7 |
| annals: converted | 256 | 104 | 375 | 245 | 111 | 104 | 375 |
| annals: coup | 7 | 6 | 7 | 6.67 | 0.471 | 6 | 7 |
| annals: crowned | 1356 | 1770 | 1921 | 1.68e+03 | 239 | 1356 | 1921 |
| annals: defection | 6 | 6 | 3 | 5 | 1.41 | 3 | 6 |
| annals: delta_grown | 40 | 40 | 40 | 40 | 0 | 40 | 40 |
| annals: discovery | 120 | 118 | 120 | 119 | 0.943 | 118 | 120 |
| annals: discovery_realm | 2009 | 2246 | 2019 | 2.09e+03 | 109 | 2009 | 2246 |
| annals: earthquake | 89 | 85 | 81 | 85 | 3.27 | 81 | 89 |
| annals: eruption | 72 | 69 | 52 | 64.3 | 8.81 | 52 | 72 |
| annals: faith_died | 97 | 129 | 131 | 119 | 15.6 | 97 | 131 |
| annals: faith_founded | 111 | 143 | 124 | 126 | 13.1 | 111 | 143 |
| annals: faith_split | 16 | 7 | 31 | 18 | 9.9 | 7 | 31 |
| annals: famine | 258 | 264 | 222 | 248 | 18.5 | 222 | 264 |
| annals: flood | 146 | 154 | 161 | 154 | 6.13 | 146 | 161 |
| annals: founded | 1565 | 1725 | 1186 | 1.49e+03 | 226 | 1186 | 1725 |
| annals: glacier_advance | 43 | 38 | 39 | 40 | 2.16 | 38 | 43 |
| annals: glacier_retreat | 34 | 38 | 41 | 37.7 | 2.87 | 34 | 41 |
| annals: heir_named | 522 | 699 | 595 | 605 | 72.6 | 522 | 699 |
| annals: hired | 4 | 3 | 2 | 3 | 0.816 | 2 | 4 |
| annals: institution | 318 | 344 | 338 | 333 | 11.1 | 318 | 344 |
| annals: joined | 589 | 634 | 436 | 553 | 84.7 | 436 | 634 |
| annals: marriage | 31 | 36 | 45 | 37.3 | 5.79 | 31 | 45 |
| annals: migration | 28 | 19 | 16 | 21 | 5.1 | 16 | 28 |
| annals: mining | 12 | 8 | 30 | 16.7 | 9.57 | 8 | 30 |
| annals: named | 1565 | 1725 | 1186 | 1.49e+03 | 226 | 1186 | 1725 |
| annals: peace | 163 | 170 | 231 | 188 | 30.5 | 163 | 231 |
| annals: personal_union | 10 | 14 | 18 | 14 | 3.27 | 10 | 18 |
| annals: plague | 15 | 20 | 20 | 18.3 | 2.36 | 15 | 20 |
| annals: razed | 41 | 49 | 31 | 40.3 | 7.36 | 31 | 49 |
| annals: realm_fell | 17 | 15 | 17 | 16.3 | 0.943 | 15 | 17 |
| annals: realm_founded | 49 | 53 | 52 | 51.3 | 1.7 | 49 | 53 |
| annals: regime_changed | 107 | 138 | 157 | 134 | 20.6 | 107 | 157 |
| annals: resettled | 89 | 102 | 66 | 85.7 | 14.9 | 66 | 102 |
| annals: rising | 125 | 206 | 111 | 147 | 41.9 | 111 | 206 |
| annals: river_moved | 20 | 16 | 32 | 22.7 | 6.8 | 16 | 32 |
| annals: ruler_died | 965 | 1342 | 1279 | 1.2e+03 | 165 | 965 | 1342 |
| annals: ruler_left | 344 | 375 | 592 | 437 | 110 | 344 | 592 |
| annals: sacked | 295 | 382 | 247 | 308 | 55.9 | 247 | 382 |
| annals: sea_fell | 10 | 6 | 9 | 8.33 | 1.7 | 6 | 10 |
| annals: sea_rose | 6 | 8 | 11 | 8.33 | 2.05 | 6 | 11 |
| annals: stance_changed | 101 | 142 | 101 | 115 | 19.3 | 101 | 142 |
| annals: struck | 876 | 1081 | 465 | 807 | 256 | 465 | 1081 |
| annals: subdued | 700 | 827 | 562 | 696 | 108 | 562 | 827 |
| annals: succession_crisis | 133 | 149 | 146 | 143 | 6.94 | 133 | 149 |
| annals: sundered | 9 | 7 | 7 | 7.67 | 0.943 | 7 | 9 |
| annals: taken | 131 | 142 | 174 | 149 | 18.2 | 131 | 174 |
| annals: tribute | 95 | 114 | 158 | 122 | 26.4 | 95 | 158 |
| annals: war | 147 | 156 | 215 | 173 | 30.2 | 147 | 215 |
| bench: rank-size exponent | 0.986 | 0.871 | 1.08 | 0.978 | 0.0847 | 0.871 | 1.08 |
| bench: urban share (towns of 5000+) | 0.0838 | 0.0726 | 0.102 | 0.0862 | 0.0123 | 0.0726 | 0.102 |
| bench: largest town share of town people | 0.0778 | 0.0617 | 0.0982 | 0.0792 | 0.0149 | 0.0617 | 0.0982 |
| bench: primacy (largest / second town of a realm) | 5.04 | 2.16 | 4.96 | 4.05 | 1.34 | 2.16 | 5.04 |
| bench: realms ended | 19 | 17 | 22 | 19.3 | 2.05 | 17 | 22 |
| bench: realm lifetime median (years) | 85 | 235 | 240 | 187 | 71.9 | 85 | 240 |
| bench: realm lifetime mean (years) | 236 | 334 | 347 | 306 | 49.4 | 236 | 347 |
| bench: realm lifetime quartiles (years) | 45-162 | 125-485 | 109-551 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.579 | 0.235 | 0.227 | 0.347 | 0.164 | 0.227 | 0.579 |
| bench: realm-centuries | 273 | 387 | 365 | 342 | 49.2 | 273 | 387 |
| bench: wars per realm-century | 1.08 | 0.807 | 1.18 | 1.02 | 0.156 | 0.807 | 1.18 |
| bench: famines per century (world) | 6.45 | 6.6 | 5.55 | 6.2 | 0.464 | 5.55 | 6.6 |
| bench: famines per realm-century | 0.944 | 0.683 | 0.607 | 0.745 | 0.144 | 0.607 | 0.944 |
| bench: worst plague deaths (share) | 0.258 | 0.266 | 0.186 | 0.237 | 0.0359 | 0.186 | 0.266 |
| bench: technologies spread to half the places | 104 | 105 | 112 | 107 | 3.56 | 104 | 112 |
| bench: tech spread lag median (years) | 670 | 770 | 505 | 648 | 109 | 505 | 770 |
| bench: technologies spread to half the towns (1000+) | 111 | 111 | 117 | 113 | 2.83 | 111 | 117 |
| bench: tech spread lag median, towns of 1000+ (years) | 480 | 550 | 360 | 463 | 78.5 | 360 | 550 |
| bench: spread lag smelting (years) | 470 | 790 | 300 | 520 | 203 | 300 | 790 |
| bench: spread lag bronze-working (years) | 530 | 770 | 420 | 573 | 146 | 420 | 770 |
| bench: spread lag iron-working (years) | 780 | 800 | 520 | 700 | 128 | 520 | 800 |
| bench: spread lag steelmaking (years) | 920 | 720 | 510 | 717 | 167 | 510 | 920 |
| bench: spread lag papermaking (years) | 540 | 680 | 650 | 623 | 60.2 | 540 | 680 |
| bench: spread lag minting (years) | 560 | 920 | 450 | 643 | 201 | 450 | 920 |
| bench: spread lag shipbuilding (years) | 650 | 290 | 460 | 467 | 147 | 290 | 650 |
| cards | 1470 | 1565 | 1333 | 1.46e+03 | 95.2 | 1333 | 1565 |
| cards: ruler | 267 | 281 | 251 | 266 | 12.3 | 251 | 281 |
| cards: rare or better | 137 | 174 | 134 | 148 | 18.2 | 134 | 174 |
| bonds | 5772 | 9302 | 5860 | 6.98e+03 | 1.64e+03 | 5772 | 9302 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.986 | 0.871 | 1.08 | 0.978 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 5.04 | 2.16 | 4.96 | 4.05 | above | 1/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0838 | 0.0726 | 0.102 | 0.0862 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 85 | 235 | 240 | 187 | within | 3/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.579 | 0.235 | 0.227 | 0.347 | within | 1/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.08 | 0.807 | 1.18 | 1.02 | within | 2/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 670 | 770 | 505 | 648 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 480 | 550 | 360 | 463 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.258 | 0.266 | 0.186 | 0.237 | below | 2/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.944 | 0.683 | 0.607 | 0.745 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## sixth: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 50 | 30.4 | 43.4 | 41.3 | 8.17 | 30.4 | 50 |
| languages | 253 | 316 | 303 | 291 | 27.2 | 253 | 316 |
| places | 1100 | 742 | 1040 | 961 | 157 | 742 | 1100 |
| size gini | 0.823 | 0.836 | 0.788 | 0.816 | 0.02 | 0.788 | 0.836 |
| top 10% share | 0.739 | 0.784 | 0.705 | 0.743 | 0.0323 | 0.705 | 0.784 |
| realms standing | 22 | 20 | 17 | 19.7 | 2.05 | 17 | 22 |
| realms ever | 54 | 31 | 31 | 38.7 | 10.8 | 31 | 54 |
| wars | 101 | 114 | 95 | 103 | 7.93 | 95 | 114 |
| realms ever: human | 40 | 21 | 26 | 29 | 8.04 | 21 | 40 |
| realms ever: highland | 5 | 0 | 1 | 2 | 2.16 | 0 | 5 |
| realms ever: forest | 9 | 10 | 4 | 7.67 | 2.62 | 4 | 10 |
| wars: stronger | 84 | 96 | 67 | 82.3 | 11.9 | 67 | 96 |
| wars: other faith | 21 | 42 | 33 | 32 | 8.6 | 21 | 42 |
| wars: lost lands | 23 | 8 | 42 | 24.3 | 13.9 | 8 | 42 |
| wars: rich neighbour | 15 | 10 | 2 | 9 | 5.35 | 2 | 15 |
| wars: covets | 35 | 14 | 19 | 22.7 | 8.96 | 14 | 35 |
| wars: better arms | 36 | 56 | 32 | 41.3 | 10.5 | 32 | 56 |
| wars: feud | 2 | 3 | 2 | 2.33 | 0.471 | 2 | 3 |
| realms: regime tribal | 4 | 2 | 2 | 2.67 | 0.943 | 2 | 4 |
| realms: regime feudal | 4 | 5 | 4 | 4.33 | 0.471 | 4 | 5 |
| realms: regime oligarchy | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime merchant | 1 | 1 | 3 | 1.67 | 0.943 | 1 | 3 |
| realms: regime republic | 8 | 4 | 4 | 5.33 | 1.89 | 4 | 8 |
| realms: regime commune | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: regime dictatorship | 3 | 7 | 3 | 4.33 | 1.89 | 3 | 7 |
| realms: regime theocracy | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: stance neutral | 9 | 8 | 7 | 8 | 0.816 | 7 | 9 |
| realms: stance expansionist | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| realms: stance isolationist | 4 | 3 | 3 | 3.33 | 0.471 | 3 | 4 |
| realms: stance colonialist | 3 | 2 | 3 | 2.67 | 0.471 | 2 | 3 |
| realms: stance city_state | 2 | 2 | 2 | 2 | 0 | 2 | 2 |
| realms: stance nomadic | 3 | 4 | 2 | 3 | 0.816 | 2 | 4 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.8 | 1.72 | 1.83 | 1.78 | 0.047 | 1.72 | 1.83 |
| regime changes | 102 | 49 | 73 | 74.7 | 21.7 | 49 | 102 |
| stance changes | 86 | 70 | 96 | 84 | 10.7 | 70 | 96 |
| coups | 19 | 3 | 4 | 8.67 | 7.32 | 3 | 19 |
| marriages | 16 | 26 | 18 | 20 | 4.32 | 16 | 26 |
| bankruptcies | 4 | 1 | 1 | 2 | 1.41 | 1 | 4 |
| defections | 2 | 1 | 0 | 1 | 0.816 | 0 | 2 |
| tributes and bribes | 57 | 86 | 67 | 70 | 12 | 57 | 86 |
| hirings of swords | 1 | 6 | 0 | 2.33 | 2.62 | 0 | 6 |
| development: wealth, tribal | 0.495 | 0.38 | 0.426 | 0.433 | 0.0474 | 0.38 | 0.495 |
| development: technologies, tribal | 42.5 | 29.5 | 37 | 36.3 | 5.33 | 29.5 | 42.5 |
| development: wealth, feudal | 0.512 | 0.502 | 0.478 | 0.497 | 0.0143 | 0.478 | 0.512 |
| development: technologies, feudal | 70.8 | 40.6 | 83 | 64.8 | 17.8 | 40.6 | 83 |
| development: wealth, oligarchy | 0.59 | - | 0.493 | 0.541 | 0.0485 | 0.493 | 0.59 |
| development: technologies, oligarchy | 110 | - | 78 | 94 | 16 | 78 | 110 |
| development: wealth, merchant | 0.594 | 0.777 | 0.894 | 0.755 | 0.123 | 0.594 | 0.894 |
| development: technologies, merchant | 97 | 120 | 101 | 106 | 10.1 | 97 | 120 |
| development: wealth, republic | 0.603 | 0.734 | 0.584 | 0.64 | 0.0669 | 0.584 | 0.734 |
| development: technologies, republic | 114 | 120 | 108 | 114 | 4.69 | 108 | 120 |
| development: wealth, commune | 0.424 | - | - | 0.424 | 0 | 0.424 | 0.424 |
| development: technologies, commune | 92 | - | - | 92 | 0 | 92 | 92 |
| development: wealth, dictatorship | 0.635 | 0.54 | 0.566 | 0.58 | 0.04 | 0.54 | 0.635 |
| development: technologies, dictatorship | 101 | 56.1 | 115 | 90.5 | 25 | 56.1 | 115 |
| development: wealth, theocracy | - | 0.495 | - | 0.495 | 0 | 0.495 | 0.495 |
| development: technologies, theocracy | - | 34 | - | 34 | 0 | 34 | 34 |
| realms ever: regime tribal | 24 | 10 | 13 | 15.7 | 6.02 | 10 | 24 |
| realms ever: regime feudal | 22 | 19 | 19 | 20 | 1.41 | 19 | 22 |
| realms ever: regime oligarchy | 7 | 5 | 8 | 6.67 | 1.25 | 5 | 8 |
| realms ever: regime merchant | 19 | 4 | 8 | 10.3 | 6.34 | 4 | 19 |
| realms ever: regime republic | 11 | 9 | 6 | 8.67 | 2.05 | 6 | 11 |
| realms ever: regime commune | 2 | 2 | 5 | 3 | 1.41 | 2 | 5 |
| realms ever: regime dictatorship | 15 | 10 | 10 | 11.7 | 2.36 | 10 | 15 |
| realms ever: regime theocracy | 4 | 4 | 3 | 3.67 | 0.471 | 3 | 4 |
| realms ever: stance neutral | 26 | 18 | 20 | 21.3 | 3.4 | 18 | 26 |
| realms ever: stance expansionist | 23 | 14 | 17 | 18 | 3.74 | 14 | 23 |
| realms ever: stance isolationist | 26 | 14 | 15 | 18.3 | 5.44 | 14 | 26 |
| realms ever: stance colonialist | 9 | 4 | 9 | 7.33 | 2.36 | 4 | 9 |
| realms ever: stance city_state | 18 | 10 | 10 | 12.7 | 3.77 | 10 | 18 |
| realms ever: stance nomadic | 6 | 12 | 4 | 7.33 | 3.4 | 4 | 12 |
| successions by claim | 0 | 7 | 10 | 5.67 | 4.19 | 0 | 10 |
| wars: plunder | 12 | 16 | 2 | 10 | 5.89 | 2 | 16 |
| wars: hire | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| wars: raid | 6 | 18 | 2 | 8.67 | 6.8 | 2 | 18 |
| wars: expansion | 7 | 13 | 12 | 10.7 | 2.62 | 7 | 13 |
| wars: a side hired swords (not a reason) | 1 | 6 | 0 | 2.33 | 2.62 | 0 | 6 |
| colonial joins | 13 | 3 | 17 | 11 | 5.89 | 3 | 17 |
| plunder carried off at a peace | 5 | 8 | 0 | 4.33 | 3.3 | 0 | 8 |
| wealth sd | 0.207 | 0.193 | 0.194 | 0.198 | 0.00618 | 0.193 | 0.207 |
| wealth gini | 0.242 | 0.214 | 0.227 | 0.228 | 0.0115 | 0.214 | 0.242 |
| places knowing smelting | 840 | 501 | 795 | 712 | 150 | 501 | 840 |
| first smelting | 1170 | 1090 | 1200 | 1.15e+03 | 46.4 | 1090 | 1200 |
| places knowing bronze-working | 795 | 379 | 708 | 627 | 179 | 379 | 795 |
| first bronze-working | 1170 | 1360 | 1390 | 1.31e+03 | 97.4 | 1170 | 1390 |
| places knowing iron-working | 668 | 236 | 542 | 482 | 181 | 236 | 668 |
| first iron-working | 2260 | 2270 | 1880 | 2.14e+03 | 182 | 1880 | 2270 |
| places knowing steelmaking | 539 | 183 | 348 | 357 | 145 | 183 | 539 |
| first steelmaking | 2480 | 2660 | 3010 | 2.72e+03 | 220 | 2480 | 3010 |
| places knowing papermaking | 636 | 222 | 605 | 488 | 188 | 222 | 636 |
| first papermaking | 1550 | 1850 | 2030 | 1.81e+03 | 198 | 1550 | 2030 |
| places knowing minting | 777 | 362 | 684 | 608 | 178 | 362 | 777 |
| first minting | 1470 | 1330 | 1340 | 1.38e+03 | 63.8 | 1330 | 1470 |
| places knowing shipbuilding | 830 | 587 | 785 | 734 | 106 | 587 | 830 |
| first shipbuilding | 840 | 1060 | 750 | 883 | 130 | 750 | 1060 |
| annals: abandoned | 7363 | 866 | 1544 | 3.26e+03 | 2.92e+03 | 866 | 7363 |
| annals: bankruptcy | 4 | 1 | 1 | 2 | 1.41 | 1 | 4 |
| annals: battle | 135 | 134 | 120 | 130 | 6.85 | 120 | 135 |
| annals: capital_moved | 60 | 60 | 43 | 54.3 | 8.01 | 43 | 60 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 20 | 20 | 20 | 20 | 0 | 20 | 20 |
| annals: colony_founded | 13 | 1 | 11 | 8.33 | 5.25 | 1 | 13 |
| annals: converted | 138 | 129 | 98 | 122 | 17.1 | 98 | 138 |
| annals: coup | 19 | 3 | 4 | 8.67 | 7.32 | 3 | 19 |
| annals: crowned | 1237 | 863 | 990 | 1.03e+03 | 155 | 863 | 1237 |
| annals: defection | 2 | 1 | - | 1.5 | 0.5 | 1 | 2 |
| annals: delta_grown | 31 | 31 | 31 | 31 | 0 | 31 | 31 |
| annals: discovery | 120 | 120 | 119 | 120 | 0.471 | 119 | 120 |
| annals: discovery_realm | 1819 | 947 | 1260 | 1.34e+03 | 361 | 947 | 1819 |
| annals: earthquake | 111 | 112 | 106 | 110 | 2.62 | 106 | 112 |
| annals: eruption | 82 | 82 | 61 | 75 | 9.9 | 61 | 82 |
| annals: faith_died | 122 | 59 | 76 | 85.7 | 26.6 | 59 | 122 |
| annals: faith_founded | 134 | 74 | 86 | 98 | 25.9 | 74 | 134 |
| annals: faith_split | 9 | 5 | 12 | 8.67 | 2.87 | 5 | 12 |
| annals: famine | 274 | 105 | 216 | 198 | 70.1 | 105 | 274 |
| annals: flood | 67 | 71 | 91 | 76.3 | 10.5 | 67 | 91 |
| annals: founded | 2138 | 1047 | 1570 | 1.58e+03 | 446 | 1047 | 2138 |
| annals: glacier_advance | 47 | 34 | 34 | 38.3 | 6.13 | 34 | 47 |
| annals: glacier_retreat | 34 | 35 | 35 | 34.7 | 0.471 | 34 | 35 |
| annals: heir_named | 477 | 314 | 427 | 406 | 68.2 | 314 | 477 |
| annals: hired | 1 | 6 | - | 3.5 | 2.5 | 1 | 6 |
| annals: institution | 244 | 125 | 193 | 187 | 48.7 | 125 | 244 |
| annals: joined | 555 | 264 | 356 | 392 | 121 | 264 | 555 |
| annals: marriage | 16 | 26 | 18 | 20 | 4.32 | 16 | 26 |
| annals: migration | 13 | 20 | 17 | 16.7 | 2.87 | 13 | 20 |
| annals: mining | 104 | 94 | 87 | 95 | 6.98 | 87 | 104 |
| annals: named | 2138 | 1047 | 1569 | 1.58e+03 | 446 | 1047 | 2138 |
| annals: peace | 123 | 123 | 107 | 118 | 7.54 | 107 | 123 |
| annals: personal_union | 12 | 8 | 12 | 10.7 | 1.89 | 8 | 12 |
| annals: plague | 15 | 18 | 19 | 17.3 | 1.7 | 15 | 19 |
| annals: razed | 41 | 37 | 49 | 42.3 | 4.99 | 37 | 49 |
| annals: realm_fell | 28 | 11 | 14 | 17.7 | 7.41 | 11 | 28 |
| annals: realm_founded | 54 | 31 | 31 | 38.7 | 10.8 | 31 | 54 |
| annals: regime_changed | 102 | 49 | 73 | 74.7 | 21.7 | 49 | 102 |
| annals: resettled | 6326 | 561 | 1014 | 2.63e+03 | 2.62e+03 | 561 | 6326 |
| annals: rising | 402 | 267 | 253 | 307 | 67.2 | 253 | 402 |
| annals: river_moved | 9 | 8 | 9 | 8.67 | 0.471 | 8 | 9 |
| annals: ruler_died | 886 | 562 | 782 | 743 | 135 | 562 | 886 |
| annals: ruler_left | 299 | 270 | 177 | 249 | 52 | 177 | 299 |
| annals: sacked | 351 | 217 | 270 | 279 | 55.1 | 217 | 351 |
| annals: sea_fell | 12 | 24 | 21 | 19 | 5.1 | 12 | 24 |
| annals: sea_rose | 7 | 21 | 21 | 16.3 | 6.6 | 7 | 21 |
| annals: shortage | 1 | - | - | 1 | 0 | 1 | 1 |
| annals: stance_changed | 86 | 70 | 96 | 84 | 10.7 | 70 | 96 |
| annals: struck | 27955 | 3433 | 5798 | 1.24e+04 | 1.1e+04 | 3433 | 27955 |
| annals: subdued | 774 | 355 | 515 | 548 | 173 | 355 | 774 |
| annals: succession_crisis | 109 | 60 | 124 | 97.7 | 27.3 | 60 | 124 |
| annals: sundered | 8 | 6 | 5 | 6.33 | 1.25 | 5 | 8 |
| annals: taken | 99 | 106 | 74 | 93 | 13.7 | 74 | 106 |
| annals: tribute | 57 | 86 | 67 | 70 | 12 | 57 | 86 |
| annals: war | 101 | 114 | 95 | 103 | 7.93 | 95 | 114 |
| bench: rank-size exponent | 0.818 | 1.01 | 0.897 | 0.907 | 0.0771 | 0.818 | 1.01 |
| bench: urban share (towns of 5000+) | 0.103 | 0.0597 | 0.0563 | 0.0729 | 0.0211 | 0.0563 | 0.103 |
| bench: largest town share of town people | 0.0784 | 0.0741 | 0.0422 | 0.0649 | 0.0161 | 0.0422 | 0.0784 |
| bench: primacy (largest / second town of a realm) | 3.85 | 1.98 | 1.52 | 2.45 | 1.01 | 1.52 | 3.85 |
| bench: realms ended | 32 | 11 | 14 | 19 | 9.27 | 11 | 32 |
| bench: realm lifetime median (years) | 110 | 250 | 190 | 183 | 57.3 | 110 | 250 |
| bench: realm lifetime mean (years) | 251 | 710 | 266 | 409 | 213 | 251 | 710 |
| bench: realm lifetime quartiles (years) | 45-405 | 142-920 | 65-301 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.469 | 0.182 | 0.357 | 0.336 | 0.118 | 0.182 | 0.469 |
| bench: realm-centuries | 276 | 202 | 256 | 245 | 31.1 | 202 | 276 |
| bench: wars per realm-century | 0.731 | 1.13 | 0.742 | 0.866 | 0.184 | 0.731 | 1.13 |
| bench: famines per century (world) | 6.85 | 2.62 | 5.4 | 4.96 | 1.75 | 2.62 | 6.85 |
| bench: famines per realm-century | 0.992 | 0.519 | 0.843 | 0.785 | 0.198 | 0.519 | 0.992 |
| bench: worst plague deaths (share) | 0.365 | 0.213 | 0.315 | 0.298 | 0.0634 | 0.213 | 0.365 |
| bench: technologies spread to half the places | 62 | 29 | 58 | 49.7 | 14.7 | 29 | 62 |
| bench: tech spread lag median (years) | 1.87e+03 | 1.54e+03 | 1.52e+03 | 1.64e+03 | 162 | 1.52e+03 | 1.87e+03 |
| bench: technologies spread to half the towns (1000+) | 105 | 119 | 97 | 107 | 9.09 | 97 | 119 |
| bench: tech spread lag median, towns of 1000+ (years) | 420 | 360 | 620 | 467 | 111 | 360 | 620 |
| bench: spread lag smelting (years) | 1580 | 1810 | 1600 | 1.66e+03 | 104 | 1580 | 1810 |
| bench: spread lag bronze-working (years) | 2230 | 2340 | 2110 | 2.23e+03 | 93.9 | 2110 | 2340 |
| bench: spread lag iron-working (years) | 1440 | - | 2070 | 1.76e+03 | 315 | 1440 | 2070 |
| bench: spread lag papermaking (years) | 2100 | - | 1420 | 1.76e+03 | 340 | 1420 | 2100 |
| bench: spread lag minting (years) | 1980 | 2520 | 2110 | 2.2e+03 | 230 | 1980 | 2520 |
| bench: spread lag shipbuilding (years) | 1510 | 1540 | 2050 | 1.7e+03 | 248 | 1510 | 2050 |
| cards | 1347 | 715 | 992 | 1.02e+03 | 259 | 715 | 1347 |
| cards: ruler | 210 | 110 | 175 | 165 | 41.4 | 110 | 210 |
| cards: rare or better | 286 | 127 | 107 | 173 | 80.1 | 107 | 286 |
| bonds | 17403 | 2718 | 1280 | 7.13e+03 | 7.29e+03 | 1280 | 17403 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.818 | 1.01 | 0.897 | 0.907 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 3.85 | 1.98 | 1.52 | 2.45 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.103 | 0.0597 | 0.0563 | 0.0729 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 110 | 250 | 190 | 183 | within | 3/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.469 | 0.182 | 0.357 | 0.336 | within | 2/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0.731 | 1.13 | 0.742 | 0.866 | below | 1/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 1.87e+03 | 1.54e+03 | 1.52e+03 | 1.64e+03 | above | 0/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 420 | 360 | 620 | 467 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.365 | 0.213 | 0.315 | 0.298 | within | 2/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.992 | 0.519 | 0.843 | 0.785 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## seventh: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 80.5 | 156 | 94.9 | 111 | 32.8 | 80.5 | 156 |
| languages | 265 | 436 | 229 | 310 | 90.3 | 229 | 436 |
| places | 2267 | 2265 | 2278 | 2.27e+03 | 5.72 | 2265 | 2278 |
| size gini | 0.837 | 0.819 | 0.844 | 0.833 | 0.0106 | 0.819 | 0.844 |
| top 10% share | 0.781 | 0.745 | 0.781 | 0.769 | 0.017 | 0.745 | 0.781 |
| realms standing | 33 | 86 | 45 | 54.7 | 22.7 | 33 | 86 |
| realms ever | 77 | 198 | 108 | 128 | 51.3 | 77 | 198 |
| wars | 463 | 564 | 555 | 527 | 45.6 | 463 | 564 |
| realms ever: human | 38 | 147 | 52 | 79 | 48.4 | 38 | 147 |
| realms ever: highland | 0 | 46 | 20 | 22 | 18.8 | 0 | 46 |
| realms ever: forest | 39 | 5 | 36 | 26.7 | 15.4 | 5 | 39 |
| wars: stronger | 334 | 448 | 422 | 401 | 48.8 | 334 | 448 |
| wars: other faith | 47 | 264 | 108 | 140 | 91.4 | 47 | 264 |
| wars: lost lands | 154 | 172 | 162 | 163 | 7.36 | 154 | 172 |
| wars: rich neighbour | 66 | 26 | 78 | 56.7 | 22.2 | 26 | 78 |
| wars: covets | 55 | 135 | 82 | 90.7 | 33.2 | 55 | 135 |
| wars: better arms | 68 | 209 | 134 | 137 | 57.6 | 68 | 209 |
| wars: feud | 71 | 22 | 82 | 58.3 | 26.1 | 22 | 82 |
| realms: regime tribal | 4 | 6 | 8 | 6 | 1.63 | 4 | 8 |
| realms: regime feudal | 14 | 11 | 18 | 14.3 | 2.87 | 11 | 18 |
| realms: regime oligarchy | 0 | 13 | 1 | 4.67 | 5.91 | 0 | 13 |
| realms: regime merchant | 2 | 17 | 3 | 7.33 | 6.85 | 2 | 17 |
| realms: regime republic | 5 | 18 | 9 | 10.7 | 5.44 | 5 | 18 |
| realms: regime commune | 0 | 9 | 1 | 3.33 | 4.03 | 0 | 9 |
| realms: regime dictatorship | 8 | 12 | 5 | 8.33 | 2.87 | 5 | 12 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 12 | 37 | 18 | 22.3 | 10.7 | 12 | 37 |
| realms: stance expansionist | 2 | 6 | 3 | 3.67 | 1.7 | 2 | 6 |
| realms: stance isolationist | 5 | 23 | 5 | 11 | 8.49 | 5 | 23 |
| realms: stance colonialist | 5 | 3 | 6 | 4.67 | 1.25 | 3 | 6 |
| realms: stance city_state | 1 | 14 | 4 | 6.33 | 5.56 | 1 | 14 |
| realms: stance nomadic | 8 | 3 | 9 | 6.67 | 2.62 | 3 | 9 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.64 | 1.89 | 1.68 | 1.74 | 0.11 | 1.64 | 1.89 |
| regime changes | 172 | 304 | 180 | 219 | 60.4 | 172 | 304 |
| stance changes | 141 | 288 | 185 | 205 | 61.6 | 141 | 288 |
| coups | 44 | 28 | 20 | 30.7 | 9.98 | 20 | 44 |
| marriages | 100 | 103 | 122 | 108 | 9.74 | 100 | 122 |
| bankruptcies | 54 | 14 | 62 | 43.3 | 21 | 14 | 62 |
| defections | 24 | 41 | 33 | 32.7 | 6.94 | 24 | 41 |
| tributes and bribes | 248 | 374 | 294 | 305 | 52.1 | 248 | 374 |
| hirings of swords | 18 | 23 | 30 | 23.7 | 4.92 | 18 | 30 |
| development: wealth, tribal | 0.528 | 0.342 | 0.463 | 0.444 | 0.0771 | 0.342 | 0.528 |
| development: technologies, tribal | 45.8 | 53.8 | 32.6 | 44.1 | 8.74 | 32.6 | 53.8 |
| development: wealth, feudal | 0.44 | 0.387 | 0.42 | 0.416 | 0.0218 | 0.387 | 0.44 |
| development: technologies, feudal | 55.2 | 75.7 | 47.9 | 59.6 | 11.8 | 47.9 | 75.7 |
| development: wealth, oligarchy | - | 0.507 | 0.797 | 0.652 | 0.145 | 0.507 | 0.797 |
| development: technologies, oligarchy | - | 104 | 107 | 106 | 1.27 | 104 | 107 |
| development: wealth, merchant | 0.786 | 0.633 | 0.873 | 0.764 | 0.0994 | 0.633 | 0.873 |
| development: technologies, merchant | 116 | 113 | 103 | 111 | 5.26 | 103 | 116 |
| development: wealth, republic | 0.757 | 0.521 | 0.647 | 0.642 | 0.0965 | 0.521 | 0.757 |
| development: technologies, republic | 115 | 113 | 111 | 113 | 1.75 | 111 | 115 |
| development: wealth, commune | - | 0.436 | 0.529 | 0.483 | 0.0463 | 0.436 | 0.529 |
| development: technologies, commune | - | 109 | 97 | 103 | 5.94 | 97 | 109 |
| development: wealth, dictatorship | 0.619 | 0.539 | 0.494 | 0.551 | 0.052 | 0.494 | 0.619 |
| development: technologies, dictatorship | 91.2 | 118 | 79 | 96 | 16.2 | 79 | 118 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 50 | 63 | 67 | 60 | 7.26 | 50 | 67 |
| realms ever: regime feudal | 41 | 53 | 61 | 51.7 | 8.22 | 41 | 61 |
| realms ever: regime oligarchy | 13 | 42 | 10 | 21.7 | 14.4 | 10 | 42 |
| realms ever: regime merchant | 11 | 79 | 24 | 38 | 29.5 | 11 | 79 |
| realms ever: regime republic | 11 | 55 | 17 | 27.7 | 19.5 | 11 | 55 |
| realms ever: regime commune | 3 | 22 | 5 | 10 | 8.52 | 3 | 22 |
| realms ever: regime dictatorship | 30 | 44 | 26 | 33.3 | 7.72 | 26 | 44 |
| realms ever: regime theocracy | 8 | 16 | 8 | 10.7 | 3.77 | 8 | 16 |
| realms ever: stance neutral | 46 | 109 | 73 | 76 | 25.8 | 46 | 109 |
| realms ever: stance expansionist | 23 | 57 | 41 | 40.3 | 13.9 | 23 | 57 |
| realms ever: stance isolationist | 29 | 79 | 38 | 48.7 | 21.8 | 29 | 79 |
| realms ever: stance colonialist | 13 | 10 | 10 | 11 | 1.41 | 10 | 13 |
| realms ever: stance city_state | 15 | 68 | 26 | 36.3 | 22.8 | 15 | 68 |
| realms ever: stance nomadic | 38 | 26 | 36 | 33.3 | 5.25 | 26 | 38 |
| successions by claim | 8 | 29 | 10 | 15.7 | 9.46 | 8 | 29 |
| wars: plunder | 125 | 53 | 133 | 104 | 36 | 53 | 133 |
| wars: hire | 6 | 4 | 6 | 5.33 | 0.943 | 4 | 6 |
| wars: raid | 251 | 44 | 217 | 171 | 90.6 | 44 | 251 |
| wars: expansion | 27 | 76 | 69 | 57.3 | 21.6 | 27 | 76 |
| wars: a side hired swords (not a reason) | 17 | 22 | 30 | 23 | 5.35 | 17 | 30 |
| colonial joins | 9 | 26 | 10 | 15 | 7.79 | 9 | 26 |
| plunder carried off at a peace | 61 | 20 | 50 | 43.7 | 17.3 | 20 | 61 |
| wealth sd | 0.232 | 0.159 | 0.239 | 0.21 | 0.0362 | 0.159 | 0.239 |
| wealth gini | 0.274 | 0.176 | 0.282 | 0.244 | 0.0484 | 0.176 | 0.282 |
| places knowing smelting | 1841 | 2146 | 1755 | 1.91e+03 | 168 | 1755 | 2146 |
| first smelting | 830 | 840 | 760 | 810 | 35.6 | 760 | 840 |
| places knowing bronze-working | 1454 | 2056 | 1482 | 1.66e+03 | 277 | 1454 | 2056 |
| first bronze-working | 1210 | 1400 | 1620 | 1.41e+03 | 168 | 1210 | 1620 |
| places knowing iron-working | 1008 | 1917 | 1092 | 1.34e+03 | 410 | 1008 | 1917 |
| first iron-working | 2200 | 1880 | 1890 | 1.99e+03 | 149 | 1880 | 2200 |
| places knowing steelmaking | 659 | 1795 | 848 | 1.1e+03 | 497 | 659 | 1795 |
| first steelmaking | 2910 | 2130 | 2430 | 2.49e+03 | 321 | 2130 | 2910 |
| places knowing papermaking | 903 | 1893 | 1174 | 1.32e+03 | 418 | 903 | 1893 |
| first papermaking | 2000 | 1270 | 1840 | 1.7e+03 | 313 | 1270 | 2000 |
| places knowing minting | 1385 | 2059 | 1410 | 1.62e+03 | 312 | 1385 | 2059 |
| first minting | 1750 | 1540 | 1600 | 1.63e+03 | 88.3 | 1540 | 1750 |
| places knowing shipbuilding | 1971 | 2115 | 1750 | 1.95e+03 | 150 | 1750 | 2115 |
| first shipbuilding | 920 | 990 | 590 | 833 | 174 | 590 | 990 |
| annals: abandoned | 2744 | 1610 | 2416 | 2.26e+03 | 476 | 1610 | 2744 |
| annals: bankruptcy | 54 | 14 | 62 | 43.3 | 21 | 14 | 62 |
| annals: battle | 577 | 692 | 675 | 648 | 50.7 | 577 | 692 |
| annals: capital_moved | 209 | 166 | 213 | 196 | 21.3 | 166 | 213 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 6 | 6 | 6 | 6 | 0 | 6 | 6 |
| annals: converted | 187 | 676 | 255 | 373 | 216 | 187 | 676 |
| annals: coup | 44 | 28 | 20 | 30.7 | 9.98 | 20 | 44 |
| annals: crowned | 1584 | 4122 | 2079 | 2.6e+03 | 1.1e+03 | 1584 | 4122 |
| annals: defection | 24 | 41 | 33 | 32.7 | 6.94 | 24 | 41 |
| annals: delta_grown | 23 | 23 | 23 | 23 | 0 | 23 | 23 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 2060 | 4697 | 2780 | 3.18e+03 | 1.11e+03 | 2060 | 4697 |
| annals: earthquake | 66 | 60 | 57 | 61 | 3.74 | 57 | 66 |
| annals: eruption | 70 | 67 | 52 | 63 | 7.87 | 52 | 70 |
| annals: faith_died | 172 | 476 | 194 | 281 | 138 | 172 | 476 |
| annals: faith_founded | 194 | 465 | 214 | 291 | 123 | 194 | 465 |
| annals: faith_split | 12 | 56 | 18 | 28.7 | 19.5 | 12 | 56 |
| annals: famine | 260 | 456 | 338 | 351 | 80.6 | 260 | 456 |
| annals: flood | 143 | 136 | 183 | 154 | 20.7 | 136 | 183 |
| annals: founded | 2889 | 3007 | 3175 | 3.02e+03 | 117 | 2889 | 3175 |
| annals: glacier_advance | 47 | 41 | 40 | 42.7 | 3.09 | 40 | 47 |
| annals: glacier_retreat | 32 | 42 | 47 | 40.3 | 6.24 | 32 | 47 |
| annals: heir_named | 813 | 1212 | 1087 | 1.04e+03 | 167 | 813 | 1212 |
| annals: hired | 18 | 23 | 30 | 23.7 | 4.92 | 18 | 30 |
| annals: institution | 303 | 725 | 349 | 459 | 189 | 303 | 725 |
| annals: joined | 1203 | 1160 | 1393 | 1.25e+03 | 101 | 1160 | 1393 |
| annals: marriage | 100 | 103 | 122 | 108 | 9.74 | 100 | 122 |
| annals: migration | 11 | 19 | 13 | 14.3 | 3.4 | 11 | 19 |
| annals: mining | 3 | 9 | 6 | 6 | 2.45 | 3 | 9 |
| annals: named | 2889 | 3007 | 3175 | 3.02e+03 | 117 | 2889 | 3175 |
| annals: peace | 501 | 656 | 609 | 589 | 64.9 | 501 | 656 |
| annals: personal_union | 14 | 28 | 30 | 24 | 7.12 | 14 | 30 |
| annals: plague | 20 | 48 | 19 | 29 | 13.4 | 19 | 48 |
| annals: razed | 118 | 141 | 124 | 128 | 9.74 | 118 | 141 |
| annals: realm_fell | 42 | 105 | 57 | 68 | 26.9 | 42 | 105 |
| annals: realm_founded | 77 | 198 | 108 | 128 | 51.3 | 77 | 198 |
| annals: regime_changed | 172 | 304 | 180 | 219 | 60.4 | 172 | 304 |
| annals: resettled | 2125 | 868 | 1519 | 1.5e+03 | 513 | 868 | 2125 |
| annals: rising | 458 | 1015 | 313 | 595 | 303 | 313 | 1015 |
| annals: river_moved | 17 | 18 | 28 | 21 | 4.97 | 17 | 28 |
| annals: ruler_died | 1266 | 2497 | 1635 | 1.8e+03 | 516 | 1266 | 2497 |
| annals: ruler_left | 243 | 1431 | 338 | 671 | 539 | 243 | 1431 |
| annals: sacked | 697 | 1016 | 817 | 843 | 132 | 697 | 1016 |
| annals: sea_fell | 12 | 6 | 9 | 9 | 2.45 | 6 | 12 |
| annals: sea_rose | 7 | 8 | 12 | 9 | 2.16 | 7 | 12 |
| annals: stance_changed | 141 | 288 | 185 | 205 | 61.6 | 141 | 288 |
| annals: struck | 11367 | 6574 | 12642 | 1.02e+04 | 2.61e+03 | 6574 | 12642 |
| annals: subdued | 1604 | 1561 | 1874 | 1.68e+03 | 139 | 1561 | 1874 |
| annals: succession_crisis | 118 | 315 | 195 | 209 | 81.1 | 118 | 315 |
| annals: sundered | 2 | 7 | 2 | 3.67 | 2.36 | 2 | 7 |
| annals: taken | 395 | 508 | 484 | 462 | 48.6 | 395 | 508 |
| annals: tribute | 248 | 374 | 294 | 305 | 52.1 | 248 | 374 |
| annals: war | 463 | 564 | 555 | 527 | 45.6 | 463 | 564 |
| bench: rank-size exponent | 0.834 | 0.786 | 0.91 | 0.844 | 0.0512 | 0.786 | 0.91 |
| bench: urban share (towns of 5000+) | 0.0828 | 0.0996 | 0.103 | 0.0953 | 0.00898 | 0.0828 | 0.103 |
| bench: largest town share of town people | 0.0465 | 0.0584 | 0.0384 | 0.0478 | 0.00821 | 0.0384 | 0.0584 |
| bench: primacy (largest / second town of a realm) | 1.58 | 3.47 | 1.79 | 2.28 | 0.843 | 1.58 | 3.47 |
| bench: realms ended | 44 | 112 | 63 | 73 | 28.6 | 44 | 112 |
| bench: realm lifetime median (years) | 245 | 172 | 345 | 254 | 70.7 | 172 | 345 |
| bench: realm lifetime mean (years) | 347 | 413 | 416 | 392 | 31.7 | 347 | 416 |
| bench: realm lifetime quartiles (years) | 90-449 | 55-602 | 92-550 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.273 | 0.366 | 0.27 | 0.303 | 0.0447 | 0.27 | 0.366 |
| bench: realm-centuries | 544 | 901 | 670 | 705 | 148 | 544 | 901 |
| bench: wars per realm-century | 1.7 | 1.25 | 1.66 | 1.54 | 0.202 | 1.25 | 1.7 |
| bench: famines per century (world) | 6.5 | 11.4 | 8.45 | 8.78 | 2.01 | 6.5 | 11.4 |
| bench: famines per realm-century | 0.478 | 0.506 | 0.504 | 0.496 | 0.0128 | 0.478 | 0.506 |
| bench: worst plague deaths (share) | 0.312 | 0.338 | 0.355 | 0.335 | 0.0178 | 0.312 | 0.355 |
| bench: technologies spread to half the places | 30 | 112 | 43 | 61.7 | 36 | 30 | 112 |
| bench: tech spread lag median (years) | 1.64e+03 | 1.08e+03 | 1.83e+03 | 1.51e+03 | 320 | 1.08e+03 | 1.83e+03 |
| bench: technologies spread to half the towns (1000+) | 113 | 118 | 110 | 114 | 3.3 | 110 | 118 |
| bench: tech spread lag median, towns of 1000+ (years) | 680 | 725 | 845 | 750 | 69.6 | 680 | 845 |
| bench: spread lag smelting (years) | 2120 | 1310 | 2390 | 1.94e+03 | 459 | 1310 | 2390 |
| bench: spread lag bronze-working (years) | 2340 | 1050 | 1880 | 1.76e+03 | 534 | 1050 | 2340 |
| bench: spread lag minting (years) | 1800 | 910 | 1900 | 1.54e+03 | 445 | 910 | 1900 |
| bench: spread lag shipbuilding (years) | 1280 | 1260 | 610 | 1.05e+03 | 311 | 610 | 1280 |
| cards | 2294 | 3382 | 2261 | 2.65e+03 | 521 | 2261 | 3382 |
| cards: ruler | 407 | 632 | 470 | 503 | 94.8 | 407 | 632 |
| cards: rare or better | 407 | 440 | 401 | 416 | 17.1 | 401 | 440 |
| bonds | 87549 | 55287 | 60557 | 6.78e+04 | 1.41e+04 | 55287 | 87549 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.834 | 0.786 | 0.91 | 0.844 | within | 2/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 1.58 | 3.47 | 1.79 | 2.28 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0828 | 0.0996 | 0.103 | 0.0953 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 245 | 172 | 345 | 254 | within | 2/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.273 | 0.366 | 0.27 | 0.303 | within | 3/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.7 | 1.25 | 1.66 | 1.54 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 1.64e+03 | 1.08e+03 | 1.83e+03 | 1.51e+03 | above | 1/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 680 | 725 | 845 | 750 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.312 | 0.338 | 0.355 | 0.335 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.478 | 0.506 | 0.504 | 0.496 | below | 2/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## wet: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 30.2 | 21.8 | 50 | 34 | 11.8 | 21.8 | 50 |
| languages | 111 | 94 | 102 | 102 | 6.94 | 94 | 111 |
| places | 302 | 205 | 718 | 408 | 223 | 205 | 718 |
| size gini | 0.813 | 0.738 | 0.849 | 0.8 | 0.0462 | 0.738 | 0.849 |
| top 10% share | 0.729 | 0.671 | 0.803 | 0.734 | 0.0541 | 0.671 | 0.803 |
| realms standing | 16 | 9 | 35 | 20 | 11 | 9 | 35 |
| realms ever | 86 | 15 | 68 | 56.3 | 30.1 | 15 | 86 |
| wars | 98 | 26 | 144 | 89.3 | 48.6 | 26 | 144 |
| realms ever: human | 14 | 8 | 17 | 13 | 3.74 | 8 | 17 |
| realms ever: highland | 72 | 3 | 51 | 42 | 28.9 | 3 | 72 |
| realms ever: forest | 0 | 4 | 0 | 1.33 | 1.89 | 0 | 4 |
| wars: stronger | 83 | 22 | 98 | 67.7 | 32.9 | 22 | 98 |
| wars: other faith | 25 | 0 | 55 | 26.7 | 22.5 | 0 | 55 |
| wars: lost lands | 14 | 5 | 22 | 13.7 | 6.94 | 5 | 22 |
| wars: rich neighbour | 5 | 4 | 4 | 4.33 | 0.471 | 4 | 5 |
| wars: covets | 25 | 4 | 31 | 20 | 11.6 | 4 | 31 |
| wars: better arms | 38 | 6 | 58 | 34 | 21.4 | 6 | 58 |
| wars: feud | 5 | 0 | 3 | 2.67 | 2.05 | 0 | 5 |
| realms: regime tribal | 7 | 3 | 4 | 4.67 | 1.7 | 3 | 7 |
| realms: regime feudal | 1 | 4 | 8 | 4.33 | 2.87 | 1 | 8 |
| realms: regime oligarchy | 2 | 0 | 3 | 1.67 | 1.25 | 0 | 3 |
| realms: regime merchant | 0 | 0 | 5 | 1.67 | 2.36 | 0 | 5 |
| realms: regime republic | 4 | 0 | 9 | 4.33 | 3.68 | 0 | 9 |
| realms: regime commune | 1 | 0 | 3 | 1.33 | 1.25 | 0 | 3 |
| realms: regime dictatorship | 1 | 2 | 3 | 2 | 0.816 | 1 | 3 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 8 | 6 | 19 | 11 | 5.72 | 6 | 19 |
| realms: stance expansionist | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: stance isolationist | 5 | 0 | 8 | 4.33 | 3.3 | 0 | 8 |
| realms: stance colonialist | 2 | 0 | 2 | 1.33 | 0.943 | 0 | 2 |
| realms: stance city_state | 0 | 1 | 2 | 1 | 0.816 | 0 | 2 |
| realms: stance nomadic | 0 | 2 | 3 | 1.67 | 1.25 | 0 | 3 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.72 | 1.74 | 2.25 | 1.91 | 0.245 | 1.72 | 2.25 |
| regime changes | 60 | 7 | 99 | 55.3 | 37.7 | 7 | 99 |
| stance changes | 73 | 22 | 93 | 62.7 | 29.9 | 22 | 93 |
| coups | 10 | 1 | 7 | 6 | 3.74 | 1 | 10 |
| marriages | 17 | 2 | 38 | 19 | 14.8 | 2 | 38 |
| bankruptcies | 2 | 1 | 3 | 2 | 0.816 | 1 | 3 |
| defections | 9 | 1 | 1 | 3.67 | 3.77 | 1 | 9 |
| tributes and bribes | 54 | 11 | 95 | 53.3 | 34.3 | 11 | 95 |
| hirings of swords | 3 | 1 | 3 | 2.33 | 0.943 | 1 | 3 |
| development: wealth, tribal | 0.347 | 0.505 | 0.459 | 0.437 | 0.0665 | 0.347 | 0.505 |
| development: technologies, tribal | 19.4 | 51 | 52.8 | 41.1 | 15.3 | 19.4 | 52.8 |
| development: wealth, feudal | 0.427 | 0.541 | 0.472 | 0.48 | 0.0467 | 0.427 | 0.541 |
| development: technologies, feudal | 37 | 72.2 | 80.4 | 63.2 | 18.8 | 37 | 80.4 |
| development: wealth, oligarchy | 0.591 | - | 0.494 | 0.542 | 0.0484 | 0.494 | 0.591 |
| development: technologies, oligarchy | 114 | - | 112 | 113 | 1 | 112 | 114 |
| development: wealth, merchant | - | - | 0.606 | 0.606 | 0 | 0.606 | 0.606 |
| development: technologies, merchant | - | - | 94.4 | 94.4 | 0 | 94.4 | 94.4 |
| development: wealth, republic | 0.601 | - | 0.534 | 0.568 | 0.0336 | 0.534 | 0.601 |
| development: technologies, republic | 116 | - | 108 | 112 | 3.53 | 108 | 116 |
| development: wealth, commune | 0.653 | - | 0.493 | 0.573 | 0.0798 | 0.493 | 0.653 |
| development: technologies, commune | 114 | - | 96 | 105 | 9 | 96 | 114 |
| development: wealth, dictatorship | 0.314 | 0.504 | 0.54 | 0.452 | 0.0991 | 0.314 | 0.54 |
| development: technologies, dictatorship | 11 | 70.5 | 117 | 66.3 | 43.5 | 11 | 117 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 71 | 9 | 34 | 38 | 25.5 | 9 | 71 |
| realms ever: regime feudal | 19 | 7 | 25 | 17 | 7.48 | 7 | 25 |
| realms ever: regime oligarchy | 6 | 1 | 12 | 6.33 | 4.5 | 1 | 12 |
| realms ever: regime merchant | 4 | 0 | 16 | 6.67 | 6.8 | 0 | 16 |
| realms ever: regime republic | 7 | 1 | 20 | 9.33 | 7.93 | 1 | 20 |
| realms ever: regime commune | 2 | 0 | 9 | 3.67 | 3.86 | 0 | 9 |
| realms ever: regime dictatorship | 17 | 3 | 11 | 10.3 | 5.73 | 3 | 17 |
| realms ever: regime theocracy | 1 | 0 | 7 | 2.67 | 3.09 | 0 | 7 |
| realms ever: stance neutral | 57 | 9 | 53 | 39.7 | 21.7 | 9 | 57 |
| realms ever: stance expansionist | 23 | 9 | 23 | 18.3 | 6.6 | 9 | 23 |
| realms ever: stance isolationist | 34 | 4 | 26 | 21.3 | 12.7 | 4 | 34 |
| realms ever: stance colonialist | 4 | 0 | 7 | 3.67 | 2.87 | 0 | 7 |
| realms ever: stance city_state | 9 | 1 | 7 | 5.67 | 3.4 | 1 | 9 |
| realms ever: stance nomadic | 3 | 5 | 9 | 5.67 | 2.49 | 3 | 9 |
| successions by claim | 2 | 0 | 4 | 2 | 1.63 | 0 | 4 |
| wars: plunder | 6 | 6 | 8 | 6.67 | 0.943 | 6 | 8 |
| wars: hire | 1 | 0 | 4 | 1.67 | 1.7 | 0 | 4 |
| wars: raid | 0 | 7 | 5 | 4 | 2.94 | 0 | 7 |
| wars: expansion | 27 | 0 | 18 | 15 | 11.2 | 0 | 27 |
| wars: a side hired swords (not a reason) | 3 | 1 | 3 | 2.33 | 0.943 | 1 | 3 |
| colonial joins | 1 | 0 | 2 | 1 | 0.816 | 0 | 2 |
| plunder carried off at a peace | 2 | 2 | 3 | 2.33 | 0.471 | 2 | 3 |
| wealth sd | 0.181 | 0.116 | 0.142 | 0.146 | 0.0266 | 0.116 | 0.181 |
| wealth gini | 0.206 | 0.127 | 0.149 | 0.16 | 0.0331 | 0.127 | 0.206 |
| places knowing smelting | 254 | 189 | 711 | 385 | 232 | 189 | 711 |
| first smelting | 2140 | 2720 | 1360 | 2.07e+03 | 557 | 1360 | 2720 |
| places knowing bronze-working | 246 | 150 | 698 | 365 | 239 | 150 | 698 |
| first bronze-working | 2320 | 3030 | 1860 | 2.4e+03 | 481 | 1860 | 3030 |
| places knowing iron-working | 184 | 91 | 632 | 302 | 236 | 91 | 632 |
| first iron-working | 2770 | 3390 | 2070 | 2.74e+03 | 539 | 2070 | 3390 |
| places knowing steelmaking | 165 | 13 | 532 | 237 | 218 | 13 | 532 |
| first steelmaking | 3130 | 3780 | 2360 | 3.09e+03 | 580 | 2360 | 3780 |
| places knowing papermaking | 185 | 185 | 643 | 338 | 216 | 185 | 643 |
| first papermaking | 1720 | 2380 | 1470 | 1.86e+03 | 384 | 1470 | 2380 |
| places knowing minting | 195 | 159 | 686 | 347 | 240 | 159 | 686 |
| first minting | 2210 | 3230 | 1650 | 2.36e+03 | 654 | 1650 | 3230 |
| places knowing shipbuilding | 251 | 181 | 710 | 381 | 235 | 181 | 710 |
| first shipbuilding | 1860 | 1730 | 1540 | 1.71e+03 | 131 | 1540 | 1860 |
| annals: abandoned | 1171 | 18 | 155 | 448 | 514 | 18 | 1171 |
| annals: bankruptcy | 2 | 1 | 3 | 2 | 0.816 | 1 | 3 |
| annals: battle | 118 | 38 | 185 | 114 | 60.1 | 38 | 185 |
| annals: capital_moved | 44 | 27 | 41 | 37.3 | 7.41 | 27 | 44 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 39 | 40 | 40 | 39.7 | 0.471 | 39 | 40 |
| annals: colony_founded | 2 | - | 15 | 8.5 | 6.5 | 2 | 15 |
| annals: converted | 72 | 4 | 166 | 80.7 | 66.4 | 4 | 166 |
| annals: coup | 10 | 1 | 7 | 6 | 3.74 | 1 | 10 |
| annals: crowned | 878 | 226 | 1309 | 804 | 445 | 226 | 1309 |
| annals: defection | 9 | 1 | 1 | 3.67 | 3.77 | 1 | 9 |
| annals: delta_grown | 16 | 16 | 16 | 16 | 0 | 16 | 16 |
| annals: discovery | 119 | 104 | 120 | 114 | 7.32 | 104 | 120 |
| annals: discovery_realm | 1518 | 365 | 1831 | 1.24e+03 | 630 | 365 | 1831 |
| annals: earthquake | 72 | 71 | 66 | 69.7 | 2.62 | 66 | 72 |
| annals: eruption | 65 | 59 | 48 | 57.3 | 7.04 | 48 | 65 |
| annals: faith_died | 56 | 7 | 149 | 70.7 | 58.9 | 7 | 149 |
| annals: faith_founded | 64 | 11 | 165 | 80 | 63.9 | 11 | 165 |
| annals: faith_split | 5 | - | 7 | 6 | 1 | 5 | 7 |
| annals: famine | 404 | 50 | 192 | 215 | 145 | 50 | 404 |
| annals: flood | 24 | 33 | 47 | 34.7 | 9.46 | 24 | 47 |
| annals: founded | 521 | 211 | 802 | 511 | 241 | 211 | 802 |
| annals: glacier_advance | 70 | 41 | 45 | 52 | 12.8 | 41 | 70 |
| annals: glacier_retreat | 34 | 35 | 37 | 35.3 | 1.25 | 34 | 37 |
| annals: heir_named | 385 | 177 | 483 | 348 | 128 | 177 | 483 |
| annals: hired | 3 | 1 | 3 | 2.33 | 0.943 | 1 | 3 |
| annals: institution | 171 | 39 | 291 | 167 | 103 | 39 | 291 |
| annals: joined | 316 | 74 | 312 | 234 | 113 | 74 | 316 |
| annals: marriage | 17 | 2 | 38 | 19 | 14.8 | 2 | 38 |
| annals: migration | 11 | 11 | 12 | 11.3 | 0.471 | 11 | 12 |
| annals: mining | 8 | 6 | 7 | 7 | 0.816 | 6 | 8 |
| annals: named | 521 | 211 | 802 | 511 | 241 | 211 | 802 |
| annals: peace | 130 | 32 | 171 | 111 | 58.3 | 32 | 171 |
| annals: personal_union | 4 | - | 14 | 9 | 5 | 4 | 14 |
| annals: plague | 13 | 1 | 33 | 15.7 | 13.2 | 1 | 33 |
| annals: razed | 19 | 3 | 25 | 15.7 | 9.29 | 3 | 25 |
| annals: realm_fell | 70 | 6 | 30 | 35.3 | 26.4 | 6 | 70 |
| annals: realm_founded | 86 | 15 | 68 | 56.3 | 30.1 | 15 | 86 |
| annals: regime_changed | 60 | 7 | 99 | 55.3 | 37.7 | 7 | 99 |
| annals: resettled | 952 | 12 | 71 | 345 | 430 | 12 | 952 |
| annals: rising | 35 | 6 | 61 | 34 | 22.5 | 6 | 61 |
| annals: river_moved | 6 | 1 | 3 | 3.33 | 2.05 | 1 | 6 |
| annals: ruler_died | 521 | 209 | 730 | 487 | 214 | 209 | 730 |
| annals: ruler_left | 271 | 2 | 513 | 262 | 209 | 2 | 513 |
| annals: sacked | 154 | 40 | 162 | 119 | 55.7 | 40 | 162 |
| annals: sea_fell | 6 | 7 | 10 | 7.67 | 1.7 | 6 | 10 |
| annals: sea_rose | 3 | 9 | 11 | 7.67 | 3.4 | 3 | 11 |
| annals: stance_changed | 73 | 22 | 93 | 62.7 | 29.9 | 22 | 93 |
| annals: struck | 6601 | 21 | 823 | 2.48e+03 | 2.93e+03 | 21 | 6601 |
| annals: subdued | 348 | 67 | 349 | 255 | 133 | 67 | 349 |
| annals: succession_crisis | 57 | 25 | 89 | 57 | 26.1 | 25 | 89 |
| annals: sundered | 5 | 3 | 1 | 3 | 1.63 | 1 | 5 |
| annals: taken | 93 | 23 | 129 | 81.7 | 44 | 23 | 129 |
| annals: tribute | 54 | 11 | 95 | 53.3 | 34.3 | 11 | 95 |
| annals: war | 98 | 26 | 144 | 89.3 | 48.6 | 26 | 144 |
| bench: rank-size exponent | 1.05 | 1.12 | 1.07 | 1.08 | 0.0298 | 1.05 | 1.12 |
| bench: urban share (towns of 5000+) | 0.0627 | 0.0154 | 0.128 | 0.0686 | 0.046 | 0.0154 | 0.128 |
| bench: largest town share of town people | 0.204 | 0.167 | 0.165 | 0.179 | 0.0178 | 0.165 | 0.204 |
| bench: primacy (largest / second town of a realm) | 1.91 | 2.9 | 2.23 | 2.35 | 0.412 | 1.91 | 2.9 |
| bench: realms ended | 70 | 6 | 33 | 36.3 | 26.2 | 6 | 70 |
| bench: realm lifetime median (years) | 67.5 | 100 | 205 | 124 | 58.7 | 67.5 | 205 |
| bench: realm lifetime mean (years) | 175 | 288 | 353 | 272 | 73.6 | 175 | 353 |
| bench: realm lifetime quartiles (years) | 30-221 | 31-472 | 90-490 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.571 | 0.5 | 0.273 | 0.448 | 0.127 | 0.273 | 0.571 |
| bench: realm-centuries | 231 | 69.5 | 321 | 207 | 104 | 69.5 | 321 |
| bench: wars per realm-century | 0.848 | 0.748 | 0.898 | 0.831 | 0.0625 | 0.748 | 0.898 |
| bench: famines per century (world) | 10.1 | 1.25 | 4.8 | 5.38 | 3.64 | 1.25 | 10.1 |
| bench: famines per realm-century | 1.75 | 0.719 | 0.599 | 1.02 | 0.516 | 0.599 | 1.75 |
| bench: worst plague deaths (share) | 0.521 | 0.309 | 0.365 | 0.398 | 0.0898 | 0.309 | 0.521 |
| bench: technologies spread to half the places | 102 | 60 | 99 | 87 | 19.1 | 60 | 102 |
| bench: tech spread lag median (years) | 865 | 515 | 1.06e+03 | 813 | 225 | 515 | 1.06e+03 |
| bench: technologies spread to half the towns (1000+) | 112 | 76 | 105 | 97.7 | 15.6 | 76 | 112 |
| bench: tech spread lag median, towns of 1000+ (years) | 480 | 325 | 310 | 372 | 76.8 | 310 | 480 |
| bench: spread lag smelting (years) | 760 | 580 | 640 | 660 | 74.8 | 580 | 760 |
| bench: spread lag bronze-working (years) | 830 | 570 | 490 | 630 | 145 | 490 | 830 |
| bench: spread lag iron-working (years) | 730 | - | 1080 | 905 | 175 | 730 | 1080 |
| bench: spread lag steelmaking (years) | 620 | - | 1190 | 905 | 285 | 620 | 1190 |
| bench: spread lag papermaking (years) | 1130 | 670 | 230 | 677 | 367 | 230 | 1130 |
| bench: spread lag minting (years) | 1090 | 420 | 600 | 703 | 283 | 420 | 1090 |
| bench: spread lag shipbuilding (years) | 990 | 20 | 310 | 440 | 407 | 20 | 990 |
| cards | 700 | 161 | 972 | 611 | 337 | 161 | 972 |
| cards: ruler | 136 | 35 | 183 | 118 | 61.7 | 35 | 183 |
| cards: rare or better | 191 | 34 | 163 | 129 | 68.4 | 34 | 191 |
| bonds | 8251 | 226 | 3371 | 3.95e+03 | 3.3e+03 | 226 | 8251 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 1.05 | 1.12 | 1.07 | 1.08 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 1.91 | 2.9 | 2.23 | 2.35 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0627 | 0.0154 | 0.128 | 0.0686 | within | 2/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 67.5 | 100 | 205 | 124 | within | 2/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.571 | 0.5 | 0.273 | 0.448 | within | 3/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0.848 | 0.748 | 0.898 | 0.831 | below | 0/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 865 | 515 | 1.06e+03 | 813 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 480 | 325 | 310 | 372 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.521 | 0.309 | 0.365 | 0.398 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 1.75 | 0.719 | 0.599 | 1.02 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## tilted: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 140 | 93.2 | 86.3 | 107 | 23.9 | 86.3 | 140 |
| languages | 439 | 266 | 161 | 289 | 115 | 161 | 439 |
| places | 1657 | 1216 | 1052 | 1.31e+03 | 255 | 1052 | 1657 |
| size gini | 0.805 | 0.793 | 0.842 | 0.813 | 0.0209 | 0.793 | 0.842 |
| top 10% share | 0.73 | 0.713 | 0.79 | 0.744 | 0.0328 | 0.713 | 0.79 |
| realms standing | 43 | 34 | 33 | 36.7 | 4.5 | 33 | 43 |
| realms ever | 76 | 62 | 67 | 68.3 | 5.79 | 62 | 76 |
| wars | 294 | 257 | 347 | 299 | 36.9 | 257 | 347 |
| realms ever: human | 73 | 60 | 60 | 64.3 | 6.13 | 60 | 73 |
| realms ever: highland | 3 | 2 | 6 | 3.67 | 1.7 | 2 | 6 |
| realms ever: forest | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| wars: stronger | 218 | 197 | 242 | 219 | 18.4 | 197 | 242 |
| wars: other faith | 181 | 129 | 189 | 166 | 26.6 | 129 | 189 |
| wars: lost lands | 76 | 74 | 84 | 78 | 4.32 | 74 | 84 |
| wars: rich neighbour | 14 | 5 | 9 | 9.33 | 3.68 | 5 | 14 |
| wars: covets | 50 | 27 | 28 | 35 | 10.6 | 27 | 50 |
| wars: better arms | 121 | 105 | 138 | 121 | 13.5 | 105 | 138 |
| wars: feud | 7 | 9 | 3 | 6.33 | 2.49 | 3 | 9 |
| realms: regime tribal | 3 | 0 | 4 | 2.33 | 1.7 | 0 | 4 |
| realms: regime feudal | 4 | 8 | 8 | 6.67 | 1.89 | 4 | 8 |
| realms: regime oligarchy | 1 | 1 | 1 | 1 | 0 | 1 | 1 |
| realms: regime merchant | 5 | 4 | 1 | 3.33 | 1.7 | 1 | 5 |
| realms: regime republic | 20 | 15 | 13 | 16 | 2.94 | 13 | 20 |
| realms: regime commune | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime dictatorship | 10 | 6 | 6 | 7.33 | 1.89 | 6 | 10 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 20 | 20 | 14 | 18 | 2.83 | 14 | 20 |
| realms: stance expansionist | 2 | 1 | 1 | 1.33 | 0.471 | 1 | 2 |
| realms: stance isolationist | 11 | 8 | 7 | 8.67 | 1.7 | 7 | 11 |
| realms: stance colonialist | 6 | 2 | 4 | 4 | 1.63 | 2 | 6 |
| realms: stance city_state | 4 | 1 | 4 | 3 | 1.41 | 1 | 4 |
| realms: stance nomadic | 0 | 2 | 3 | 1.67 | 1.25 | 0 | 3 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.89 | 1.86 | 1.79 | 1.85 | 0.0386 | 1.79 | 1.89 |
| regime changes | 179 | 116 | 211 | 169 | 39.5 | 116 | 211 |
| stance changes | 164 | 124 | 164 | 151 | 18.9 | 124 | 164 |
| coups | 13 | 4 | 10 | 9 | 3.74 | 4 | 13 |
| marriages | 67 | 62 | 62 | 63.7 | 2.36 | 62 | 67 |
| bankruptcies | 8 | 8 | 7 | 7.67 | 0.471 | 7 | 8 |
| defections | 19 | 13 | 10 | 14 | 3.74 | 10 | 19 |
| tributes and bribes | 220 | 180 | 265 | 222 | 34.7 | 180 | 265 |
| hirings of swords | 7 | 7 | 8 | 7.33 | 0.471 | 7 | 8 |
| development: wealth, tribal | 0.376 | - | 0.253 | 0.314 | 0.0618 | 0.253 | 0.376 |
| development: technologies, tribal | 76.7 | - | 41.8 | 59.2 | 17.5 | 41.8 | 76.7 |
| development: wealth, feudal | 0.448 | 0.422 | 0.442 | 0.437 | 0.0111 | 0.422 | 0.448 |
| development: technologies, feudal | 96 | 90.9 | 88.8 | 91.9 | 3.04 | 88.8 | 96 |
| development: wealth, oligarchy | 0.553 | 0.405 | 0.616 | 0.525 | 0.0884 | 0.405 | 0.616 |
| development: technologies, oligarchy | 114 | 52 | 115 | 93.7 | 29.5 | 52 | 115 |
| development: wealth, merchant | 0.719 | 0.517 | 0.675 | 0.637 | 0.0867 | 0.517 | 0.719 |
| development: technologies, merchant | 120 | 109 | 120 | 116 | 5.19 | 109 | 120 |
| development: wealth, republic | 0.561 | 0.496 | 0.526 | 0.528 | 0.0266 | 0.496 | 0.561 |
| development: technologies, republic | 118 | 114 | 115 | 116 | 1.5 | 114 | 118 |
| development: wealth, commune | - | - | - | - | - | - | - |
| development: technologies, commune | - | - | - | - | - | - | - |
| development: wealth, dictatorship | 0.48 | 0.479 | 0.53 | 0.496 | 0.024 | 0.479 | 0.53 |
| development: technologies, dictatorship | 114 | 115 | 118 | 116 | 1.91 | 114 | 118 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 22 | 20 | 32 | 24.7 | 5.25 | 20 | 32 |
| realms ever: regime feudal | 29 | 28 | 36 | 31 | 3.56 | 28 | 36 |
| realms ever: regime oligarchy | 11 | 10 | 15 | 12 | 2.16 | 10 | 15 |
| realms ever: regime merchant | 20 | 17 | 18 | 18.3 | 1.25 | 17 | 20 |
| realms ever: regime republic | 38 | 26 | 36 | 33.3 | 5.25 | 26 | 38 |
| realms ever: regime commune | 14 | 7 | 8 | 9.67 | 3.09 | 7 | 14 |
| realms ever: regime dictatorship | 22 | 19 | 21 | 20.7 | 1.25 | 19 | 22 |
| realms ever: regime theocracy | 4 | 4 | 2 | 3.33 | 0.943 | 2 | 4 |
| realms ever: stance neutral | 53 | 40 | 47 | 46.7 | 5.31 | 40 | 53 |
| realms ever: stance expansionist | 37 | 26 | 36 | 33 | 4.97 | 26 | 37 |
| realms ever: stance isolationist | 40 | 30 | 45 | 38.3 | 6.24 | 30 | 45 |
| realms ever: stance colonialist | 12 | 5 | 8 | 8.33 | 2.87 | 5 | 12 |
| realms ever: stance city_state | 24 | 18 | 20 | 20.7 | 2.49 | 18 | 24 |
| realms ever: stance nomadic | 3 | 8 | 7 | 6 | 2.16 | 3 | 8 |
| successions by claim | 20 | 11 | 14 | 15 | 3.74 | 11 | 20 |
| wars: plunder | 14 | 15 | 10 | 13 | 2.16 | 10 | 15 |
| wars: hire | 6 | 2 | 7 | 5 | 2.16 | 2 | 7 |
| wars: raid | 8 | 4 | 0 | 4 | 3.27 | 0 | 8 |
| wars: expansion | 30 | 25 | 36 | 30.3 | 4.5 | 25 | 36 |
| wars: a side hired swords (not a reason) | 6 | 7 | 8 | 7 | 0.816 | 6 | 8 |
| colonial joins | 10 | 1 | 4 | 5 | 3.74 | 1 | 10 |
| plunder carried off at a peace | 7 | 4 | 3 | 4.67 | 1.7 | 3 | 7 |
| wealth sd | 0.136 | 0.132 | 0.138 | 0.136 | 0.00252 | 0.132 | 0.138 |
| wealth gini | 0.144 | 0.143 | 0.145 | 0.144 | 0.000684 | 0.143 | 0.145 |
| places knowing smelting | 1623 | 1207 | 1038 | 1.29e+03 | 246 | 1038 | 1623 |
| first smelting | 1570 | 2210 | 1630 | 1.8e+03 | 289 | 1570 | 2210 |
| places knowing bronze-working | 1605 | 1199 | 1036 | 1.28e+03 | 239 | 1036 | 1605 |
| first bronze-working | 1790 | 2390 | 1860 | 2.01e+03 | 268 | 1790 | 2390 |
| places knowing iron-working | 1561 | 1133 | 982 | 1.23e+03 | 245 | 982 | 1561 |
| first iron-working | 2110 | 2580 | 2140 | 2.28e+03 | 215 | 2110 | 2580 |
| places knowing steelmaking | 1503 | 1037 | 936 | 1.16e+03 | 247 | 936 | 1503 |
| first steelmaking | 2340 | 2820 | 2360 | 2.51e+03 | 222 | 2340 | 2820 |
| places knowing papermaking | 1544 | 1155 | 965 | 1.22e+03 | 241 | 965 | 1544 |
| first papermaking | 1710 | 2010 | 1310 | 1.68e+03 | 287 | 1310 | 2010 |
| places knowing minting | 1590 | 1200 | 1035 | 1.28e+03 | 233 | 1035 | 1590 |
| first minting | 1900 | 2210 | 1830 | 1.98e+03 | 165 | 1830 | 2210 |
| places knowing shipbuilding | 1625 | 1210 | 1044 | 1.29e+03 | 244 | 1044 | 1625 |
| first shipbuilding | 1600 | 1890 | 1480 | 1.66e+03 | 172 | 1480 | 1890 |
| annals: abandoned | 313 | 187 | 208 | 236 | 55.1 | 187 | 313 |
| annals: bankruptcy | 8 | 8 | 7 | 7.67 | 0.471 | 7 | 8 |
| annals: battle | 370 | 338 | 442 | 383 | 43.5 | 338 | 442 |
| annals: capital_moved | 65 | 58 | 73 | 65.3 | 6.13 | 58 | 73 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 19 | 19 | 19 | 19 | 0 | 19 | 19 |
| annals: colony_founded | 27 | 12 | 6 | 15 | 8.83 | 6 | 27 |
| annals: converted | 839 | 312 | 812 | 654 | 242 | 312 | 839 |
| annals: coup | 13 | 4 | 10 | 9 | 3.74 | 4 | 13 |
| annals: crowned | 2597 | 1881 | 2528 | 2.34e+03 | 322 | 1881 | 2597 |
| annals: defection | 19 | 13 | 10 | 14 | 3.74 | 10 | 19 |
| annals: delta_grown | 30 | 30 | 30 | 30 | 0 | 30 | 30 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 2626 | 2036 | 2429 | 2.36e+03 | 245 | 2036 | 2626 |
| annals: earthquake | 89 | 86 | 83 | 86 | 2.45 | 83 | 89 |
| annals: eruption | 73 | 69 | 52 | 64.7 | 9.1 | 52 | 73 |
| annals: faith_died | 301 | 194 | 268 | 254 | 44.7 | 194 | 301 |
| annals: faith_founded | 292 | 209 | 253 | 251 | 33.9 | 209 | 292 |
| annals: faith_split | 44 | 21 | 33 | 32.7 | 9.39 | 21 | 44 |
| annals: famine | 358 | 279 | 337 | 325 | 33.4 | 279 | 358 |
| annals: flood | 212 | 205 | 261 | 226 | 24.9 | 205 | 261 |
| annals: founded | 1769 | 1313 | 1148 | 1.41e+03 | 263 | 1148 | 1769 |
| annals: glacier_advance | 34 | 6 | 14 | 18 | 11.8 | 6 | 34 |
| annals: glacier_retreat | 26 | 9 | 16 | 17 | 6.98 | 9 | 26 |
| annals: heir_named | 730 | 591 | 626 | 649 | 59 | 591 | 730 |
| annals: hired | 7 | 7 | 8 | 7.33 | 0.471 | 7 | 8 |
| annals: institution | 380 | 334 | 417 | 377 | 34 | 334 | 417 |
| annals: joined | 713 | 522 | 480 | 572 | 101 | 480 | 713 |
| annals: marriage | 67 | 62 | 62 | 63.7 | 2.36 | 62 | 67 |
| annals: migration | 11 | 15 | 7 | 11 | 3.27 | 7 | 15 |
| annals: mining | 11 | 5 | 23 | 13 | 7.48 | 5 | 23 |
| annals: named | 1769 | 1313 | 1148 | 1.41e+03 | 263 | 1148 | 1769 |
| annals: peace | 319 | 278 | 375 | 324 | 39.8 | 278 | 375 |
| annals: personal_union | 26 | 20 | 8 | 18 | 7.48 | 8 | 26 |
| annals: plague | 32 | 23 | 31 | 28.7 | 4.03 | 23 | 32 |
| annals: razed | 66 | 46 | 44 | 52 | 9.93 | 44 | 66 |
| annals: realm_fell | 29 | 27 | 33 | 29.7 | 2.49 | 27 | 33 |
| annals: realm_founded | 76 | 62 | 67 | 68.3 | 5.79 | 62 | 76 |
| annals: regime_changed | 179 | 116 | 211 | 169 | 39.5 | 116 | 211 |
| annals: resettled | 201 | 90 | 112 | 134 | 48 | 90 | 201 |
| annals: rising | 374 | 230 | 161 | 255 | 88.7 | 161 | 374 |
| annals: river_moved | 20 | 25 | 29 | 24.7 | 3.68 | 20 | 29 |
| annals: ruler_died | 1587 | 1238 | 1489 | 1.44e+03 | 147 | 1238 | 1587 |
| annals: ruler_left | 935 | 582 | 973 | 830 | 176 | 582 | 973 |
| annals: sacked | 489 | 368 | 342 | 400 | 64.1 | 342 | 489 |
| annals: sea_fell | 1 | - | - | 1 | 0 | 1 | 1 |
| annals: shortage | 13 | 36 | 10 | 19.7 | 11.6 | 10 | 36 |
| annals: stance_changed | 164 | 124 | 164 | 151 | 18.9 | 124 | 164 |
| annals: struck | 3125 | 1855 | 2392 | 2.46e+03 | 521 | 1855 | 3125 |
| annals: subdued | 888 | 668 | 662 | 739 | 105 | 662 | 888 |
| annals: succession_crisis | 196 | 162 | 196 | 185 | 16 | 162 | 196 |
| annals: sundered | 10 | 8 | 1 | 6.33 | 3.86 | 1 | 10 |
| annals: taken | 265 | 232 | 279 | 259 | 19.7 | 232 | 279 |
| annals: tribute | 220 | 180 | 265 | 222 | 34.7 | 180 | 265 |
| annals: war | 294 | 257 | 347 | 299 | 36.9 | 257 | 347 |
| bench: rank-size exponent | 0.903 | 0.942 | 1.14 | 0.996 | 0.106 | 0.903 | 1.14 |
| bench: urban share (towns of 5000+) | 0.0981 | 0.0734 | 0.137 | 0.103 | 0.0264 | 0.0734 | 0.137 |
| bench: largest town share of town people | 0.0441 | 0.166 | 0.0563 | 0.0888 | 0.0548 | 0.0441 | 0.166 |
| bench: primacy (largest / second town of a realm) | 3.5 | 2.66 | 7.08 | 4.41 | 1.92 | 2.66 | 7.08 |
| bench: realms ended | 33 | 28 | 34 | 31.7 | 2.62 | 28 | 34 |
| bench: realm lifetime median (years) | 195 | 158 | 440 | 264 | 125 | 158 | 440 |
| bench: realm lifetime mean (years) | 396 | 292 | 421 | 369 | 56 | 292 | 421 |
| bench: realm lifetime quartiles (years) | 40-420 | 44-361 | 106-638 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.364 | 0.429 | 0.235 | 0.343 | 0.0803 | 0.235 | 0.429 |
| bench: realm-centuries | 490 | 370 | 490 | 450 | 56.4 | 370 | 490 |
| bench: wars per realm-century | 1.2 | 1.39 | 1.42 | 1.34 | 0.0957 | 1.2 | 1.42 |
| bench: famines per century (world) | 8.95 | 6.97 | 8.43 | 8.12 | 0.835 | 6.97 | 8.95 |
| bench: famines per realm-century | 0.731 | 0.754 | 0.688 | 0.724 | 0.0272 | 0.688 | 0.754 |
| bench: worst plague deaths (share) | 0.297 | 0.413 | 0.353 | 0.354 | 0.0474 | 0.297 | 0.413 |
| bench: technologies spread to half the places | 117 | 109 | 117 | 114 | 3.77 | 109 | 117 |
| bench: tech spread lag median (years) | 630 | 810 | 590 | 677 | 95.7 | 590 | 810 |
| bench: technologies spread to half the towns (1000+) | 117 | 113 | 117 | 116 | 1.89 | 113 | 117 |
| bench: tech spread lag median, towns of 1000+ (years) | 480 | 690 | 360 | 510 | 136 | 360 | 690 |
| bench: spread lag smelting (years) | 780 | 690 | 470 | 647 | 130 | 470 | 780 |
| bench: spread lag bronze-working (years) | 810 | 710 | 490 | 670 | 134 | 490 | 810 |
| bench: spread lag iron-working (years) | 790 | 820 | 660 | 757 | 69.4 | 660 | 820 |
| bench: spread lag steelmaking (years) | 860 | 780 | 640 | 760 | 90.9 | 640 | 860 |
| bench: spread lag papermaking (years) | 440 | 590 | 490 | 507 | 62.4 | 440 | 590 |
| bench: spread lag minting (years) | 700 | 890 | 570 | 720 | 131 | 570 | 890 |
| bench: spread lag shipbuilding (years) | 700 | 210 | 570 | 493 | 207 | 210 | 700 |
| cards | 2272 | 1783 | 1736 | 1.93e+03 | 242 | 1736 | 2272 |
| cards: ruler | 426 | 303 | 325 | 351 | 53.6 | 303 | 426 |
| cards: rare or better | 234 | 145 | 157 | 179 | 39.4 | 145 | 234 |
| bonds | 35403 | 11546 | 14911 | 2.06e+04 | 1.05e+04 | 11546 | 35403 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.903 | 0.942 | 1.14 | 0.996 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 3.5 | 2.66 | 7.08 | 4.41 | above | 2/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0981 | 0.0734 | 0.137 | 0.103 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 195 | 158 | 440 | 264 | within | 2/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.364 | 0.429 | 0.235 | 0.343 | within | 2/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.2 | 1.39 | 1.42 | 1.34 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 630 | 810 | 590 | 677 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 480 | 690 | 360 | 510 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.297 | 0.413 | 0.353 | 0.354 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.731 | 0.754 | 0.688 | 0.724 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## large: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 336 | 337 | 347 | 340 | 5.13 | 336 | 347 |
| languages | 559 | 586 | 834 | 660 | 124 | 559 | 834 |
| places | 2703 | 2807 | 2963 | 2.82e+03 | 107 | 2703 | 2963 |
| size gini | 0.831 | 0.78 | 0.837 | 0.816 | 0.0256 | 0.78 | 0.837 |
| top 10% share | 0.758 | 0.689 | 0.782 | 0.743 | 0.0394 | 0.689 | 0.782 |
| realms standing | 62 | 58 | 58 | 59.3 | 1.89 | 58 | 62 |
| realms ever | 165 | 142 | 97 | 135 | 28.2 | 97 | 165 |
| wars | 755 | 815 | 384 | 651 | 191 | 384 | 815 |
| realms ever: human | 148 | 99 | 89 | 112 | 25.8 | 89 | 148 |
| realms ever: highland | 17 | 42 | 6 | 21.7 | 15.1 | 6 | 42 |
| realms ever: forest | 0 | 1 | 2 | 1 | 0.816 | 0 | 2 |
| wars: stronger | 528 | 578 | 288 | 465 | 127 | 288 | 578 |
| wars: other faith | 440 | 463 | 201 | 368 | 118 | 201 | 463 |
| wars: lost lands | 241 | 238 | 105 | 195 | 63.4 | 105 | 241 |
| wars: rich neighbour | 52 | 34 | 23 | 36.3 | 12 | 23 | 52 |
| wars: covets | 158 | 140 | 69 | 122 | 38.4 | 69 | 158 |
| wars: better arms | 308 | 374 | 171 | 284 | 84.5 | 171 | 374 |
| wars: feud | 28 | 24 | 14 | 22 | 5.89 | 14 | 28 |
| realms: regime tribal | 7 | 3 | 4 | 4.67 | 1.7 | 3 | 7 |
| realms: regime feudal | 9 | 3 | 12 | 8 | 3.74 | 3 | 12 |
| realms: regime oligarchy | 2 | 3 | 4 | 3 | 0.816 | 2 | 4 |
| realms: regime merchant | 5 | 5 | 8 | 6 | 1.41 | 5 | 8 |
| realms: regime republic | 21 | 23 | 11 | 18.3 | 5.25 | 11 | 23 |
| realms: regime commune | 3 | 1 | 3 | 2.33 | 0.943 | 1 | 3 |
| realms: regime dictatorship | 15 | 20 | 16 | 17 | 2.16 | 15 | 20 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 37 | 39 | 35 | 37 | 1.63 | 35 | 39 |
| realms: stance expansionist | 0 | 1 | 4 | 1.67 | 1.7 | 0 | 4 |
| realms: stance isolationist | 11 | 6 | 8 | 8.33 | 2.05 | 6 | 11 |
| realms: stance colonialist | 7 | 7 | 3 | 5.67 | 1.89 | 3 | 7 |
| realms: stance city_state | 4 | 3 | 5 | 4 | 0.816 | 3 | 5 |
| realms: stance nomadic | 3 | 2 | 3 | 2.67 | 0.471 | 2 | 3 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.8 | 1.81 | 1.83 | 1.81 | 0.0137 | 1.8 | 1.83 |
| regime changes | 403 | 432 | 256 | 364 | 77 | 256 | 432 |
| stance changes | 304 | 334 | 216 | 285 | 50.1 | 216 | 334 |
| coups | 34 | 24 | 12 | 23.3 | 8.99 | 12 | 34 |
| marriages | 165 | 160 | 91 | 139 | 33.8 | 91 | 165 |
| bankruptcies | 23 | 22 | 10 | 18.3 | 5.91 | 10 | 23 |
| defections | 45 | 30 | 14 | 29.7 | 12.7 | 14 | 45 |
| tributes and bribes | 482 | 567 | 280 | 443 | 120 | 280 | 567 |
| hirings of swords | 19 | 13 | 8 | 13.3 | 4.5 | 8 | 19 |
| development: wealth, tribal | 0.342 | 0.445 | 0.276 | 0.354 | 0.0697 | 0.276 | 0.445 |
| development: technologies, tribal | 47.1 | 67.3 | 55.8 | 56.7 | 8.27 | 47.1 | 67.3 |
| development: wealth, feudal | 0.393 | 0.458 | 0.414 | 0.422 | 0.027 | 0.393 | 0.458 |
| development: technologies, feudal | 72.3 | 74.3 | 81.2 | 76 | 3.82 | 72.3 | 81.2 |
| development: wealth, oligarchy | 0.501 | 0.482 | 0.641 | 0.541 | 0.0711 | 0.482 | 0.641 |
| development: technologies, oligarchy | 113 | 111 | 113 | 112 | 1.05 | 111 | 113 |
| development: wealth, merchant | 0.55 | 0.683 | 0.617 | 0.616 | 0.0545 | 0.55 | 0.683 |
| development: technologies, merchant | 119 | 115 | 112 | 115 | 2.59 | 112 | 119 |
| development: wealth, republic | 0.583 | 0.538 | 0.638 | 0.586 | 0.0409 | 0.538 | 0.638 |
| development: technologies, republic | 118 | 116 | 118 | 117 | 0.978 | 116 | 118 |
| development: wealth, commune | 0.488 | 0.403 | 0.464 | 0.452 | 0.0358 | 0.403 | 0.488 |
| development: technologies, commune | 118 | 82 | 117 | 106 | 16.9 | 82 | 118 |
| development: wealth, dictatorship | 0.533 | 0.496 | 0.504 | 0.511 | 0.0159 | 0.496 | 0.533 |
| development: technologies, dictatorship | 109 | 113 | 108 | 110 | 2.1 | 108 | 113 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 59 | 63 | 30 | 50.7 | 14.7 | 30 | 63 |
| realms ever: regime feudal | 86 | 75 | 45 | 68.7 | 17.3 | 45 | 86 |
| realms ever: regime oligarchy | 32 | 33 | 21 | 28.7 | 5.44 | 21 | 33 |
| realms ever: regime merchant | 50 | 38 | 30 | 39.3 | 8.22 | 30 | 50 |
| realms ever: regime republic | 61 | 63 | 41 | 55 | 9.93 | 41 | 63 |
| realms ever: regime commune | 18 | 22 | 14 | 18 | 3.27 | 14 | 22 |
| realms ever: regime dictatorship | 46 | 53 | 36 | 45 | 6.98 | 36 | 53 |
| realms ever: regime theocracy | 17 | 13 | 6 | 12 | 4.55 | 6 | 17 |
| realms ever: stance neutral | 104 | 101 | 69 | 91.3 | 15.8 | 69 | 104 |
| realms ever: stance expansionist | 65 | 65 | 43 | 57.7 | 10.4 | 43 | 65 |
| realms ever: stance isolationist | 74 | 84 | 53 | 70.3 | 12.9 | 53 | 84 |
| realms ever: stance colonialist | 16 | 18 | 11 | 15 | 2.94 | 11 | 18 |
| realms ever: stance city_state | 47 | 26 | 24 | 32.3 | 10.4 | 24 | 47 |
| realms ever: stance nomadic | 21 | 16 | 9 | 15.3 | 4.92 | 9 | 21 |
| successions by claim | 38 | 35 | 19 | 30.7 | 8.34 | 19 | 38 |
| wars: plunder | 79 | 61 | 25 | 55 | 22.4 | 25 | 79 |
| wars: hire | 13 | 7 | 5 | 8.33 | 3.4 | 5 | 13 |
| wars: raid | 61 | 24 | 37 | 40.7 | 15.3 | 24 | 61 |
| wars: expansion | 121 | 105 | 44 | 90 | 33.2 | 44 | 121 |
| wars: a side hired swords (not a reason) | 19 | 13 | 8 | 13.3 | 4.5 | 8 | 19 |
| colonial joins | 16 | 21 | 21 | 19.3 | 2.36 | 16 | 21 |
| plunder carried off at a peace | 23 | 21 | 10 | 18 | 5.72 | 10 | 23 |
| wealth sd | 0.166 | 0.158 | 0.163 | 0.162 | 0.00312 | 0.158 | 0.166 |
| wealth gini | 0.18 | 0.172 | 0.181 | 0.177 | 0.00405 | 0.172 | 0.181 |
| places knowing smelting | 2535 | 2758 | 2917 | 2.74e+03 | 157 | 2535 | 2917 |
| first smelting | 1450 | 1480 | 1650 | 1.53e+03 | 88.1 | 1450 | 1650 |
| places knowing bronze-working | 2497 | 2737 | 2901 | 2.71e+03 | 166 | 2497 | 2901 |
| first bronze-working | 1530 | 1690 | 1860 | 1.69e+03 | 135 | 1530 | 1860 |
| places knowing iron-working | 2346 | 2659 | 2802 | 2.6e+03 | 190 | 2346 | 2802 |
| first iron-working | 1820 | 1940 | 2090 | 1.95e+03 | 110 | 1820 | 2090 |
| places knowing steelmaking | 2112 | 2519 | 2462 | 2.36e+03 | 180 | 2112 | 2519 |
| first steelmaking | 2240 | 2140 | 2360 | 2.25e+03 | 89.9 | 2140 | 2360 |
| places knowing papermaking | 2302 | 2591 | 2555 | 2.48e+03 | 129 | 2302 | 2591 |
| first papermaking | 1250 | 1340 | 1470 | 1.35e+03 | 90.3 | 1250 | 1470 |
| places knowing minting | 2489 | 2736 | 2869 | 2.7e+03 | 157 | 2489 | 2869 |
| first minting | 1450 | 1650 | 1890 | 1.66e+03 | 180 | 1450 | 1890 |
| places knowing shipbuilding | 2580 | 2753 | 2830 | 2.72e+03 | 105 | 2580 | 2830 |
| first shipbuilding | 1400 | 1320 | 1480 | 1.4e+03 | 65.3 | 1320 | 1480 |
| annals: abandoned | 2215 | 781 | 424 | 1.14e+03 | 774 | 424 | 2215 |
| annals: bankruptcy | 23 | 22 | 10 | 18.3 | 5.91 | 10 | 23 |
| annals: battle | 967 | 1043 | 481 | 830 | 249 | 481 | 1043 |
| annals: capital_moved | 143 | 128 | 86 | 119 | 24.1 | 86 | 143 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 34 | 34 | 35 | 34.3 | 0.471 | 34 | 35 |
| annals: colony_founded | 2 | 30 | 13 | 15 | 11.5 | 2 | 30 |
| annals: converted | 1618 | 1412 | 851 | 1.29e+03 | 324 | 851 | 1618 |
| annals: coup | 34 | 24 | 12 | 23.3 | 8.99 | 12 | 34 |
| annals: crowned | 4511 | 4779 | 3158 | 4.15e+03 | 709 | 3158 | 4779 |
| annals: defection | 45 | 30 | 14 | 29.7 | 12.7 | 14 | 45 |
| annals: delta_grown | 40 | 40 | 40 | 40 | 0 | 40 | 40 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 4549 | 5619 | 3498 | 4.56e+03 | 866 | 3498 | 5619 |
| annals: earthquake | 148 | 147 | 153 | 149 | 2.62 | 147 | 153 |
| annals: eruption | 125 | 123 | 100 | 116 | 11.3 | 100 | 125 |
| annals: faith_died | 693 | 671 | 392 | 585 | 137 | 392 | 693 |
| annals: faith_founded | 668 | 687 | 407 | 587 | 128 | 407 | 687 |
| annals: faith_split | 77 | 84 | 38 | 66.3 | 20.2 | 38 | 84 |
| annals: famine | 770 | 629 | 500 | 633 | 110 | 500 | 770 |
| annals: flood | 373 | 362 | 444 | 393 | 36.3 | 362 | 444 |
| annals: founded | 3499 | 3215 | 3200 | 3.3e+03 | 138 | 3200 | 3499 |
| annals: glacier_advance | 65 | 54 | 54 | 57.7 | 5.19 | 54 | 65 |
| annals: glacier_retreat | 49 | 50 | 55 | 51.3 | 2.62 | 49 | 55 |
| annals: heir_named | 1421 | 1413 | 880 | 1.24e+03 | 253 | 880 | 1421 |
| annals: hired | 19 | 13 | 8 | 13.3 | 4.5 | 8 | 19 |
| annals: institution | 722 | 892 | 541 | 718 | 143 | 541 | 892 |
| annals: joined | 1456 | 1348 | 1153 | 1.32e+03 | 125 | 1153 | 1456 |
| annals: marriage | 165 | 160 | 91 | 139 | 33.8 | 91 | 165 |
| annals: migration | 13 | 18 | 14 | 15 | 2.16 | 13 | 18 |
| annals: mining | 5 | 24 | 5 | 11.3 | 8.96 | 5 | 24 |
| annals: named | 3499 | 3215 | 3200 | 3.3e+03 | 138 | 3200 | 3499 |
| annals: peace | 833 | 877 | 412 | 707 | 210 | 412 | 877 |
| annals: personal_union | 40 | 58 | 26 | 41.3 | 13.1 | 26 | 58 |
| annals: plague | 49 | 28 | 36 | 37.7 | 8.65 | 28 | 49 |
| annals: razed | 143 | 156 | 105 | 135 | 21.6 | 105 | 156 |
| annals: realm_fell | 97 | 80 | 33 | 70 | 27.1 | 33 | 97 |
| annals: realm_founded | 165 | 142 | 97 | 135 | 28.2 | 97 | 165 |
| annals: regime_changed | 403 | 432 | 256 | 364 | 77 | 256 | 432 |
| annals: resettled | 1420 | 374 | 189 | 661 | 542 | 189 | 1420 |
| annals: rising | 460 | 261 | 344 | 355 | 81.6 | 261 | 460 |
| annals: river_moved | 34 | 35 | 39 | 36 | 2.16 | 34 | 39 |
| annals: ruler_died | 3018 | 3061 | 2009 | 2.7e+03 | 486 | 2009 | 3061 |
| annals: ruler_left | 1331 | 1576 | 1054 | 1.32e+03 | 213 | 1054 | 1576 |
| annals: sacked | 952 | 863 | 746 | 854 | 84.4 | 746 | 952 |
| annals: sea_fell | 26 | 46 | 46 | 39.3 | 9.43 | 26 | 46 |
| annals: sea_rose | 15 | 51 | 52 | 39.3 | 17.2 | 15 | 52 |
| annals: shortage | 1 | - | 1 | 1 | 0 | 1 | 1 |
| annals: stance_changed | 304 | 334 | 216 | 285 | 50.1 | 216 | 334 |
| annals: struck | 14679 | 5335 | 2194 | 7.4e+03 | 5.3e+03 | 2194 | 14679 |
| annals: subdued | 1933 | 1785 | 1605 | 1.77e+03 | 134 | 1605 | 1933 |
| annals: succession_crisis | 388 | 407 | 244 | 346 | 72.8 | 244 | 407 |
| annals: sundered | 13 | 16 | 18 | 15.7 | 2.05 | 13 | 18 |
| annals: taken | 605 | 667 | 330 | 534 | 146 | 330 | 667 |
| annals: tribute | 482 | 567 | 280 | 443 | 120 | 280 | 567 |
| annals: war | 755 | 815 | 384 | 651 | 191 | 384 | 815 |
| bench: rank-size exponent | 0.801 | 0.687 | 0.743 | 0.744 | 0.0468 | 0.687 | 0.801 |
| bench: urban share (towns of 5000+) | 0.087 | 0.0478 | 0.0787 | 0.0711 | 0.0169 | 0.0478 | 0.087 |
| bench: largest town share of town people | 0.0483 | 0.0363 | 0.0494 | 0.0447 | 0.00593 | 0.0363 | 0.0494 |
| bench: primacy (largest / second town of a realm) | 2.12 | 2.17 | 3.42 | 2.57 | 0.602 | 2.12 | 3.42 |
| bench: realms ended | 103 | 84 | 39 | 75.3 | 26.8 | 39 | 103 |
| bench: realm lifetime median (years) | 130 | 250 | 120 | 167 | 59.1 | 120 | 250 |
| bench: realm lifetime mean (years) | 287 | 388 | 346 | 340 | 41.5 | 287 | 388 |
| bench: realm lifetime quartiles (years) | 45-375 | 82-499 | 52-528 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.398 | 0.298 | 0.41 | 0.369 | 0.0505 | 0.298 | 0.41 |
| bench: realm-centuries | 921 | 1.02e+03 | 649 | 862 | 155 | 649 | 1.02e+03 |
| bench: wars per realm-century | 1.64 | 1.61 | 1.18 | 1.48 | 0.207 | 1.18 | 1.64 |
| bench: famines per century (world) | 19.2 | 15.7 | 12.5 | 15.8 | 2.76 | 12.5 | 19.2 |
| bench: famines per realm-century | 0.836 | 0.62 | 0.771 | 0.742 | 0.0906 | 0.62 | 0.836 |
| bench: worst plague deaths (share) | 0.365 | 0.41 | 0.341 | 0.372 | 0.0287 | 0.341 | 0.41 |
| bench: technologies spread to half the places | 117 | 117 | 108 | 114 | 4.24 | 108 | 117 |
| bench: tech spread lag median (years) | 860 | 920 | 615 | 798 | 132 | 615 | 920 |
| bench: technologies spread to half the towns (1000+) | 117 | 117 | 117 | 117 | 0 | 117 | 117 |
| bench: tech spread lag median, towns of 1000+ (years) | 490 | 620 | 380 | 497 | 98.1 | 380 | 620 |
| bench: spread lag smelting (years) | 650 | 720 | 350 | 573 | 160 | 350 | 720 |
| bench: spread lag bronze-working (years) | 820 | 810 | 340 | 657 | 224 | 340 | 820 |
| bench: spread lag iron-working (years) | 1030 | 960 | 610 | 867 | 184 | 610 | 1030 |
| bench: spread lag steelmaking (years) | 910 | 1060 | 690 | 887 | 152 | 690 | 1060 |
| bench: spread lag papermaking (years) | 600 | 660 | 480 | 580 | 74.8 | 480 | 660 |
| bench: spread lag minting (years) | 900 | 900 | 360 | 720 | 255 | 360 | 900 |
| bench: spread lag shipbuilding (years) | 550 | 730 | 620 | 633 | 74.1 | 550 | 730 |
| cards | 4114 | 4396 | 3118 | 3.88e+03 | 548 | 3118 | 4396 |
| cards: ruler | 815 | 732 | 527 | 691 | 121 | 527 | 815 |
| cards: rare or better | 426 | 587 | 431 | 481 | 74.7 | 426 | 587 |
| bonds | 80075 | 70334 | 34354 | 6.16e+04 | 1.97e+04 | 34354 | 80075 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.801 | 0.687 | 0.743 | 0.744 | below | 1/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 2.12 | 2.17 | 3.42 | 2.57 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.087 | 0.0478 | 0.0787 | 0.0711 | within | 2/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 130 | 250 | 120 | 167 | within | 3/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.398 | 0.298 | 0.41 | 0.369 | within | 3/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.64 | 1.61 | 1.18 | 1.48 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 860 | 920 | 615 | 798 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 490 | 620 | 380 | 497 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.365 | 0.41 | 0.341 | 0.372 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.836 | 0.62 | 0.771 | 0.742 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## frost: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 2.46 | 2.93 | 3.09 | 2.83 | 0.27 | 2.46 | 3.09 |
| languages | 44 | 69 | 54 | 55.7 | 10.3 | 44 | 69 |
| places | 10 | 12 | 16 | 12.7 | 2.49 | 10 | 16 |
| size gini | 0.354 | 0.503 | 0.498 | 0.451 | 0.0693 | 0.354 | 0.503 |
| top 10% share | 0.205 | 0.303 | 0.282 | 0.263 | 0.042 | 0.205 | 0.303 |
| realms standing | 0 | 1 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms ever | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| wars | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: human | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| realms ever: highland | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: forest | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: stronger | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: other faith | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: lost lands | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: rich neighbour | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: covets | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: better arms | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: feud | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime tribal | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime feudal | 0 | 1 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime oligarchy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime merchant | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime republic | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime commune | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime dictatorship | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 0 | 1 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: stance expansionist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance isolationist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance colonialist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance city_state | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance nomadic | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 0 | 1.71 | 1.66 | 1.12 | 0.793 | 0 | 1.71 |
| regime changes | 0 | 10 | 2 | 4 | 4.32 | 0 | 10 |
| stance changes | 0 | 6 | 2 | 2.67 | 2.49 | 0 | 6 |
| coups | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| marriages | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bankruptcies | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| defections | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| tributes and bribes | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| hirings of swords | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| development: wealth, tribal | - | - | - | - | - | - | - |
| development: technologies, tribal | - | - | - | - | - | - | - |
| development: wealth, feudal | - | 0.555 | 0.535 | 0.545 | 0.01 | 0.535 | 0.555 |
| development: technologies, feudal | - | 79 | 62 | 70.5 | 8.5 | 62 | 79 |
| development: wealth, oligarchy | - | - | - | - | - | - | - |
| development: technologies, oligarchy | - | - | - | - | - | - | - |
| development: wealth, merchant | - | - | - | - | - | - | - |
| development: technologies, merchant | - | - | - | - | - | - | - |
| development: wealth, republic | - | - | - | - | - | - | - |
| development: technologies, republic | - | - | - | - | - | - | - |
| development: wealth, commune | - | - | - | - | - | - | - |
| development: technologies, commune | - | - | - | - | - | - | - |
| development: wealth, dictatorship | - | - | - | - | - | - | - |
| development: technologies, dictatorship | - | - | - | - | - | - | - |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: regime feudal | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| realms ever: regime oligarchy | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms ever: regime merchant | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms ever: regime republic | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: regime commune | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms ever: regime dictatorship | 0 | 2 | 1 | 1 | 0.816 | 0 | 2 |
| realms ever: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance neutral | 1 | 2 | 1 | 1.33 | 0.471 | 1 | 2 |
| realms ever: stance expansionist | 1 | 1 | 1 | 1 | 0 | 1 | 1 |
| realms ever: stance isolationist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance colonialist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance city_state | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance nomadic | 0 | 1 | 1 | 0.667 | 0.471 | 0 | 1 |
| successions by claim | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: plunder | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: hire | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: raid | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: expansion | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: a side hired swords (not a reason) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| colonial joins | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| plunder carried off at a peace | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wealth sd | 0.14 | 0.139 | 0.136 | 0.138 | 0.00178 | 0.136 | 0.14 |
| wealth gini | 0.118 | 0.133 | 0.135 | 0.129 | 0.00757 | 0.118 | 0.135 |
| places knowing smelting | 0 | 12 | 14 | 8.67 | 6.18 | 0 | 14 |
| first smelting | - | 1380 | 2740 | 2.06e+03 | 680 | 1380 | 2740 |
| places knowing bronze-working | 0 | 12 | 8 | 6.67 | 4.99 | 0 | 12 |
| first bronze-working | - | 1850 | 3740 | 2.8e+03 | 945 | 1850 | 3740 |
| places knowing iron-working | 0 | 12 | 0 | 4 | 5.66 | 0 | 12 |
| first iron-working | - | 2230 | - | 2.23e+03 | 0 | 2230 | 2230 |
| places knowing steelmaking | 0 | 12 | 0 | 4 | 5.66 | 0 | 12 |
| first steelmaking | - | 2570 | - | 2.57e+03 | 0 | 2570 | 2570 |
| places knowing papermaking | 0 | 12 | 16 | 9.33 | 6.8 | 0 | 16 |
| first papermaking | 2110 | 1420 | 1940 | 1.82e+03 | 294 | 1420 | 2110 |
| places knowing minting | 0 | 12 | 10 | 7.33 | 5.25 | 0 | 12 |
| first minting | - | 1770 | 3810 | 2.79e+03 | 1.02e+03 | 1770 | 3810 |
| places knowing shipbuilding | 0 | 12 | 16 | 9.33 | 6.8 | 0 | 16 |
| first shipbuilding | - | 3380 | 2980 | 3.18e+03 | 200 | 2980 | 3380 |
| annals: abandoned | 393 | 10 | 4 | 136 | 182 | 4 | 393 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 4 | 4 | 4 | 4 | 0 | 4 | 4 |
| annals: crowned | 5 | 101 | 47 | 51 | 39.3 | 5 | 101 |
| annals: delta_grown | 8 | 8 | 8 | 8 | 0 | 8 | 8 |
| annals: discovery | 26 | 81 | 73 | 60 | 24.3 | 26 | 81 |
| annals: discovery_realm | 4 | 71 | 30 | 35 | 27.6 | 4 | 71 |
| annals: earthquake | 93 | 90 | 84 | 89 | 3.74 | 84 | 93 |
| annals: eruption | 72 | 68 | 52 | 64 | 8.64 | 52 | 72 |
| annals: famine | 95 | 7 | 6 | 36 | 41.7 | 6 | 95 |
| annals: flood | 54 | 54 | 73 | 60.3 | 8.96 | 54 | 73 |
| annals: founded | 49 | 18 | 20 | 29 | 14.2 | 18 | 49 |
| annals: glacier_advance | 65 | 49 | 51 | 55 | 7.12 | 49 | 65 |
| annals: glacier_retreat | 45 | 52 | 51 | 49.3 | 3.09 | 45 | 52 |
| annals: heir_named | 5 | 61 | 29 | 31.7 | 22.9 | 5 | 61 |
| annals: institution | 1 | 9 | 2 | 4 | 3.56 | 1 | 9 |
| annals: joined | 4 | 8 | 9 | 7 | 2.16 | 4 | 9 |
| annals: migration | 10 | 3 | 5 | 6 | 2.94 | 3 | 10 |
| annals: mining | 1 | 2 | 2 | 1.67 | 0.471 | 1 | 2 |
| annals: named | 49 | 18 | 20 | 29 | 14.2 | 18 | 49 |
| annals: realm_fell | 2 | 1 | - | 1.5 | 0.5 | 1 | 2 |
| annals: realm_founded | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| annals: resettled | 354 | 4 | - | 179 | 175 | 4 | 354 |
| annals: river_moved | 9 | 8 | 10 | 9 | 0.816 | 8 | 10 |
| annals: ruler_died | 3 | 85 | 46 | 44.7 | 33.5 | 3 | 85 |
| annals: sacked | 2 | - | 3 | 2.5 | 0.5 | 2 | 3 |
| annals: sea_fell | 32 | 45 | 42 | 39.7 | 5.56 | 32 | 45 |
| annals: sea_rose | 20 | 50 | 51 | 40.3 | 14.4 | 20 | 51 |
| annals: struck | 1870 | 69 | 16 | 652 | 862 | 16 | 1870 |
| annals: subdued | 2 | 1 | 2 | 1.67 | 0.471 | 1 | 2 |
| annals: sundered | 3 | 1 | 2 | 2 | 0.816 | 1 | 3 |
| bench: rank-size exponent | 0.944 | 1.22 | 1.19 | 1.12 | 0.125 | 0.944 | 1.22 |
| bench: urban share (towns of 5000+) | 0 | 0.00671 | 0.00232 | 0.00301 | 0.00278 | 0 | 0.00671 |
| bench: largest town share of town people | 0.205 | 0.303 | 0.282 | 0.263 | 0.042 | 0.205 | 0.303 |
| bench: primacy (largest / second town of a realm) | - | 1.56 | 2.08 | 1.82 | 0.263 | 1.56 | 2.08 |
| bench: realms ended | 2 | 1 | 0 | 1 | 0.816 | 0 | 2 |
| bench: realm lifetime median (years) | 57.5 | 450 | - | 254 | 196 | 57.5 | 450 |
| bench: realm lifetime mean (years) | 57.5 | 450 | - | 254 | 196 | 57.5 | 450 |
| bench: realm lifetime quartiles (years) | - | - | - | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.5 | 0 | - | 0.25 | 0.25 | 0 | 0.5 |
| bench: realm-centuries | 1.1 | 22.6 | 10.6 | 11.4 | 8.8 | 1.1 | 22.6 |
| bench: wars per realm-century | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bench: famines per century (world) | 2.38 | 0.175 | 0.15 | 0.9 | 1.04 | 0.15 | 2.38 |
| bench: famines per realm-century | 82.6 | 0.31 | 0.569 | 27.8 | 38.7 | 0.31 | 82.6 |
| bench: worst plague deaths (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bench: technologies spread to half the places | 12 | 75 | 55 | 47.3 | 26.3 | 12 | 75 |
| bench: tech spread lag median (years) | 20 | 240 | 330 | 197 | 130 | 20 | 330 |
| bench: technologies spread to half the towns (1000+) | 15 | 76 | 60 | 50.3 | 25.8 | 15 | 76 |
| bench: tech spread lag median, towns of 1000+ (years) | 700 | 150 | 170 | 340 | 255 | 150 | 700 |
| cards | 4 | 19 | 16 | 13 | 6.48 | 4 | 19 |
| cards: ruler | 1 | 6 | 4 | 3.67 | 2.05 | 1 | 6 |
| cards: rare or better | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bonds | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.944 | 1.22 | 1.19 | 1.12 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | - | 1.56 | 2.08 | 1.82 | within | 2/2 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0 | 0.00671 | 0.00232 | 0.00301 | below | 0/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 57.5 | 450 | - | 254 | within | 0/2 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.5 | 0 | - | 0.25 | within | 1/2 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0 | 0 | 0 | 0 | below | 0/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 20 | 240 | 330 | 197 | below | 2/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 700 | 150 | 170 | 340 | within | 1/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0 | 0 | 0 | 0 | below | 0/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 82.6 | 0.31 | 0.569 | 27.8 | above | 1/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## boreal: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 89.9 | 59.6 | 77.2 | 75.6 | 12.4 | 59.6 | 89.9 |
| languages | 213 | 228 | 214 | 218 | 6.85 | 213 | 228 |
| places | 1302 | 823 | 1122 | 1.08e+03 | 198 | 823 | 1302 |
| size gini | 0.825 | 0.784 | 0.79 | 0.799 | 0.0181 | 0.784 | 0.825 |
| top 10% share | 0.758 | 0.715 | 0.718 | 0.73 | 0.0196 | 0.715 | 0.758 |
| realms standing | 23 | 17 | 31 | 23.7 | 5.73 | 17 | 31 |
| realms ever | 50 | 23 | 42 | 38.3 | 11.3 | 23 | 50 |
| wars | 169 | 68 | 174 | 137 | 48.8 | 68 | 174 |
| realms ever: human | 50 | 21 | 37 | 36 | 11.9 | 21 | 50 |
| realms ever: highland | 0 | 2 | 5 | 2.33 | 2.05 | 0 | 5 |
| realms ever: forest | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: stronger | 132 | 45 | 103 | 93.3 | 36.2 | 45 | 132 |
| wars: other faith | 73 | 13 | 63 | 49.7 | 26.2 | 13 | 73 |
| wars: lost lands | 49 | 24 | 52 | 41.7 | 12.6 | 24 | 52 |
| wars: rich neighbour | 2 | 2 | 9 | 4.33 | 3.3 | 2 | 9 |
| wars: covets | 18 | 7 | 22 | 15.7 | 6.34 | 7 | 22 |
| wars: better arms | 82 | 30 | 70 | 60.7 | 22.2 | 30 | 82 |
| wars: feud | 7 | 2 | 3 | 4 | 2.16 | 2 | 7 |
| realms: regime tribal | 0 | 0 | 4 | 1.33 | 1.89 | 0 | 4 |
| realms: regime feudal | 1 | 3 | 7 | 3.67 | 2.49 | 1 | 7 |
| realms: regime oligarchy | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime merchant | 1 | 0 | 5 | 2 | 2.16 | 0 | 5 |
| realms: regime republic | 11 | 9 | 7 | 9 | 1.63 | 7 | 11 |
| realms: regime commune | 2 | 0 | 0 | 0.667 | 0.943 | 0 | 2 |
| realms: regime dictatorship | 7 | 5 | 7 | 6.33 | 0.943 | 5 | 7 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 8 | 13 | 17 | 12.7 | 3.68 | 8 | 17 |
| realms: stance expansionist | 0 | 1 | 4 | 1.67 | 1.7 | 0 | 4 |
| realms: stance isolationist | 10 | 2 | 1 | 4.33 | 4.03 | 1 | 10 |
| realms: stance colonialist | 2 | 0 | 1 | 1 | 0.816 | 0 | 2 |
| realms: stance city_state | 2 | 1 | 4 | 2.33 | 1.25 | 1 | 4 |
| realms: stance nomadic | 1 | 0 | 4 | 1.67 | 1.7 | 0 | 4 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.96 | 1.81 | 1.78 | 1.85 | 0.0778 | 1.78 | 1.96 |
| regime changes | 138 | 75 | 80 | 97.7 | 28.6 | 75 | 138 |
| stance changes | 111 | 57 | 85 | 84.3 | 22.1 | 57 | 111 |
| coups | 8 | 3 | 2 | 4.33 | 2.62 | 2 | 8 |
| marriages | 39 | 12 | 42 | 31 | 13.5 | 12 | 42 |
| bankruptcies | 5 | 0 | 12 | 5.67 | 4.92 | 0 | 12 |
| defections | 7 | 2 | 6 | 5 | 2.16 | 2 | 7 |
| tributes and bribes | 115 | 51 | 125 | 97 | 32.8 | 51 | 125 |
| hirings of swords | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| development: wealth, tribal | - | - | 0.229 | 0.229 | 0 | 0.229 | 0.229 |
| development: technologies, tribal | - | - | 24.2 | 24.2 | 0 | 24.2 | 24.2 |
| development: wealth, feudal | 0.486 | 0.38 | 0.416 | 0.427 | 0.0439 | 0.38 | 0.486 |
| development: technologies, feudal | 108 | 70 | 85.9 | 88 | 15.6 | 70 | 108 |
| development: wealth, oligarchy | 0.528 | - | 0.609 | 0.569 | 0.0405 | 0.528 | 0.609 |
| development: technologies, oligarchy | 78 | - | 120 | 99 | 21 | 78 | 120 |
| development: wealth, merchant | 0.596 | - | 0.768 | 0.682 | 0.086 | 0.596 | 0.768 |
| development: technologies, merchant | 116 | - | 117 | 116 | 0.4 | 116 | 117 |
| development: wealth, republic | 0.556 | 0.543 | 0.505 | 0.535 | 0.0216 | 0.505 | 0.556 |
| development: technologies, republic | 116 | 105 | 117 | 112 | 5.43 | 105 | 117 |
| development: wealth, commune | 0.455 | - | - | 0.455 | 0 | 0.455 | 0.455 |
| development: technologies, commune | 118 | - | - | 118 | 0 | 118 | 118 |
| development: wealth, dictatorship | 0.489 | 0.517 | 0.525 | 0.51 | 0.0154 | 0.489 | 0.525 |
| development: technologies, dictatorship | 111 | 115 | 116 | 114 | 2.31 | 111 | 116 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 20 | 8 | 20 | 16 | 5.66 | 8 | 20 |
| realms ever: regime feudal | 25 | 12 | 23 | 20 | 5.72 | 12 | 25 |
| realms ever: regime oligarchy | 9 | 6 | 6 | 7 | 1.41 | 6 | 9 |
| realms ever: regime merchant | 16 | 5 | 10 | 10.3 | 4.5 | 5 | 16 |
| realms ever: regime republic | 29 | 17 | 18 | 21.3 | 5.44 | 17 | 29 |
| realms ever: regime commune | 5 | 5 | 5 | 5 | 0 | 5 | 5 |
| realms ever: regime dictatorship | 23 | 8 | 14 | 15 | 6.16 | 8 | 23 |
| realms ever: regime theocracy | 4 | 1 | 1 | 2 | 1.41 | 1 | 4 |
| realms ever: stance neutral | 34 | 16 | 28 | 26 | 7.48 | 16 | 34 |
| realms ever: stance expansionist | 25 | 14 | 25 | 21.3 | 5.19 | 14 | 25 |
| realms ever: stance isolationist | 26 | 10 | 13 | 16.3 | 6.94 | 10 | 26 |
| realms ever: stance colonialist | 4 | 3 | 2 | 3 | 0.816 | 2 | 4 |
| realms ever: stance city_state | 10 | 8 | 11 | 9.67 | 1.25 | 8 | 11 |
| realms ever: stance nomadic | 4 | 1 | 4 | 3 | 1.41 | 1 | 4 |
| successions by claim | 7 | 5 | 6 | 6 | 0.816 | 5 | 7 |
| wars: plunder | 5 | 2 | 17 | 8 | 6.48 | 2 | 17 |
| wars: hire | 1 | 1 | 1 | 1 | 0 | 1 | 1 |
| wars: raid | 0 | 0 | 8 | 2.67 | 3.77 | 0 | 8 |
| wars: expansion | 18 | 4 | 15 | 12.3 | 6.02 | 4 | 18 |
| wars: a side hired swords (not a reason) | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| colonial joins | 7 | 16 | 4 | 9 | 5.1 | 4 | 16 |
| plunder carried off at a peace | 3 | 2 | 5 | 3.33 | 1.25 | 2 | 5 |
| wealth sd | 0.145 | 0.135 | 0.146 | 0.142 | 0.00487 | 0.135 | 0.146 |
| wealth gini | 0.159 | 0.147 | 0.161 | 0.156 | 0.00606 | 0.147 | 0.161 |
| places knowing smelting | 1255 | 817 | 1105 | 1.06e+03 | 182 | 817 | 1255 |
| first smelting | 1830 | 1500 | 1970 | 1.77e+03 | 197 | 1500 | 1970 |
| places knowing bronze-working | 1233 | 787 | 1039 | 1.02e+03 | 183 | 787 | 1233 |
| first bronze-working | 2280 | 1610 | 2080 | 1.99e+03 | 281 | 1610 | 2280 |
| places knowing iron-working | 1174 | 740 | 932 | 949 | 178 | 740 | 1174 |
| first iron-working | 2530 | 1970 | 2350 | 2.28e+03 | 233 | 1970 | 2530 |
| places knowing steelmaking | 1040 | 701 | 826 | 856 | 140 | 701 | 1040 |
| first steelmaking | 2680 | 2200 | 2790 | 2.56e+03 | 256 | 2200 | 2790 |
| places knowing papermaking | 1159 | 734 | 1028 | 974 | 178 | 734 | 1159 |
| first papermaking | 1990 | 1660 | 1570 | 1.74e+03 | 181 | 1570 | 1990 |
| places knowing minting | 1240 | 793 | 1006 | 1.01e+03 | 183 | 793 | 1240 |
| first minting | 2250 | 1650 | 2110 | 2e+03 | 256 | 1650 | 2250 |
| places knowing shipbuilding | 1263 | 813 | 1106 | 1.06e+03 | 186 | 813 | 1263 |
| first shipbuilding | 2190 | 1540 | 1510 | 1.75e+03 | 314 | 1510 | 2190 |
| annals: abandoned | 518 | 61 | 140 | 240 | 199 | 61 | 518 |
| annals: bankruptcy | 5 | - | 12 | 8.5 | 3.5 | 5 | 12 |
| annals: battle | 214 | 88 | 225 | 176 | 62.2 | 88 | 225 |
| annals: capital_moved | 37 | 9 | 50 | 32 | 17.1 | 9 | 50 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 13 | 12 | 12 | 12.3 | 0.471 | 12 | 13 |
| annals: colony_founded | 12 | 11 | 6 | 9.67 | 2.62 | 6 | 12 |
| annals: converted | 328 | 74 | 205 | 202 | 104 | 74 | 328 |
| annals: coup | 8 | 3 | 2 | 4.33 | 2.62 | 2 | 8 |
| annals: crowned | 1562 | 835 | 1343 | 1.25e+03 | 305 | 835 | 1562 |
| annals: defection | 7 | 2 | 6 | 5 | 2.16 | 2 | 7 |
| annals: delta_grown | 28 | 26 | 27 | 27 | 0.816 | 26 | 28 |
| annals: discovery | 120 | 120 | 119 | 120 | 0.471 | 119 | 120 |
| annals: discovery_realm | 2174 | 926 | 1767 | 1.62e+03 | 520 | 926 | 2174 |
| annals: earthquake | 58 | 53 | 54 | 55 | 2.16 | 53 | 58 |
| annals: eruption | 65 | 57 | 44 | 55.3 | 8.65 | 44 | 65 |
| annals: faith_died | 129 | 55 | 96 | 93.3 | 30.3 | 55 | 129 |
| annals: faith_founded | 135 | 62 | 105 | 101 | 30 | 62 | 135 |
| annals: faith_split | 20 | 10 | 10 | 13.3 | 4.71 | 10 | 20 |
| annals: famine | 303 | 152 | 213 | 223 | 62 | 152 | 303 |
| annals: flood | 142 | 132 | 177 | 150 | 19.3 | 132 | 177 |
| annals: founded | 1458 | 850 | 1196 | 1.17e+03 | 249 | 850 | 1458 |
| annals: glacier_advance | 60 | 47 | 48 | 51.7 | 5.91 | 47 | 60 |
| annals: glacier_retreat | 44 | 49 | 51 | 48 | 2.94 | 44 | 51 |
| annals: heir_named | 547 | 252 | 618 | 472 | 158 | 252 | 618 |
| annals: hired | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| annals: institution | 319 | 148 | 257 | 241 | 70.7 | 148 | 319 |
| annals: joined | 565 | 296 | 456 | 439 | 110 | 296 | 565 |
| annals: marriage | 39 | 12 | 42 | 31 | 13.5 | 12 | 42 |
| annals: migration | 11 | 14 | 9 | 11.3 | 2.05 | 9 | 14 |
| annals: mining | 3 | 6 | 16 | 8.33 | 5.56 | 3 | 16 |
| annals: named | 1458 | 850 | 1196 | 1.17e+03 | 249 | 850 | 1458 |
| annals: peace | 187 | 73 | 182 | 147 | 52.6 | 73 | 187 |
| annals: personal_union | 22 | 8 | 16 | 15.3 | 5.73 | 8 | 22 |
| annals: plague | 16 | 14 | 18 | 16 | 1.63 | 14 | 18 |
| annals: razed | 48 | 19 | 41 | 36 | 12.4 | 19 | 48 |
| annals: realm_fell | 23 | 5 | 10 | 12.7 | 7.59 | 5 | 23 |
| annals: realm_founded | 50 | 23 | 42 | 38.3 | 11.3 | 23 | 50 |
| annals: regime_changed | 138 | 75 | 80 | 97.7 | 28.6 | 75 | 138 |
| annals: resettled | 362 | 34 | 66 | 154 | 148 | 34 | 362 |
| annals: rising | 157 | 25 | 123 | 102 | 56 | 25 | 157 |
| annals: river_moved | 13 | 14 | 24 | 17 | 4.97 | 13 | 24 |
| annals: ruler_died | 1123 | 538 | 1051 | 904 | 260 | 538 | 1123 |
| annals: ruler_left | 391 | 275 | 251 | 306 | 61.1 | 251 | 391 |
| annals: sacked | 310 | 145 | 233 | 229 | 67.4 | 145 | 310 |
| annals: sea_fell | 32 | 47 | 46 | 41.7 | 6.85 | 32 | 47 |
| annals: sea_rose | 20 | 54 | 53 | 42.3 | 15.8 | 20 | 54 |
| annals: stance_changed | 111 | 57 | 85 | 84.3 | 22.1 | 57 | 111 |
| annals: struck | 2324 | 154 | 651 | 1.04e+03 | 928 | 154 | 2324 |
| annals: subdued | 737 | 363 | 549 | 550 | 153 | 363 | 737 |
| annals: succession_crisis | 143 | 66 | 117 | 109 | 32 | 66 | 143 |
| annals: sundered | 5 | 2 | 3 | 3.33 | 1.25 | 2 | 5 |
| annals: taken | 154 | 57 | 132 | 114 | 41.5 | 57 | 154 |
| annals: tribute | 115 | 51 | 125 | 97 | 32.8 | 51 | 125 |
| annals: war | 169 | 68 | 174 | 137 | 48.8 | 68 | 174 |
| bench: rank-size exponent | 1.04 | 1.02 | 0.942 | 0.999 | 0.0411 | 0.942 | 1.04 |
| bench: urban share (towns of 5000+) | 0.101 | 0.0562 | 0.069 | 0.0754 | 0.019 | 0.0562 | 0.101 |
| bench: largest town share of town people | 0.0723 | 0.0498 | 0.0661 | 0.0627 | 0.00949 | 0.0498 | 0.0723 |
| bench: primacy (largest / second town of a realm) | 3.01 | 2.24 | 3.52 | 2.92 | 0.525 | 2.24 | 3.52 |
| bench: realms ended | 27 | 6 | 11 | 14.7 | 8.96 | 6 | 27 |
| bench: realm lifetime median (years) | 335 | 110 | 60 | 168 | 120 | 60 | 335 |
| bench: realm lifetime mean (years) | 362 | 272 | 281 | 305 | 40.5 | 272 | 362 |
| bench: realm lifetime quartiles (years) | 80-480 | 75-198 | 30-215 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.296 | 0.5 | 0.545 | 0.447 | 0.108 | 0.296 | 0.545 |
| bench: realm-centuries | 316 | 169 | 282 | 256 | 62.7 | 169 | 316 |
| bench: wars per realm-century | 1.07 | 0.804 | 1.24 | 1.04 | 0.178 | 0.804 | 1.24 |
| bench: famines per century (world) | 7.58 | 3.8 | 5.33 | 5.57 | 1.55 | 3.8 | 7.58 |
| bench: famines per realm-century | 0.959 | 0.899 | 0.756 | 0.871 | 0.0851 | 0.756 | 0.959 |
| bench: worst plague deaths (share) | 0.328 | 0.131 | 0.29 | 0.25 | 0.0854 | 0.131 | 0.328 |
| bench: technologies spread to half the places | 115 | 105 | 105 | 108 | 4.71 | 105 | 115 |
| bench: tech spread lag median (years) | 690 | 370 | 770 | 610 | 173 | 370 | 770 |
| bench: technologies spread to half the towns (1000+) | 115 | 111 | 112 | 113 | 1.7 | 111 | 115 |
| bench: tech spread lag median, towns of 1000+ (years) | 520 | 270 | 550 | 447 | 126 | 270 | 550 |
| bench: spread lag smelting (years) | 870 | 500 | 380 | 583 | 209 | 380 | 870 |
| bench: spread lag bronze-working (years) | 620 | 690 | 870 | 727 | 105 | 620 | 870 |
| bench: spread lag iron-working (years) | 720 | 580 | 1050 | 783 | 197 | 580 | 1050 |
| bench: spread lag steelmaking (years) | 820 | 1400 | 860 | 1.03e+03 | 264 | 820 | 1400 |
| bench: spread lag papermaking (years) | 760 | 240 | 330 | 443 | 227 | 240 | 760 |
| bench: spread lag minting (years) | 700 | 650 | 940 | 763 | 127 | 650 | 940 |
| bench: spread lag shipbuilding (years) | 510 | 410 | 840 | 587 | 184 | 410 | 840 |
| cards | 1554 | 641 | 1093 | 1.1e+03 | 373 | 641 | 1554 |
| cards: ruler | 279 | 131 | 209 | 206 | 60.5 | 131 | 279 |
| cards: rare or better | 147 | 51 | 100 | 99.3 | 39.2 | 51 | 147 |
| bonds | 9053 | 1933 | 3558 | 4.85e+03 | 3.05e+03 | 1933 | 9053 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 1.04 | 1.02 | 0.942 | 0.999 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 3.01 | 2.24 | 3.52 | 2.92 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.101 | 0.0562 | 0.069 | 0.0754 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 335 | 110 | 60 | 168 | within | 1/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.296 | 0.5 | 0.545 | 0.447 | within | 3/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.07 | 0.804 | 1.24 | 1.04 | within | 2/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 690 | 370 | 770 | 610 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 520 | 270 | 550 | 447 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.328 | 0.131 | 0.29 | 0.25 | below | 2/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.959 | 0.899 | 0.756 | 0.871 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## hothouse: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 85.8 | 91.8 | 111 | 96.3 | 10.9 | 85.8 | 111 |
| languages | 107 | 93 | 218 | 139 | 55.9 | 93 | 218 |
| places | 1393 | 1512 | 1739 | 1.55e+03 | 144 | 1393 | 1739 |
| size gini | 0.778 | 0.757 | 0.819 | 0.785 | 0.026 | 0.757 | 0.819 |
| top 10% share | 0.697 | 0.67 | 0.75 | 0.706 | 0.0331 | 0.67 | 0.75 |
| realms standing | 32 | 36 | 36 | 34.7 | 1.89 | 32 | 36 |
| realms ever | 54 | 54 | 84 | 64 | 14.1 | 54 | 84 |
| wars | 230 | 197 | 473 | 300 | 123 | 197 | 473 |
| realms ever: human | 49 | 51 | 63 | 54.3 | 6.18 | 49 | 63 |
| realms ever: highland | 5 | 0 | 20 | 8.33 | 8.5 | 0 | 20 |
| realms ever: forest | 0 | 3 | 1 | 1.33 | 1.25 | 0 | 3 |
| wars: stronger | 159 | 144 | 341 | 215 | 89.5 | 144 | 341 |
| wars: other faith | 130 | 98 | 295 | 174 | 86.3 | 98 | 295 |
| wars: lost lands | 79 | 58 | 166 | 101 | 46.8 | 58 | 166 |
| wars: rich neighbour | 15 | 12 | 23 | 16.7 | 4.64 | 12 | 23 |
| wars: covets | 62 | 30 | 115 | 69 | 35.1 | 30 | 115 |
| wars: better arms | 59 | 73 | 142 | 91.3 | 36.3 | 59 | 142 |
| wars: feud | 3 | 6 | 12 | 7 | 3.74 | 3 | 12 |
| realms: regime tribal | 2 | 0 | 2 | 1.33 | 0.943 | 0 | 2 |
| realms: regime feudal | 4 | 2 | 2 | 2.67 | 0.943 | 2 | 4 |
| realms: regime oligarchy | 0 | 2 | 1 | 1 | 0.816 | 0 | 2 |
| realms: regime merchant | 3 | 5 | 2 | 3.33 | 1.25 | 2 | 5 |
| realms: regime republic | 16 | 17 | 20 | 17.7 | 1.7 | 16 | 20 |
| realms: regime commune | 3 | 1 | 3 | 2.33 | 0.943 | 1 | 3 |
| realms: regime dictatorship | 4 | 9 | 6 | 6.33 | 2.05 | 4 | 9 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 13 | 23 | 18 | 18 | 4.08 | 13 | 23 |
| realms: stance expansionist | 2 | 1 | 0 | 1 | 0.816 | 0 | 2 |
| realms: stance isolationist | 10 | 8 | 8 | 8.67 | 0.943 | 8 | 10 |
| realms: stance colonialist | 5 | 3 | 5 | 4.33 | 0.943 | 3 | 5 |
| realms: stance city_state | 2 | 1 | 4 | 2.33 | 1.25 | 1 | 4 |
| realms: stance nomadic | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.85 | 1.93 | 1.84 | 1.87 | 0.0386 | 1.84 | 1.93 |
| regime changes | 156 | 139 | 237 | 177 | 42.8 | 139 | 237 |
| stance changes | 133 | 139 | 175 | 149 | 18.5 | 133 | 175 |
| coups | 5 | 9 | 13 | 9 | 3.27 | 5 | 13 |
| marriages | 43 | 36 | 113 | 64 | 34.8 | 36 | 113 |
| bankruptcies | 3 | 2 | 10 | 5 | 3.56 | 2 | 10 |
| defections | 7 | 7 | 21 | 11.7 | 6.6 | 7 | 21 |
| tributes and bribes | 165 | 151 | 347 | 221 | 89.3 | 151 | 347 |
| hirings of swords | 6 | 3 | 4 | 4.33 | 1.25 | 3 | 6 |
| development: wealth, tribal | 0.322 | - | 0.241 | 0.281 | 0.04 | 0.241 | 0.322 |
| development: technologies, tribal | 52.5 | - | 53.5 | 53 | 0.5 | 52.5 | 53.5 |
| development: wealth, feudal | 0.277 | 0.479 | 0.419 | 0.392 | 0.0845 | 0.277 | 0.479 |
| development: technologies, feudal | 53.5 | 96.5 | 85 | 78.3 | 18.2 | 53.5 | 96.5 |
| development: wealth, oligarchy | - | 0.477 | 0.531 | 0.504 | 0.027 | 0.477 | 0.531 |
| development: technologies, oligarchy | - | 117 | 120 | 118 | 1.5 | 117 | 120 |
| development: wealth, merchant | 0.703 | 0.593 | 0.705 | 0.667 | 0.0522 | 0.593 | 0.705 |
| development: technologies, merchant | 106 | 117 | 122 | 115 | 6.85 | 106 | 122 |
| development: wealth, republic | 0.536 | 0.488 | 0.548 | 0.524 | 0.0257 | 0.488 | 0.548 |
| development: technologies, republic | 117 | 114 | 118 | 116 | 1.45 | 114 | 118 |
| development: wealth, commune | 0.469 | 0.381 | 0.486 | 0.445 | 0.046 | 0.381 | 0.486 |
| development: technologies, commune | 110 | 116 | 115 | 114 | 2.47 | 110 | 116 |
| development: wealth, dictatorship | 0.451 | 0.526 | 0.501 | 0.492 | 0.0313 | 0.451 | 0.526 |
| development: technologies, dictatorship | 95.8 | 118 | 118 | 111 | 10.5 | 95.8 | 118 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 21 | 11 | 25 | 19 | 5.89 | 11 | 25 |
| realms ever: regime feudal | 27 | 24 | 33 | 28 | 3.74 | 24 | 33 |
| realms ever: regime oligarchy | 6 | 13 | 14 | 11 | 3.56 | 6 | 14 |
| realms ever: regime merchant | 14 | 17 | 34 | 21.7 | 8.81 | 14 | 34 |
| realms ever: regime republic | 26 | 27 | 47 | 33.3 | 9.67 | 26 | 47 |
| realms ever: regime commune | 9 | 12 | 13 | 11.3 | 1.7 | 9 | 13 |
| realms ever: regime dictatorship | 19 | 21 | 24 | 21.3 | 2.05 | 19 | 24 |
| realms ever: regime theocracy | 5 | 3 | 7 | 5 | 1.63 | 3 | 7 |
| realms ever: stance neutral | 39 | 39 | 51 | 43 | 5.66 | 39 | 51 |
| realms ever: stance expansionist | 28 | 25 | 36 | 29.7 | 4.64 | 25 | 36 |
| realms ever: stance isolationist | 34 | 28 | 40 | 34 | 4.9 | 28 | 40 |
| realms ever: stance colonialist | 9 | 8 | 16 | 11 | 3.56 | 8 | 16 |
| realms ever: stance city_state | 17 | 14 | 26 | 19 | 5.1 | 14 | 26 |
| realms ever: stance nomadic | 0 | 1 | 1 | 0.667 | 0.471 | 0 | 1 |
| successions by claim | 9 | 6 | 24 | 13 | 7.87 | 6 | 24 |
| wars: plunder | 18 | 7 | 25 | 16.7 | 7.41 | 7 | 25 |
| wars: hire | 1 | 3 | 3 | 2.33 | 0.943 | 1 | 3 |
| wars: raid | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: expansion | 19 | 24 | 36 | 26.3 | 7.13 | 19 | 36 |
| wars: a side hired swords (not a reason) | 6 | 3 | 4 | 4.33 | 1.25 | 3 | 6 |
| colonial joins | 11 | 11 | 22 | 14.7 | 5.19 | 11 | 22 |
| plunder carried off at a peace | 5 | 5 | 6 | 5.33 | 0.471 | 5 | 6 |
| wealth sd | 0.153 | 0.139 | 0.151 | 0.147 | 0.00615 | 0.139 | 0.153 |
| wealth gini | 0.162 | 0.148 | 0.158 | 0.156 | 0.00606 | 0.148 | 0.162 |
| places knowing smelting | 1319 | 1502 | 1710 | 1.51e+03 | 160 | 1319 | 1710 |
| first smelting | 1470 | 1770 | 1360 | 1.53e+03 | 173 | 1360 | 1770 |
| places knowing bronze-working | 1249 | 1495 | 1673 | 1.47e+03 | 174 | 1249 | 1673 |
| first bronze-working | 1730 | 1940 | 1800 | 1.82e+03 | 87.3 | 1730 | 1940 |
| places knowing iron-working | 1195 | 1479 | 1620 | 1.43e+03 | 177 | 1195 | 1620 |
| first iron-working | 1910 | 2270 | 2040 | 2.07e+03 | 149 | 1910 | 2270 |
| places knowing steelmaking | 1159 | 1419 | 1574 | 1.38e+03 | 171 | 1159 | 1574 |
| first steelmaking | 2230 | 2570 | 2360 | 2.39e+03 | 140 | 2230 | 2570 |
| places knowing papermaking | 1273 | 1423 | 1624 | 1.44e+03 | 144 | 1273 | 1624 |
| first papermaking | 870 | 1710 | 1310 | 1.3e+03 | 343 | 870 | 1710 |
| places knowing minting | 1245 | 1497 | 1704 | 1.48e+03 | 188 | 1245 | 1704 |
| first minting | 1690 | 1940 | 1730 | 1.79e+03 | 110 | 1690 | 1940 |
| places knowing shipbuilding | 1344 | 1502 | 1724 | 1.52e+03 | 156 | 1344 | 1724 |
| first shipbuilding | 1050 | 1540 | 1380 | 1.32e+03 | 204 | 1050 | 1540 |
| annals: abandoned | 261 | 209 | 252 | 241 | 22.7 | 209 | 261 |
| annals: bankruptcy | 3 | 2 | 10 | 5 | 3.56 | 2 | 10 |
| annals: battle | 293 | 248 | 585 | 375 | 149 | 248 | 585 |
| annals: capital_moved | 37 | 39 | 51 | 42.3 | 6.18 | 37 | 51 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 18 | 18 | 18 | 18 | 0 | 18 | 18 |
| annals: colony_founded | 9 | 4 | 33 | 15.3 | 12.7 | 4 | 33 |
| annals: converted | 557 | 319 | 1103 | 660 | 328 | 319 | 1103 |
| annals: coup | 5 | 9 | 13 | 9 | 3.27 | 5 | 13 |
| annals: crowned | 1928 | 1737 | 3016 | 2.23e+03 | 563 | 1737 | 3016 |
| annals: defection | 7 | 7 | 21 | 11.7 | 6.6 | 7 | 21 |
| annals: delta_grown | 40 | 40 | 40 | 40 | 0 | 40 | 40 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 1643 | 1901 | 2669 | 2.07e+03 | 436 | 1643 | 2669 |
| annals: earthquake | 89 | 85 | 81 | 85 | 3.27 | 81 | 89 |
| annals: eruption | 72 | 68 | 52 | 64 | 8.64 | 52 | 72 |
| annals: faith_died | 301 | 199 | 329 | 276 | 55.9 | 199 | 329 |
| annals: faith_founded | 303 | 228 | 317 | 283 | 39.1 | 228 | 317 |
| annals: faith_split | 25 | 20 | 51 | 32 | 13.6 | 20 | 51 |
| annals: famine | 280 | 275 | 373 | 309 | 45.1 | 275 | 373 |
| annals: flood | 328 | 318 | 405 | 350 | 38.9 | 318 | 405 |
| annals: founded | 1484 | 1620 | 1833 | 1.65e+03 | 144 | 1484 | 1833 |
| annals: glacier_advance | 6 | - | - | 6 | 0 | 6 | 6 |
| annals: glacier_retreat | 7 | - | - | 7 | 0 | 7 | 7 |
| annals: heir_named | 510 | 490 | 704 | 568 | 96.5 | 490 | 704 |
| annals: hired | 6 | 3 | 4 | 4.33 | 1.25 | 3 | 6 |
| annals: institution | 284 | 312 | 452 | 349 | 73.5 | 284 | 452 |
| annals: joined | 632 | 607 | 734 | 658 | 54.9 | 607 | 734 |
| annals: marriage | 43 | 36 | 113 | 64 | 34.8 | 36 | 113 |
| annals: migration | 12 | 8 | 13 | 11 | 2.16 | 8 | 13 |
| annals: mining | 55 | 3 | 27 | 28.3 | 21.2 | 3 | 55 |
| annals: named | 1484 | 1620 | 1833 | 1.65e+03 | 144 | 1484 | 1833 |
| annals: peace | 248 | 211 | 517 | 325 | 136 | 211 | 517 |
| annals: personal_union | 12 | 8 | 16 | 12 | 3.27 | 8 | 16 |
| annals: plague | 30 | 21 | 23 | 24.7 | 3.86 | 21 | 30 |
| annals: razed | 35 | 48 | 97 | 60 | 26.7 | 35 | 97 |
| annals: realm_fell | 22 | 17 | 45 | 28 | 12.2 | 17 | 45 |
| annals: realm_founded | 54 | 54 | 84 | 64 | 14.1 | 54 | 84 |
| annals: regime_changed | 156 | 139 | 237 | 177 | 42.8 | 139 | 237 |
| annals: resettled | 170 | 101 | 158 | 143 | 30.1 | 101 | 170 |
| annals: rising | 159 | 94 | 298 | 184 | 85.1 | 94 | 298 |
| annals: river_moved | 49 | 34 | 46 | 43 | 6.48 | 34 | 49 |
| annals: ruler_died | 1191 | 1133 | 1687 | 1.34e+03 | 249 | 1133 | 1687 |
| annals: ruler_left | 683 | 551 | 1246 | 827 | 301 | 551 | 1246 |
| annals: sacked | 345 | 300 | 491 | 379 | 81.5 | 300 | 491 |
| annals: sea_fell | 1 | - | - | 1 | 0 | 1 | 1 |
| annals: shortage | 194 | 212 | 195 | 200 | 8.26 | 194 | 212 |
| annals: stance_changed | 133 | 139 | 175 | 149 | 18.5 | 133 | 175 |
| annals: struck | 2932 | 1482 | 1375 | 1.93e+03 | 710 | 1375 | 2932 |
| annals: subdued | 723 | 809 | 912 | 815 | 77.3 | 723 | 912 |
| annals: succession_crisis | 139 | 153 | 228 | 173 | 39.1 | 139 | 228 |
| annals: sundered | 5 | 5 | 5 | 5 | 0 | 5 | 5 |
| annals: taken | 183 | 165 | 382 | 243 | 98.3 | 165 | 382 |
| annals: tribute | 165 | 151 | 347 | 221 | 89.3 | 151 | 347 |
| annals: war | 230 | 197 | 473 | 300 | 123 | 197 | 473 |
| bench: rank-size exponent | 0.892 | 0.799 | 0.935 | 0.875 | 0.0569 | 0.799 | 0.935 |
| bench: urban share (towns of 5000+) | 0.117 | 0.101 | 0.159 | 0.125 | 0.0244 | 0.101 | 0.159 |
| bench: largest town share of town people | 0.0809 | 0.069 | 0.0916 | 0.0805 | 0.0092 | 0.069 | 0.0916 |
| bench: primacy (largest / second town of a realm) | 3.93 | 5.26 | 4.18 | 4.46 | 0.576 | 3.93 | 5.26 |
| bench: realms ended | 22 | 18 | 48 | 29.3 | 13.3 | 18 | 48 |
| bench: realm lifetime median (years) | 225 | 158 | 175 | 186 | 28.6 | 158 | 225 |
| bench: realm lifetime mean (years) | 297 | 307 | 341 | 315 | 19.2 | 297 | 341 |
| bench: realm lifetime quartiles (years) | 66-541 | 46-272 | 45-464 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.318 | 0.389 | 0.312 | 0.34 | 0.0347 | 0.312 | 0.389 |
| bench: realm-centuries | 382 | 344 | 600 | 442 | 113 | 344 | 600 |
| bench: wars per realm-century | 1.21 | 1.14 | 1.58 | 1.31 | 0.191 | 1.14 | 1.58 |
| bench: famines per century (world) | 7 | 6.88 | 9.32 | 7.73 | 1.13 | 6.88 | 9.32 |
| bench: famines per realm-century | 0.734 | 0.798 | 0.622 | 0.718 | 0.0731 | 0.622 | 0.798 |
| bench: worst plague deaths (share) | 0.257 | 0.278 | 0.323 | 0.286 | 0.0276 | 0.257 | 0.323 |
| bench: technologies spread to half the places | 113 | 111 | 116 | 113 | 2.05 | 111 | 116 |
| bench: tech spread lag median (years) | 610 | 590 | 730 | 643 | 61.8 | 590 | 730 |
| bench: technologies spread to half the towns (1000+) | 114 | 112 | 116 | 114 | 1.63 | 112 | 116 |
| bench: tech spread lag median, towns of 1000+ (years) | 460 | 430 | 510 | 467 | 33 | 430 | 510 |
| bench: spread lag smelting (years) | 630 | 580 | 640 | 617 | 26.2 | 580 | 640 |
| bench: spread lag bronze-working (years) | 520 | 660 | 700 | 627 | 77.2 | 520 | 700 |
| bench: spread lag iron-working (years) | 640 | 680 | 710 | 677 | 28.7 | 640 | 710 |
| bench: spread lag steelmaking (years) | 520 | 730 | 640 | 630 | 86 | 520 | 730 |
| bench: spread lag papermaking (years) | 630 | 440 | 490 | 520 | 80.4 | 440 | 630 |
| bench: spread lag minting (years) | 610 | 610 | 720 | 647 | 51.9 | 610 | 720 |
| bench: spread lag shipbuilding (years) | 450 | 660 | 420 | 510 | 107 | 420 | 660 |
| cards | 1602 | 1714 | 2533 | 1.95e+03 | 415 | 1602 | 2533 |
| cards: ruler | 316 | 293 | 500 | 370 | 92.6 | 293 | 500 |
| cards: rare or better | 138 | 163 | 267 | 189 | 55.9 | 138 | 267 |
| bonds | 14654 | 13382 | 35410 | 2.11e+04 | 1.01e+04 | 13382 | 35410 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.892 | 0.799 | 0.935 | 0.875 | within | 2/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 3.93 | 5.26 | 4.18 | 4.46 | above | 1/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.117 | 0.101 | 0.159 | 0.125 | within | 2/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 225 | 158 | 175 | 186 | within | 3/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.318 | 0.389 | 0.312 | 0.34 | within | 3/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.21 | 1.14 | 1.58 | 1.31 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 610 | 590 | 730 | 643 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 460 | 430 | 510 | 467 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.257 | 0.278 | 0.323 | 0.286 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.734 | 0.798 | 0.622 | 0.718 | within | 3/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## dune: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 10.7 | 9.93 | 11.3 | 10.7 | 0.574 | 9.93 | 11.3 |
| languages | 338 | 257 | 288 | 294 | 33.4 | 257 | 338 |
| places | 126 | 124 | 150 | 133 | 11.8 | 124 | 150 |
| size gini | 0.681 | 0.705 | 0.742 | 0.709 | 0.0252 | 0.681 | 0.742 |
| top 10% share | 0.513 | 0.589 | 0.663 | 0.588 | 0.0611 | 0.513 | 0.663 |
| realms standing | 5 | 4 | 5 | 4.67 | 0.471 | 4 | 5 |
| realms ever | 7 | 18 | 7 | 10.7 | 5.19 | 7 | 18 |
| wars | 32 | 27 | 41 | 33.3 | 5.79 | 27 | 41 |
| realms ever: human | 7 | 15 | 7 | 9.67 | 3.77 | 7 | 15 |
| realms ever: highland | 0 | 3 | 0 | 1 | 1.41 | 0 | 3 |
| realms ever: forest | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: stronger | 20 | 24 | 27 | 23.7 | 2.87 | 20 | 27 |
| wars: other faith | 7 | 2 | 6 | 5 | 2.16 | 2 | 7 |
| wars: lost lands | 9 | 11 | 20 | 13.3 | 4.78 | 9 | 20 |
| wars: rich neighbour | 2 | 6 | 4 | 4 | 1.63 | 2 | 6 |
| wars: covets | 6 | 10 | 11 | 9 | 2.16 | 6 | 11 |
| wars: better arms | 8 | 4 | 10 | 7.33 | 2.49 | 4 | 10 |
| wars: feud | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: regime tribal | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: regime feudal | 1 | 1 | 0 | 0.667 | 0.471 | 0 | 1 |
| realms: regime oligarchy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime merchant | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms: regime republic | 2 | 0 | 2 | 1.33 | 0.943 | 0 | 2 |
| realms: regime commune | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime dictatorship | 1 | 2 | 3 | 2 | 0.816 | 1 | 3 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 4 | 4 | 3 | 3.67 | 0.471 | 3 | 4 |
| realms: stance expansionist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance isolationist | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms: stance colonialist | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| realms: stance city_state | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance nomadic | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.91 | 1.79 | 1.97 | 1.89 | 0.0746 | 1.79 | 1.97 |
| regime changes | 37 | 26 | 45 | 36 | 7.79 | 26 | 45 |
| stance changes | 36 | 50 | 59 | 48.3 | 9.46 | 36 | 59 |
| coups | 2 | 1 | 1 | 1.33 | 0.471 | 1 | 2 |
| marriages | 9 | 4 | 9 | 7.33 | 2.36 | 4 | 9 |
| bankruptcies | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| defections | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| tributes and bribes | 20 | 12 | 26 | 19.3 | 5.73 | 12 | 26 |
| hirings of swords | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| development: wealth, tribal | - | 0.286 | - | 0.286 | 0 | 0.286 | 0.286 |
| development: technologies, tribal | - | 41 | - | 41 | 0 | 41 | 41 |
| development: wealth, feudal | 0.52 | 0.466 | - | 0.493 | 0.027 | 0.466 | 0.52 |
| development: technologies, feudal | 107 | 113 | - | 110 | 3 | 107 | 113 |
| development: wealth, oligarchy | - | - | - | - | - | - | - |
| development: technologies, oligarchy | - | - | - | - | - | - | - |
| development: wealth, merchant | 0.628 | - | - | 0.628 | 0 | 0.628 | 0.628 |
| development: technologies, merchant | 118 | - | - | 118 | 0 | 118 | 118 |
| development: wealth, republic | 0.641 | - | 0.564 | 0.602 | 0.0383 | 0.564 | 0.641 |
| development: technologies, republic | 112 | - | 116 | 114 | 2 | 112 | 116 |
| development: wealth, commune | - | - | - | - | - | - | - |
| development: technologies, commune | - | - | - | - | - | - | - |
| development: wealth, dictatorship | 0.251 | 0.513 | 0.494 | 0.419 | 0.119 | 0.251 | 0.513 |
| development: technologies, dictatorship | 43 | 110 | 114 | 89.1 | 32.6 | 43 | 114 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 3 | 6 | 2 | 3.67 | 1.7 | 2 | 6 |
| realms ever: regime feudal | 6 | 9 | 6 | 7 | 1.41 | 6 | 9 |
| realms ever: regime oligarchy | 2 | 4 | 4 | 3.33 | 0.943 | 2 | 4 |
| realms ever: regime merchant | 2 | 4 | 0 | 2 | 1.63 | 0 | 4 |
| realms ever: regime republic | 3 | 3 | 5 | 3.67 | 0.943 | 3 | 5 |
| realms ever: regime commune | 1 | 2 | 2 | 1.67 | 0.471 | 1 | 2 |
| realms ever: regime dictatorship | 5 | 8 | 6 | 6.33 | 1.25 | 5 | 8 |
| realms ever: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance neutral | 6 | 13 | 7 | 8.67 | 3.09 | 6 | 13 |
| realms ever: stance expansionist | 5 | 9 | 4 | 6 | 2.16 | 4 | 9 |
| realms ever: stance isolationist | 5 | 9 | 6 | 6.67 | 1.7 | 5 | 9 |
| realms ever: stance colonialist | 3 | 3 | 4 | 3.33 | 0.471 | 3 | 4 |
| realms ever: stance city_state | 2 | 8 | 0 | 3.33 | 3.4 | 0 | 8 |
| realms ever: stance nomadic | 0 | 2 | 0 | 0.667 | 0.943 | 0 | 2 |
| successions by claim | 4 | 0 | 4 | 2.67 | 1.89 | 0 | 4 |
| wars: plunder | 2 | 0 | 4 | 2 | 1.63 | 0 | 4 |
| wars: hire | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: raid | 0 | 1 | 0 | 0.333 | 0.471 | 0 | 1 |
| wars: expansion | 8 | 4 | 4 | 5.33 | 1.89 | 4 | 8 |
| wars: a side hired swords (not a reason) | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| colonial joins | 0 | 0 | 3 | 1 | 1.41 | 0 | 3 |
| plunder carried off at a peace | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| wealth sd | 0.233 | 0.168 | 0.161 | 0.188 | 0.0325 | 0.161 | 0.233 |
| wealth gini | 0.27 | 0.192 | 0.181 | 0.214 | 0.0397 | 0.181 | 0.27 |
| places knowing smelting | 91 | 114 | 144 | 116 | 21.7 | 91 | 144 |
| first smelting | 1870 | 1300 | 1250 | 1.47e+03 | 281 | 1250 | 1870 |
| places knowing bronze-working | 89 | 110 | 144 | 114 | 22.7 | 89 | 144 |
| first bronze-working | 2320 | 1360 | 1750 | 1.81e+03 | 394 | 1360 | 2320 |
| places knowing iron-working | 86 | 103 | 141 | 110 | 23 | 86 | 141 |
| first iron-working | 2610 | 1800 | 2200 | 2.2e+03 | 331 | 1800 | 2610 |
| places knowing steelmaking | 85 | 102 | 137 | 108 | 21.6 | 85 | 137 |
| first steelmaking | 2940 | 2080 | 2570 | 2.53e+03 | 352 | 2080 | 2940 |
| places knowing papermaking | 94 | 108 | 139 | 114 | 18.8 | 94 | 139 |
| first papermaking | 1110 | 880 | 1160 | 1.05e+03 | 122 | 880 | 1160 |
| places knowing minting | 90 | 110 | 143 | 114 | 21.9 | 90 | 143 |
| first minting | 1870 | 1400 | 1830 | 1.7e+03 | 213 | 1400 | 1870 |
| places knowing shipbuilding | 87 | 106 | 147 | 113 | 25 | 87 | 147 |
| first shipbuilding | 1720 | 1180 | 1390 | 1.43e+03 | 222 | 1180 | 1720 |
| annals: abandoned | 989 | 204 | 96 | 430 | 398 | 96 | 989 |
| annals: bankruptcy | 2 | 2 | 1 | 1.67 | 0.471 | 1 | 2 |
| annals: battle | 43 | 34 | 56 | 44.3 | 9.03 | 34 | 56 |
| annals: capital_moved | 5 | 8 | 8 | 7 | 1.41 | 5 | 8 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 11 | 11 | 10 | 10.7 | 0.471 | 10 | 11 |
| annals: converted | 9 | 11 | 18 | 12.7 | 3.86 | 9 | 18 |
| annals: coup | 2 | 1 | 1 | 1.33 | 0.471 | 1 | 2 |
| annals: crowned | 518 | 616 | 812 | 649 | 122 | 518 | 812 |
| annals: delta_grown | 2 | 2 | 2 | 2 | 0 | 2 | 2 |
| annals: discovery | 116 | 117 | 116 | 116 | 0.471 | 116 | 117 |
| annals: discovery_realm | 416 | 431 | 576 | 474 | 72.1 | 416 | 576 |
| annals: earthquake | 93 | 90 | 83 | 88.7 | 4.19 | 83 | 93 |
| annals: eruption | 65 | 58 | 48 | 57 | 6.98 | 48 | 65 |
| annals: faith_died | 18 | 19 | 23 | 20 | 2.16 | 18 | 23 |
| annals: faith_founded | 18 | 19 | 24 | 20.3 | 2.62 | 18 | 24 |
| annals: faith_split | 3 | 3 | 3 | 3 | 0 | 3 | 3 |
| annals: famine | 241 | 119 | 70 | 143 | 71.9 | 70 | 241 |
| annals: flood | 8 | 13 | 13 | 11.3 | 2.36 | 8 | 13 |
| annals: founded | 337 | 210 | 189 | 245 | 65.4 | 189 | 337 |
| annals: glacier_advance | 25 | 2 | 4 | 10.3 | 10.4 | 2 | 25 |
| annals: glacier_retreat | 17 | 2 | 4 | 7.67 | 6.65 | 2 | 17 |
| annals: heir_named | 217 | 295 | 243 | 252 | 32.4 | 217 | 295 |
| annals: institution | 58 | 58 | 86 | 67.3 | 13.2 | 58 | 86 |
| annals: joined | 148 | 113 | 100 | 120 | 20.3 | 100 | 148 |
| annals: marriage | 9 | 4 | 9 | 7.33 | 2.36 | 4 | 9 |
| annals: migration | 13 | 19 | 19 | 17 | 2.83 | 13 | 19 |
| annals: mining | 2 | 3 | 3 | 2.67 | 0.471 | 2 | 3 |
| annals: named | 337 | 210 | 189 | 245 | 65.4 | 189 | 337 |
| annals: peace | 34 | 39 | 43 | 38.7 | 3.68 | 34 | 43 |
| annals: plague | 1 | 1 | 2 | 1.33 | 0.471 | 1 | 2 |
| annals: razed | 8 | 12 | 5 | 8.33 | 2.87 | 5 | 12 |
| annals: realm_fell | 2 | 13 | 2 | 5.67 | 5.19 | 2 | 13 |
| annals: realm_founded | 7 | 18 | 7 | 10.7 | 5.19 | 7 | 18 |
| annals: regime_changed | 37 | 26 | 45 | 36 | 7.79 | 26 | 45 |
| annals: resettled | 778 | 118 | 57 | 318 | 326 | 57 | 778 |
| annals: rising | 2 | 48 | 11 | 20.3 | 19.9 | 2 | 48 |
| annals: river_moved | 2 | - | - | 2 | 0 | 2 | 2 |
| annals: ruler_died | 406 | 466 | 558 | 477 | 62.5 | 406 | 558 |
| annals: ruler_left | 105 | 133 | 247 | 162 | 61.4 | 105 | 247 |
| annals: sacked | 59 | 58 | 41 | 52.7 | 8.26 | 41 | 59 |
| annals: sea_fell | 1 | - | - | 1 | 0 | 1 | 1 |
| annals: stance_changed | 36 | 50 | 59 | 48.3 | 9.46 | 36 | 59 |
| annals: struck | 4649 | 671 | 255 | 1.86e+03 | 1.98e+03 | 255 | 4649 |
| annals: subdued | 162 | 103 | 82 | 116 | 33.9 | 82 | 162 |
| annals: succession_crisis | 60 | 64 | 80 | 68 | 8.64 | 60 | 80 |
| annals: sundered | 2 | 2 | 7 | 3.67 | 2.36 | 2 | 7 |
| annals: taken | 25 | 30 | 36 | 30.3 | 4.5 | 25 | 36 |
| annals: tribute | 20 | 12 | 26 | 19.3 | 5.73 | 12 | 26 |
| annals: war | 32 | 27 | 41 | 33.3 | 5.79 | 27 | 41 |
| bench: rank-size exponent | 1.23 | 1.21 | 1.12 | 1.18 | 0.049 | 1.12 | 1.23 |
| bench: urban share (towns of 5000+) | 0.0337 | 0.0426 | 0.0491 | 0.0418 | 0.00632 | 0.0337 | 0.0491 |
| bench: largest town share of town people | 0.0755 | 0.139 | 0.187 | 0.134 | 0.0459 | 0.0755 | 0.187 |
| bench: primacy (largest / second town of a realm) | 3.11 | 1.53 | 2.75 | 2.46 | 0.676 | 1.53 | 3.11 |
| bench: realms ended | 2 | 14 | 2 | 6 | 5.66 | 2 | 14 |
| bench: realm lifetime median (years) | 285 | 298 | 1.21e+03 | 598 | 433 | 285 | 1.21e+03 |
| bench: realm lifetime mean (years) | 285 | 486 | 1.21e+03 | 660 | 397 | 285 | 1.21e+03 |
| bench: realm lifetime quartiles (years) | - | 174-712 | - | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.5 | 0.214 | 0.5 | 0.405 | 0.135 | 0.214 | 0.5 |
| bench: realm-centuries | 108 | 134 | 161 | 134 | 21.6 | 108 | 161 |
| bench: wars per realm-century | 0.592 | 0.403 | 0.51 | 0.502 | 0.0776 | 0.403 | 0.592 |
| bench: famines per century (world) | 6.03 | 2.98 | 1.75 | 3.58 | 1.8 | 1.75 | 6.03 |
| bench: famines per realm-century | 2.23 | 0.887 | 0.435 | 1.18 | 0.762 | 0.435 | 2.23 |
| bench: worst plague deaths (share) | 0.147 | 0.0806 | 0.319 | 0.182 | 0.1 | 0.0806 | 0.319 |
| bench: technologies spread to half the places | 105 | 107 | 110 | 107 | 2.05 | 105 | 110 |
| bench: tech spread lag median (years) | 650 | 880 | 585 | 705 | 127 | 585 | 880 |
| bench: technologies spread to half the towns (1000+) | 109 | 113 | 111 | 111 | 1.63 | 109 | 113 |
| bench: tech spread lag median, towns of 1000+ (years) | 360 | 480 | 460 | 433 | 52.5 | 360 | 480 |
| bench: spread lag smelting (years) | 730 | 950 | 750 | 810 | 99.3 | 730 | 950 |
| bench: spread lag bronze-working (years) | 530 | 1090 | 500 | 707 | 271 | 500 | 1090 |
| bench: spread lag iron-working (years) | 690 | 1150 | 400 | 747 | 309 | 400 | 1150 |
| bench: spread lag steelmaking (years) | 560 | 1020 | 380 | 653 | 269 | 380 | 1020 |
| bench: spread lag papermaking (years) | 1090 | 1170 | 740 | 1e+03 | 187 | 740 | 1170 |
| bench: spread lag minting (years) | 980 | 1100 | 520 | 867 | 250 | 520 | 1100 |
| bench: spread lag shipbuilding (years) | 630 | 1020 | 760 | 803 | 162 | 630 | 1020 |
| cards | 193 | 218 | 287 | 233 | 39.8 | 193 | 287 |
| cards: ruler | 54 | 55 | 53 | 54 | 0.816 | 53 | 55 |
| cards: rare or better | 16 | 18 | 14 | 16 | 1.63 | 14 | 18 |
| bonds | 90 | 128 | 187 | 135 | 39.9 | 90 | 187 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 1.23 | 1.21 | 1.12 | 1.18 | within | 3/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 3.11 | 1.53 | 2.75 | 2.46 | within | 3/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0337 | 0.0426 | 0.0491 | 0.0418 | below | 0/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 285 | 298 | 1.21e+03 | 598 | above | 2/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.5 | 0.214 | 0.5 | 0.405 | within | 2/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0.592 | 0.403 | 0.51 | 0.502 | below | 0/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 650 | 880 | 585 | 705 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 360 | 480 | 460 | 433 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.147 | 0.0806 | 0.319 | 0.182 | below | 1/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 2.23 | 0.887 | 0.435 | 1.18 | within | 2/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## randomA: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 256 | 207 | 160 | 208 | 39.2 | 160 | 256 |
| languages | 451 | 372 | 342 | 388 | 46 | 342 | 451 |
| places | 3402 | 3052 | 2025 | 2.83e+03 | 584 | 2025 | 3402 |
| size gini | 0.797 | 0.807 | 0.777 | 0.794 | 0.0127 | 0.777 | 0.807 |
| top 10% share | 0.719 | 0.738 | 0.685 | 0.714 | 0.022 | 0.685 | 0.738 |
| realms standing | 68 | 87 | 49 | 68 | 15.5 | 49 | 87 |
| realms ever | 183 | 210 | 152 | 182 | 23.7 | 152 | 210 |
| wars | 1106 | 1000 | 898 | 1e+03 | 84.9 | 898 | 1106 |
| realms ever: human | 170 | 151 | 141 | 154 | 12 | 141 | 170 |
| realms ever: highland | 6 | 58 | 9 | 24.3 | 23.8 | 6 | 58 |
| realms ever: forest | 7 | 1 | 2 | 3.33 | 2.62 | 1 | 7 |
| wars: stronger | 816 | 744 | 626 | 729 | 78.3 | 626 | 816 |
| wars: other faith | 672 | 445 | 574 | 564 | 93 | 445 | 672 |
| wars: lost lands | 319 | 263 | 318 | 300 | 26.2 | 263 | 319 |
| wars: rich neighbour | 23 | 16 | 31 | 23.3 | 6.13 | 16 | 31 |
| wars: covets | 117 | 148 | 180 | 148 | 25.7 | 117 | 180 |
| wars: better arms | 376 | 354 | 288 | 339 | 37.4 | 288 | 376 |
| wars: feud | 25 | 13 | 20 | 19.3 | 4.92 | 13 | 25 |
| realms: regime tribal | 2 | 5 | 4 | 3.67 | 1.25 | 2 | 5 |
| realms: regime feudal | 2 | 12 | 7 | 7 | 4.08 | 2 | 12 |
| realms: regime oligarchy | 1 | 4 | 3 | 2.67 | 1.25 | 1 | 4 |
| realms: regime merchant | 8 | 11 | 2 | 7 | 3.74 | 2 | 11 |
| realms: regime republic | 37 | 29 | 17 | 27.7 | 8.22 | 17 | 37 |
| realms: regime commune | 1 | 2 | 1 | 1.33 | 0.471 | 1 | 2 |
| realms: regime dictatorship | 17 | 24 | 15 | 18.7 | 3.86 | 15 | 24 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 36 | 43 | 28 | 35.7 | 6.13 | 28 | 43 |
| realms: stance expansionist | 4 | 1 | 4 | 3 | 1.41 | 1 | 4 |
| realms: stance isolationist | 13 | 25 | 9 | 15.7 | 6.8 | 9 | 25 |
| realms: stance colonialist | 9 | 5 | 5 | 6.33 | 1.89 | 5 | 9 |
| realms: stance city_state | 4 | 13 | 1 | 6 | 5.1 | 1 | 13 |
| realms: stance nomadic | 2 | 0 | 2 | 1.33 | 0.943 | 0 | 2 |
| realms: treasury at or below zero (share) | 0 | 0.0115 | 0.0204 | 0.0106 | 0.00835 | 0 | 0.0204 |
| realms: mean treasury (years of income) | 1.96 | 1.85 | 1.74 | 1.85 | 0.0899 | 1.74 | 1.96 |
| regime changes | 582 | 538 | 438 | 519 | 60.3 | 438 | 582 |
| stance changes | 422 | 426 | 331 | 393 | 43.9 | 331 | 426 |
| coups | 38 | 40 | 25 | 34.3 | 6.65 | 25 | 40 |
| marriages | 208 | 222 | 184 | 205 | 15.7 | 184 | 222 |
| bankruptcies | 20 | 22 | 20 | 20.7 | 0.943 | 20 | 22 |
| defections | 56 | 72 | 44 | 57.3 | 11.5 | 44 | 72 |
| tributes and bribes | 798 | 705 | 617 | 707 | 73.9 | 617 | 798 |
| hirings of swords | 20 | 19 | 21 | 20 | 0.816 | 19 | 21 |
| development: wealth, tribal | 0.395 | 0.392 | 0.267 | 0.351 | 0.0598 | 0.267 | 0.395 |
| development: technologies, tribal | 79.5 | 70 | 29.2 | 59.6 | 21.8 | 29.2 | 79.5 |
| development: wealth, feudal | 0.413 | 0.456 | 0.419 | 0.43 | 0.019 | 0.413 | 0.456 |
| development: technologies, feudal | 92.5 | 94.8 | 82.1 | 89.8 | 5.52 | 82.1 | 94.8 |
| development: wealth, oligarchy | 0.571 | 0.474 | 0.536 | 0.527 | 0.0399 | 0.474 | 0.571 |
| development: technologies, oligarchy | 120 | 91.8 | 120 | 110 | 13.2 | 91.8 | 120 |
| development: wealth, merchant | 0.654 | 0.678 | 0.546 | 0.626 | 0.0573 | 0.546 | 0.678 |
| development: technologies, merchant | 115 | 113 | 72.5 | 100 | 19.7 | 72.5 | 115 |
| development: wealth, republic | 0.528 | 0.565 | 0.543 | 0.545 | 0.0153 | 0.528 | 0.565 |
| development: technologies, republic | 116 | 115 | 118 | 116 | 1.18 | 115 | 118 |
| development: wealth, commune | 0.498 | 0.556 | 0.203 | 0.419 | 0.155 | 0.203 | 0.556 |
| development: technologies, commune | 115 | 116 | 103 | 111 | 5.78 | 103 | 116 |
| development: wealth, dictatorship | 0.5 | 0.483 | 0.523 | 0.502 | 0.0166 | 0.483 | 0.523 |
| development: technologies, dictatorship | 116 | 114 | 119 | 116 | 2.13 | 114 | 119 |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 66 | 79 | 61 | 68.7 | 7.59 | 61 | 79 |
| realms ever: regime feudal | 95 | 92 | 71 | 86 | 10.7 | 71 | 95 |
| realms ever: regime oligarchy | 42 | 51 | 29 | 40.7 | 9.03 | 29 | 51 |
| realms ever: regime merchant | 61 | 63 | 56 | 60 | 2.94 | 56 | 63 |
| realms ever: regime republic | 98 | 90 | 71 | 86.3 | 11.3 | 71 | 98 |
| realms ever: regime commune | 32 | 26 | 22 | 26.7 | 4.11 | 22 | 32 |
| realms ever: regime dictatorship | 67 | 55 | 42 | 54.7 | 10.2 | 42 | 67 |
| realms ever: regime theocracy | 17 | 21 | 15 | 17.7 | 2.49 | 15 | 21 |
| realms ever: stance neutral | 135 | 144 | 101 | 127 | 18.5 | 101 | 144 |
| realms ever: stance expansionist | 76 | 92 | 65 | 77.7 | 11.1 | 65 | 92 |
| realms ever: stance isolationist | 100 | 109 | 88 | 99 | 8.6 | 88 | 109 |
| realms ever: stance colonialist | 18 | 13 | 13 | 14.7 | 2.36 | 13 | 18 |
| realms ever: stance city_state | 56 | 55 | 41 | 50.7 | 6.85 | 41 | 56 |
| realms ever: stance nomadic | 8 | 4 | 7 | 6.33 | 1.7 | 4 | 8 |
| successions by claim | 60 | 53 | 41 | 51.3 | 7.85 | 41 | 60 |
| wars: plunder | 39 | 47 | 52 | 46 | 5.35 | 39 | 52 |
| wars: hire | 10 | 16 | 12 | 12.7 | 2.49 | 10 | 16 |
| wars: raid | 0 | 1 | 1 | 0.667 | 0.471 | 0 | 1 |
| wars: expansion | 113 | 113 | 93 | 106 | 9.43 | 93 | 113 |
| wars: a side hired swords (not a reason) | 20 | 18 | 20 | 19.3 | 0.943 | 18 | 20 |
| colonial joins | 31 | 33 | 18 | 27.3 | 6.65 | 18 | 33 |
| plunder carried off at a peace | 13 | 13 | 8 | 11.3 | 2.36 | 8 | 13 |
| wealth sd | 0.143 | 0.137 | 0.149 | 0.143 | 0.00503 | 0.137 | 0.149 |
| wealth gini | 0.147 | 0.145 | 0.159 | 0.151 | 0.00624 | 0.145 | 0.159 |
| places knowing smelting | 3368 | 3038 | 1997 | 2.8e+03 | 584 | 1997 | 3368 |
| first smelting | 1740 | 1400 | 1340 | 1.49e+03 | 176 | 1340 | 1740 |
| places knowing bronze-working | 3358 | 3020 | 1981 | 2.79e+03 | 586 | 1981 | 3358 |
| first bronze-working | 1970 | 1470 | 1590 | 1.68e+03 | 213 | 1470 | 1970 |
| places knowing iron-working | 3324 | 2950 | 1874 | 2.72e+03 | 615 | 1874 | 3324 |
| first iron-working | 2190 | 1880 | 1850 | 1.97e+03 | 154 | 1850 | 2190 |
| places knowing steelmaking | 3283 | 2790 | 1769 | 2.61e+03 | 630 | 1769 | 3283 |
| first steelmaking | 2400 | 2180 | 1990 | 2.19e+03 | 168 | 1990 | 2400 |
| places knowing papermaking | 3282 | 2964 | 1895 | 2.71e+03 | 593 | 1895 | 3282 |
| first papermaking | 1530 | 1240 | 1070 | 1.28e+03 | 190 | 1070 | 1530 |
| places knowing minting | 3358 | 3032 | 1976 | 2.79e+03 | 590 | 1976 | 3358 |
| first minting | 1740 | 1670 | 1340 | 1.58e+03 | 174 | 1340 | 1740 |
| places knowing shipbuilding | 3362 | 3039 | 1987 | 2.8e+03 | 587 | 1987 | 3362 |
| first shipbuilding | 1600 | 1240 | 1220 | 1.35e+03 | 175 | 1220 | 1600 |
| annals: abandoned | 1163 | 426 | 380 | 656 | 359 | 380 | 1163 |
| annals: bankruptcy | 20 | 22 | 20 | 20.7 | 0.943 | 20 | 22 |
| annals: battle | 1433 | 1232 | 1156 | 1.27e+03 | 117 | 1156 | 1433 |
| annals: capital_moved | 169 | 161 | 138 | 156 | 13.1 | 138 | 169 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 18 | 17 | 18 | 17.7 | 0.471 | 17 | 18 |
| annals: colony_founded | 23 | 29 | 24 | 25.3 | 2.62 | 23 | 29 |
| annals: converted | 2358 | 1851 | 1965 | 2.06e+03 | 217 | 1851 | 2358 |
| annals: coup | 38 | 40 | 25 | 34.3 | 6.65 | 25 | 40 |
| annals: crowned | 6974 | 6642 | 5851 | 6.49e+03 | 471 | 5851 | 6974 |
| annals: defection | 56 | 72 | 44 | 57.3 | 11.5 | 44 | 72 |
| annals: delta_grown | 24 | 24 | 24 | 24 | 0 | 24 | 24 |
| annals: discovery | 120 | 120 | 120 | 120 | 0 | 120 | 120 |
| annals: discovery_realm | 7179 | 7161 | 6061 | 6.8e+03 | 523 | 6061 | 7179 |
| annals: earthquake | 140 | 131 | 134 | 135 | 3.74 | 131 | 140 |
| annals: eruption | 66 | 59 | 49 | 58 | 6.98 | 49 | 66 |
| annals: faith_died | 724 | 751 | 670 | 715 | 33.7 | 670 | 751 |
| annals: faith_founded | 695 | 732 | 676 | 701 | 23.3 | 676 | 732 |
| annals: faith_split | 95 | 79 | 85 | 86.3 | 6.6 | 79 | 95 |
| annals: famine | 661 | 557 | 549 | 589 | 51 | 549 | 661 |
| annals: flood | 168 | 163 | 209 | 180 | 20.6 | 163 | 209 |
| annals: founded | 3740 | 3242 | 2198 | 3.06e+03 | 643 | 2198 | 3740 |
| annals: glacier_advance | 9 | 2 | 3 | 4.67 | 3.09 | 2 | 9 |
| annals: glacier_retreat | 4 | 2 | 3 | 3 | 0.816 | 2 | 4 |
| annals: heir_named | 1626 | 1376 | 1557 | 1.52e+03 | 105 | 1376 | 1626 |
| annals: hired | 20 | 19 | 21 | 20 | 0.816 | 19 | 21 |
| annals: institution | 1171 | 1214 | 944 | 1.11e+03 | 118 | 944 | 1214 |
| annals: joined | 1662 | 1355 | 913 | 1.31e+03 | 307 | 913 | 1662 |
| annals: marriage | 208 | 222 | 184 | 205 | 15.7 | 184 | 222 |
| annals: migration | 12 | 13 | 15 | 13.3 | 1.25 | 12 | 15 |
| annals: mining | 13 | 37 | 101 | 50.3 | 37.1 | 13 | 101 |
| annals: named | 3740 | 3242 | 2198 | 3.06e+03 | 643 | 2198 | 3740 |
| annals: peace | 1194 | 1104 | 990 | 1.1e+03 | 83.5 | 990 | 1194 |
| annals: personal_union | 46 | 52 | 46 | 48 | 2.83 | 46 | 52 |
| annals: plague | 24 | 39 | 34 | 32.3 | 6.24 | 24 | 39 |
| annals: razed | 163 | 136 | 106 | 135 | 23.3 | 106 | 163 |
| annals: realm_fell | 106 | 120 | 97 | 108 | 9.46 | 97 | 120 |
| annals: realm_founded | 183 | 210 | 152 | 182 | 23.7 | 152 | 210 |
| annals: regime_changed | 582 | 538 | 438 | 519 | 60.3 | 438 | 582 |
| annals: resettled | 825 | 235 | 207 | 422 | 285 | 207 | 825 |
| annals: rising | 504 | 568 | 531 | 534 | 26.2 | 504 | 568 |
| annals: river_moved | 21 | 17 | 33 | 23.7 | 6.8 | 17 | 33 |
| annals: ruler_died | 4100 | 3716 | 3583 | 3.8e+03 | 219 | 3583 | 4100 |
| annals: ruler_left | 2693 | 2716 | 2117 | 2.51e+03 | 277 | 2117 | 2716 |
| annals: sacked | 1069 | 935 | 732 | 912 | 139 | 732 | 1069 |
| annals: sea_fell | 1 | - | - | 1 | 0 | 1 | 1 |
| annals: stance_changed | 422 | 426 | 331 | 393 | 43.9 | 331 | 426 |
| annals: struck | 6502 | 4433 | 4165 | 5.03e+03 | 1.04e+03 | 4165 | 6502 |
| annals: subdued | 1964 | 1628 | 1059 | 1.55e+03 | 374 | 1059 | 1964 |
| annals: succession_crisis | 487 | 503 | 447 | 479 | 23.6 | 447 | 503 |
| annals: sundered | 9 | 6 | 7 | 7.33 | 1.25 | 6 | 9 |
| annals: taken | 948 | 816 | 734 | 833 | 88.2 | 734 | 948 |
| annals: tribute | 798 | 705 | 617 | 707 | 73.9 | 617 | 798 |
| annals: war | 1106 | 1000 | 898 | 1e+03 | 84.9 | 898 | 1106 |
| bench: rank-size exponent | 0.653 | 0.809 | 0.787 | 0.75 | 0.069 | 0.653 | 0.809 |
| bench: urban share (towns of 5000+) | 0.14 | 0.121 | 0.102 | 0.121 | 0.0155 | 0.102 | 0.14 |
| bench: largest town share of town people | 0.0446 | 0.0438 | 0.0502 | 0.0462 | 0.00284 | 0.0438 | 0.0502 |
| bench: primacy (largest / second town of a realm) | 2.88 | 4.15 | 2.91 | 3.31 | 0.59 | 2.88 | 4.15 |
| bench: realms ended | 115 | 123 | 103 | 114 | 8.22 | 103 | 123 |
| bench: realm lifetime median (years) | 225 | 240 | 185 | 217 | 23.2 | 185 | 240 |
| bench: realm lifetime mean (years) | 358 | 324 | 406 | 362 | 33.4 | 324 | 406 |
| bench: realm lifetime quartiles (years) | 55-518 | 112-462 | 62-655 | - | - | - | - |
| bench: realms ended within 100 years (share) | 0.322 | 0.236 | 0.379 | 0.312 | 0.0587 | 0.236 | 0.379 |
| bench: realm-centuries | 1.34e+03 | 1.33e+03 | 1.12e+03 | 1.26e+03 | 98.9 | 1.12e+03 | 1.34e+03 |
| bench: wars per realm-century | 1.65 | 1.51 | 1.6 | 1.59 | 0.0605 | 1.51 | 1.65 |
| bench: famines per century (world) | 16.5 | 13.9 | 13.7 | 14.7 | 1.28 | 13.7 | 16.5 |
| bench: famines per realm-century | 0.494 | 0.42 | 0.489 | 0.468 | 0.0339 | 0.42 | 0.494 |
| bench: worst plague deaths (share) | 0.384 | 0.365 | 0.281 | 0.343 | 0.0449 | 0.281 | 0.384 |
| bench: technologies spread to half the places | 113 | 113 | 113 | 113 | 0 | 113 | 113 |
| bench: tech spread lag median (years) | 680 | 720 | 750 | 717 | 28.7 | 680 | 750 |
| bench: technologies spread to half the towns (1000+) | 113 | 113 | 113 | 113 | 0 | 113 | 113 |
| bench: tech spread lag median, towns of 1000+ (years) | 560 | 550 | 590 | 567 | 17 | 550 | 590 |
| bench: spread lag smelting (years) | 660 | 650 | 660 | 657 | 4.71 | 650 | 660 |
| bench: spread lag bronze-working (years) | 680 | 780 | 610 | 690 | 69.8 | 610 | 780 |
| bench: spread lag iron-working (years) | 710 | 770 | 650 | 710 | 49 | 650 | 770 |
| bench: spread lag steelmaking (years) | 700 | 720 | 760 | 727 | 24.9 | 700 | 760 |
| bench: spread lag papermaking (years) | 570 | 460 | 830 | 620 | 155 | 460 | 830 |
| bench: spread lag minting (years) | 860 | 580 | 910 | 783 | 145 | 580 | 910 |
| bench: spread lag shipbuilding (years) | 800 | 610 | 680 | 697 | 78.5 | 610 | 800 |
| cards | 5888 | 4846 | 3951 | 4.9e+03 | 792 | 3951 | 5888 |
| cards: ruler | 970 | 938 | 678 | 862 | 131 | 678 | 970 |
| cards: rare or better | 737 | 545 | 362 | 548 | 153 | 362 | 737 |
| bonds | 67278 | 90070 | 46680 | 6.8e+04 | 1.77e+04 | 46680 | 90070 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 0.653 | 0.809 | 0.787 | 0.75 | below | 1/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 2.88 | 4.15 | 2.91 | 3.31 | within | 2/3 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.14 | 0.121 | 0.102 | 0.121 | within | 3/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | 225 | 240 | 185 | 217 | within | 3/3 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | 0.322 | 0.236 | 0.379 | 0.312 | within | 2/3 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 1.65 | 1.51 | 1.6 | 1.59 | within | 3/3 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 680 | 720 | 750 | 717 | within | 3/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 560 | 550 | 590 | 567 | within | 3/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0.384 | 0.365 | 0.281 | 0.343 | within | 3/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 0.494 | 0.42 | 0.489 | 0.468 | below | 0/3 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |

## randomB: 3 histories, 4000 years

| measure | seed 1 | seed 2 | seed 3 | mean | sd | min | max |
|---|---|---|---|---|---|---|---|
| year | 4000 | 4000 | 4000 | 4e+03 | 0 | 4000 | 4000 |
| people (millions) | 4.53 | 4.66 | 6.32 | 5.17 | 0.815 | 4.53 | 6.32 |
| languages | 364 | 279 | 248 | 297 | 49 | 248 | 364 |
| places | 27 | 20 | 73 | 40 | 23.5 | 20 | 73 |
| size gini | 0.741 | 0.453 | 0.535 | 0.576 | 0.121 | 0.453 | 0.741 |
| top 10% share | 0.586 | 0.352 | 0.432 | 0.457 | 0.0971 | 0.352 | 0.586 |
| realms standing | 1 | 0 | 3 | 1.33 | 1.25 | 0 | 3 |
| realms ever | 1 | 0 | 6 | 2.33 | 2.62 | 0 | 6 |
| wars | 0 | 0 | 2 | 0.667 | 0.943 | 0 | 2 |
| realms ever: human | 1 | 0 | 6 | 2.33 | 2.62 | 0 | 6 |
| realms ever: highland | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: forest | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: stronger | 0 | 0 | 2 | 0.667 | 0.943 | 0 | 2 |
| wars: other faith | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: lost lands | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: rich neighbour | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: covets | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: better arms | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: feud | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime tribal | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime feudal | 1 | 0 | 3 | 1.33 | 1.25 | 0 | 3 |
| realms: regime oligarchy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime merchant | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime republic | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime commune | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime dictatorship | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance neutral | 1 | 0 | 2 | 1 | 0.816 | 0 | 2 |
| realms: stance expansionist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance isolationist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance colonialist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance city_state | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: stance nomadic | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| realms: treasury at or below zero (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms: mean treasury (years of income) | 1.79 | 0 | 1.59 | 1.13 | 0.801 | 0 | 1.79 |
| regime changes | 2 | 0 | 1 | 1 | 0.816 | 0 | 2 |
| stance changes | 6 | 0 | 3 | 3 | 2.45 | 0 | 6 |
| coups | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| marriages | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| bankruptcies | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| defections | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| tributes and bribes | 0 | 0 | 1 | 0.333 | 0.471 | 0 | 1 |
| hirings of swords | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| development: wealth, tribal | - | - | - | - | - | - | - |
| development: technologies, tribal | - | - | - | - | - | - | - |
| development: wealth, feudal | 0.58 | - | 0.503 | 0.541 | 0.0387 | 0.503 | 0.58 |
| development: technologies, feudal | 78 | - | 37.3 | 57.7 | 20.3 | 37.3 | 78 |
| development: wealth, oligarchy | - | - | - | - | - | - | - |
| development: technologies, oligarchy | - | - | - | - | - | - | - |
| development: wealth, merchant | - | - | - | - | - | - | - |
| development: technologies, merchant | - | - | - | - | - | - | - |
| development: wealth, republic | - | - | - | - | - | - | - |
| development: technologies, republic | - | - | - | - | - | - | - |
| development: wealth, commune | - | - | - | - | - | - | - |
| development: technologies, commune | - | - | - | - | - | - | - |
| development: wealth, dictatorship | - | - | - | - | - | - | - |
| development: technologies, dictatorship | - | - | - | - | - | - | - |
| development: wealth, theocracy | - | - | - | - | - | - | - |
| development: technologies, theocracy | - | - | - | - | - | - | - |
| realms ever: regime tribal | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms ever: regime feudal | 1 | 0 | 6 | 2.33 | 2.62 | 0 | 6 |
| realms ever: regime oligarchy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: regime merchant | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: regime republic | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: regime commune | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: regime dictatorship | 1 | 0 | 1 | 0.667 | 0.471 | 0 | 1 |
| realms ever: regime theocracy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance neutral | 1 | 0 | 5 | 2 | 2.16 | 0 | 5 |
| realms ever: stance expansionist | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms ever: stance isolationist | 1 | 0 | 0 | 0.333 | 0.471 | 0 | 1 |
| realms ever: stance colonialist | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance city_state | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| realms ever: stance nomadic | 0 | 0 | 2 | 0.667 | 0.943 | 0 | 2 |
| successions by claim | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: plunder | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: hire | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: raid | 0 | 0 | 2 | 0.667 | 0.943 | 0 | 2 |
| wars: expansion | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wars: a side hired swords (not a reason) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| colonial joins | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| plunder carried off at a peace | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| wealth sd | 0.24 | 0.129 | 0.131 | 0.167 | 0.0515 | 0.129 | 0.24 |
| wealth gini | 0.284 | 0.142 | 0.14 | 0.189 | 0.0675 | 0.14 | 0.284 |
| places knowing smelting | 16 | 6 | 43 | 21.7 | 15.6 | 6 | 43 |
| first smelting | 2620 | 3290 | 2740 | 2.88e+03 | 292 | 2620 | 3290 |
| places knowing bronze-working | 15 | 1 | 10 | 8.67 | 5.79 | 1 | 15 |
| first bronze-working | 2810 | 3560 | 2840 | 3.07e+03 | 347 | 2810 | 3560 |
| places knowing iron-working | 13 | 0 | 0 | 4.33 | 6.13 | 0 | 13 |
| first iron-working | 3150 | - | - | 3.15e+03 | 0 | 3150 | 3150 |
| places knowing steelmaking | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| first steelmaking | - | - | - | - | - | - | - |
| places knowing papermaking | 11 | 10 | 38 | 19.7 | 13 | 10 | 38 |
| first papermaking | 1970 | 3060 | 2230 | 2.42e+03 | 465 | 1970 | 3060 |
| places knowing minting | 15 | 2 | 4 | 7 | 5.72 | 2 | 15 |
| first minting | 2740 | 3560 | 3140 | 3.15e+03 | 335 | 2740 | 3560 |
| places knowing shipbuilding | 15 | 2 | 13 | 10 | 5.72 | 2 | 15 |
| first shipbuilding | 2670 | 3850 | 3000 | 3.17e+03 | 497 | 2670 | 3850 |
| annals: abandoned | 80 | 8 | 124 | 70.7 | 47.8 | 8 | 124 |
| annals: capital_moved | 1 | - | 8 | 4.5 | 3.5 | 1 | 8 |
| annals: climate_spell | 12 | 7 | 7 | 8.67 | 2.36 | 7 | 12 |
| annals: coast_lost | 12 | 12 | 12 | 12 | 0 | 12 | 12 |
| annals: converted | 1 | - | 2 | 1.5 | 0.5 | 1 | 2 |
| annals: crowned | 87 | - | 101 | 94 | 7 | 87 | 101 |
| annals: delta_grown | 4 | 4 | 4 | 4 | 0 | 4 | 4 |
| annals: discovery | 80 | 47 | 56 | 61 | 13.9 | 47 | 80 |
| annals: discovery_realm | 60 | - | 64 | 62 | 2 | 60 | 64 |
| annals: earthquake | 106 | 109 | 101 | 105 | 3.3 | 101 | 109 |
| annals: eruption | 79 | 78 | 58 | 71.7 | 9.67 | 58 | 79 |
| annals: faith_died | 1 | 1 | 1 | 1 | 0 | 1 | 1 |
| annals: faith_founded | 3 | 2 | 3 | 2.67 | 0.471 | 2 | 3 |
| annals: famine | 30 | 4 | 41 | 25 | 15.5 | 4 | 41 |
| annals: flood | 58 | 54 | 75 | 62.3 | 9.1 | 54 | 75 |
| annals: founded | 54 | 25 | 124 | 67.7 | 41.6 | 25 | 124 |
| annals: glacier_advance | 40 | 21 | 26 | 29 | 8.04 | 21 | 40 |
| annals: glacier_retreat | 29 | 25 | 31 | 28.3 | 2.49 | 25 | 31 |
| annals: heir_named | 69 | - | 71 | 70 | 1 | 69 | 71 |
| annals: institution | 7 | - | 2 | 4.5 | 2.5 | 2 | 7 |
| annals: joined | 24 | - | 21 | 22.5 | 1.5 | 21 | 24 |
| annals: migration | 11 | 14 | 14 | 13 | 1.41 | 11 | 14 |
| annals: mining | 1 | 2 | 3 | 2 | 0.816 | 1 | 3 |
| annals: named | 54 | 25 | 124 | 67.7 | 41.6 | 25 | 124 |
| annals: realm_founded | 1 | - | 6 | 3.5 | 2.5 | 1 | 6 |
| annals: regime_changed | 2 | - | 1 | 1.5 | 0.5 | 1 | 2 |
| annals: resettled | 53 | 3 | 73 | 43 | 29.4 | 3 | 73 |
| annals: river_moved | 8 | 2 | 11 | 7 | 3.74 | 2 | 11 |
| annals: ruler_died | 86 | - | 95 | 90.5 | 4.5 | 86 | 95 |
| annals: sacked | 5 | - | 7 | 6 | 1 | 5 | 7 |
| annals: sea_fell | 1 | 1 | 3 | 1.67 | 0.943 | 1 | 3 |
| annals: stance_changed | 6 | - | 3 | 4.5 | 1.5 | 3 | 6 |
| annals: struck | 289 | 17 | 475 | 260 | 188 | 17 | 475 |
| annals: subdued | 17 | - | 16 | 16.5 | 0.5 | 16 | 17 |
| annals: succession_crisis | 8 | - | 10 | 9 | 1 | 8 | 10 |
| bench: rank-size exponent | 1.61 | 0.956 | 0.954 | 1.17 | 0.31 | 0.954 | 1.61 |
| bench: urban share (towns of 5000+) | 0.0114 | 0.00131 | 0.00403 | 0.00559 | 0.00428 | 0.00131 | 0.0114 |
| bench: largest town share of town people | 0.47 | 0.243 | 0.11 | 0.274 | 0.149 | 0.11 | 0.47 |
| bench: primacy (largest / second town of a realm) | 4.07 | - | 3.48 | 3.77 | 0.296 | 3.48 | 4.07 |
| bench: realms ended | 0 | 0 | 3 | 1 | 1.41 | 0 | 3 |
| bench: realm lifetime median (years) | - | - | 210 | 210 | 0 | 210 | 210 |
| bench: realm lifetime mean (years) | - | - | 348 | 348 | 0 | 348 | 348 |
| bench: realm lifetime quartiles (years) | - | - | - | - | - | - | - |
| bench: realms ended within 100 years (share) | - | - | 0 | 0 | 0 | 0 | 0 |
| bench: realm-centuries | 18.6 | 0 | 21.8 | 13.5 | 9.61 | 0 | 21.8 |
| bench: wars per realm-century | 0 | - | 0.184 | 0.092 | 0.092 | 0 | 0.184 |
| bench: famines per century (world) | 0.75 | 0.1 | 1.02 | 0.625 | 0.388 | 0.1 | 1.02 |
| bench: famines per realm-century | 1.61 | - | 1.89 | 1.75 | 0.138 | 1.61 | 1.89 |
| bench: worst plague deaths (share) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bench: technologies spread to half the places | 52 | 23 | 22 | 32.3 | 13.9 | 22 | 52 |
| bench: tech spread lag median (years) | 365 | 40 | 1.01e+03 | 472 | 403 | 40 | 1.01e+03 |
| bench: technologies spread to half the towns (1000+) | 65 | 33 | 31 | 43 | 15.6 | 31 | 65 |
| bench: tech spread lag median, towns of 1000+ (years) | 210 | 70 | 370 | 217 | 123 | 70 | 370 |
| bench: spread lag smelting (years) | 130 | - | 1160 | 645 | 515 | 130 | 1160 |
| bench: spread lag bronze-working (years) | 90 | - | - | 90 | 0 | 90 | 90 |
| bench: spread lag iron-working (years) | 350 | - | - | 350 | 0 | 350 | 350 |
| bench: spread lag papermaking (years) | 280 | 940 | 770 | 663 | 280 | 280 | 940 |
| bench: spread lag minting (years) | 160 | - | - | 160 | 0 | 160 | 160 |
| bench: spread lag shipbuilding (years) | 130 | - | - | 130 | 0 | 130 | 130 |
| cards | 22 | 1 | 29 | 17.3 | 11.9 | 1 | 29 |
| cards: ruler | 4 | 0 | 14 | 6 | 5.89 | 0 | 14 |
| cards: rare or better | 3 | 0 | 0 | 1 | 1.41 | 0 | 3 |
| bonds | 0 | 0 | 4 | 1.33 | 1.89 | 0 | 4 |

## Against real history (docs/reference/benchmarks.md)

| benchmark | range | seed 1 | seed 2 | seed 3 | mean | verdict | seeds within | source |
|---|---|---|---|---|---|---|---|---|
| rank-size exponent | 0.8-1.3 | 1.61 | 0.956 | 0.954 | 1.17 | within | 2/3 | Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter) |
| primacy (largest / second town of a realm) | 1.5-4 | 4.07 | - | 3.48 | 3.77 | within | 1/2 | Jefferson 1939: the primate city is two to three times the second |
| urban share (towns of 5000+) | 0.05-0.15 | 0.0114 | 0.00131 | 0.00403 | 0.00559 | below | 0/3 | Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies |
| realm lifetime median (years) | 80-300 | - | - | 210 | 210 | within | 1/1 | Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years |
| realms ended within 100 years (share) | 0.25-0.65 | - | - | 0 | 0 | below | 0/1 | an exponential with mean 150-250 years: 33-49 % end within a century |
| wars per realm-century | 1-10 | 0 | - | 0.184 | 0.092 | below | 0/2 | Levy 1983: great powers began about 9 wars a century; lesser states fewer |
| tech spread lag median (years) | 200-1500 | 365 | 40 | 1.01e+03 | 472 | within | 2/3 | bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50 |
| tech spread lag median, towns of 1000+ (years) | 200-1500 | 210 | 70 | 370 | 217 | within | 2/3 | the same, counted over places of 1,000+ only (historical spread is told of towns) |
| worst plague deaths (share) | 0.25-0.6 | 0 | 0 | 0 | 0 | below | 0/3 | Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %) |
| famines per realm-century | 0.5-3 | 1.61 | - | 1.89 | 1.75 | within | 2/2 | Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state |
