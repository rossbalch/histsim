# Mining, halls under the mountains, and skin hues

Asked for by the user: mining and valuable resources in the simulation, which might lead to cultures that live underground; and a chance for some fantasy peoples to have blue, green, yellow, purple or red skin.

## Mining (`sim/mining.py`)

A switch, `[mining] enabled` (with `rate`), off unless a scenario names it; `poc` does. Without it, histories are as before. It changes history when on.

- The world's deposits (iron, copper, tin, gold, silver, diamonds, salt, coal and others) are worth different amounts.
- Settled people by a good deposit may invent mining; it passes to neighbours.
- Worked deposits yield, count for more in trade, and run out.
- Peoples with a leaning for it (`delving`, per species) dig halls into mountain rock (above about 700 m). Halls support more people, the more so by a worked deposit, and outlast the ore, smaller.
- Those below feel less of a bad harvest, and their towns are harder to take in war.
- People living below count as settled, so towns, trade and realms can grow up round a hold.
- Without ore worked near it, a people aims at few halls, so a hold empties some centuries after its ore is gone.
- Halls feed those who live below, and never more than 80 % of them (so a hold does not also swell the people above it).
- Galleries fall in; where magic is on, something may wake in much-worked rock and empty a hold for centuries.
- A hold is a place where many live below; its founding, troubles and end are logged.

## Told

- Mining happenings (first mine, a hold's founding, cave-ins, a deposit worked out, something waking, a hold left) are in the annals, so the chronicle, a realm's story and a town's story tell them; the world chronicle keeps the first of each kind, the wakings and large cave-ins.
- The region pack says how many live below ground and marks deposits as dug now or worked out.

## Seen

- The faces sheet has a section "Under the mountains"; those living below wear a miner's lamp.
- Looks: skin pales without sun.
- The viewer has two map layers (share living under the mountains; mines being worked) and says so for a clicked place.

## Skin hues (`sim/looks.py`)

`hues` (a list from blue, green, yellow, purple, red) and `hue_chance` per species; fantasy species have all five unless the file says otherwise. Each founding group rolls its own chance (40 % unless set). Hues travel with settlers and blend between neighbours of the same species. They affect looks only.

## Not yet

- No viewer button forces a mining happening.
- No dress, arms or faith signs particular to people under the mountains beyond the lamp.
- Metals do not yet arm anyone in war.
- The numbers are our own choices, not fitted to anything. Not independently reviewed.
