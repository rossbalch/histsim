'use strict';

// The history: play and pause the run, look back along it, and read its peoples and languages.
const History = (() => {
    let status = null, savedYear = -1, leaving = false, fromSave = false, timer = null, following = true, busy = false, names = new Map(), picks = new Set();
    let happenings = [], aiming = false, listed = '', painted = '', offered = '', offeredPeoples = '';
    let network = { places: [], routes: [], ruins: [] }, charted = '', voyageLanes = [], woodsKey = '';
    // kingdoms and seafaring: what was last fetched, and for which moment (generation, year shown, following)
    let realmsShown = [], realmKey = '', borders = null, bordersKey = '', realmNames = new Map(), offeredRealms = '';
    let faithsShown = [], faithKey = '', chosenTown = null, openRealm = null, panelKey = '', seaKey = '';
    const kingdoms = () => !!world.scenario.kingdoms?.enabled, seafaring = () => !!world.scenario.seafaring?.enabled;
    const mining = () => !!world.scenario.mining?.enabled;
    const economy = () => !!world.scenario.economy;
    const SEA_COLOURS = [[205, 185, 125], [95, 185, 200], [55, 120, 225], [185, 95, 225]];
    const LANES = { 2: '#4ff0b0', 3: '#d48cff' };
    const MARKS = { eruption: '#ff5a36', curse_winter: '#8fd3ff', wild_surge: '#d98cff', drought: '#ffcc55', plague: '#c9f26b',
        earthquake: '#ff9f40', tsunami: '#3fa9ff', flood: '#4fe0d0', sundering: '#ff4fa8' };
    let landPicture = null;            // land drowned or risen by sunderings in the year shown (null: none)
    const spoken = type => type.replaceAll('_', ' ');
    const el = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
    const count = v => v >= 1e9 ? `${(v / 1e9).toFixed(2)} billion` : v >= 1e6 ? `${(v / 1e6).toFixed(1)} million` : Math.round(v).toLocaleString();

    const LAYERS = [
        { key: 'h:people', label: 'People', kind: 'value', ramp: 'green', scale: 'log', min: 0.01, max: 100, unit: 'people per km²' },
        { key: 'h:species', label: 'Species', kind: 'code', legend: [] },
        { key: 'h:language', label: 'Languages', kind: 'code', legend: [] },
        { key: 'h:farming', label: 'Share who farm or herd', kind: 'value', ramp: 'heat', scale: 'linear', min: 0, max: 1, unit: 'share' },
        { key: 'h:farmed_since', label: 'Year farming arrived', kind: 'value', ramp: 'temperature', scale: 'linear', min: 0, max: 4000, unit: 'year' },
        { key: 'h:magic', label: 'Magic', kind: 'value', ramp: 'heat', scale: 'linear', min: 0, max: 1, unit: 'strength' },
        { key: 'h:strain', label: 'Magical strain', kind: 'value', ramp: 'heat', scale: 'linear', min: 0, max: 1, unit: 'strain' },
        { key: 'h:difference', label: 'People: this branch against another', kind: 'value', ramp: 'differ', scale: 'linear', min: -1, max: 1, unit: 'fewer here ← → more here' },
        { key: 'h:realm', label: 'Realms', kind: 'code', legend: [], needs: 'kingdoms' },
        { key: 'h:regime', label: 'Realms by regime', kind: 'code', legend: [], needs: 'politics' },
        { key: 'h:faith', label: 'Faiths', kind: 'code', legend: [], needs: 'kingdoms' },
        { key: 'h:sea', label: 'Seafaring (best ships known)', kind: 'code', legend: [], palette: SEA_COLOURS, needs: 'seafaring' },
        { key: 'h:under', label: 'Share who live under the mountains', kind: 'value', ramp: 'heat', scale: 'linear', min: 0, max: 1, unit: 'share', needs: 'mining' },
        { key: 'h:mines', label: 'Mines being worked', kind: 'value', ramp: 'heat', scale: 'linear', min: 0, max: 1, unit: 'yield', needs: 'mining' },
        { key: 'h:wealth', label: 'Wealth of places', kind: 'value', ramp: 'heat', scale: 'linear', min: 0, max: 1, unit: 'poor ← wealth → rich', needs: 'economy' },
    ].map(l => ({ ...l, group: 'History', land: true, history: l.key.slice(2) }));

    const year = () => {
        if (following || !status?.frames.length) return null;
        return status.frames[Math.min(+$('timeline').value, status.frames.length - 1)];
    };
    const atYear = (first = '?') => year() === null ? '' : `${first}year=${year()}`;
    /** Which moment is shown: answers fetched for another are stale. */
    const moment = () => `${status.generation}:${year() ?? status.year}:${year() === null}`;
    const when = () => year() === null ? `year ${status.year.toLocaleString()} (now)` : `year ${year().toLocaleString()}`;
    const realmName = id => realmNames.get(id) ?? `realm ${id}`;

    async function command(body) {
        const response = await fetch('/api/history/control', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify(body) });
        const answer = await response.json();
        if (!response.ok) throw new Error(answer.error || response.statusText);
        apply(answer);
    }

    function apply(next) {
        const before = status;
        status = next;
        if (before && before.generation !== status.generation) {
            picks.clear(); names.clear(); happenings = []; listed = ''; network = { places: [], routes: [], ruins: [] }; charted = ''; following = true;
            realmsShown = []; realmKey = ''; borders = null; bordersKey = ''; faithsShown = []; faithKey = ''; panelKey = ''; seaKey = '';
            chosen(null);
            Extras.reset();
            for (const old of document.querySelectorAll('#readout .then, #readout .story')) old.remove();   // of another history
        }
        const started = status.year > 0 || status.frames.length > 0;
        $('play').textContent = status.playing ? 'Pause' : 'Play';
        $('timeline').max = Math.max(0, status.frames.length - 1);
        if (following) $('timeline').value = $('timeline').max;
        const shown = year() ?? status.year;
        const opening = status.loading?.what === 'open' ? status.loading : null;
        $('loadBar').hidden = !opening;
        if (opening) { $('loadBar').max = Math.max(1, opening.to); $('loadBar').value = opening.year; }
        if (opening) fromSave = true;
        else if (fromSave) { fromSave = false; savedYear = status.year; }      // (opened from a save: it is that save, nothing new to keep)
        $('year').textContent = opening ? `Loading saved history: year ${opening.year.toLocaleString()} of ${opening.to.toLocaleString()}`
            : status.starting ? 'Founding the first peoples…'
            : status.branching ? 'Replaying the years to branch from…'
            : !started ? 'Not started' : `Year ${shown.toLocaleString()}${following ? '' : ' (looking back)'}`
            + (status.playing && status.rate ? ` · ${status.rate} years a second` : '');
        const row = year() === null ? status.series.at(-1) : status.series.find(s => s.year === shown);
        $('totals').textContent = row ? `${status.species.map((n, i) => `${n} ${count(row.people[i])}`).join(' · ')}. `
            + `${Math.round(100 * row.farming_share)} % farm or herd; ${row.languages} languages; ${row.places ?? 0} settlements`
            + (kingdoms() ? `; ${row.realms ?? 0} realms` : '') + ` (year ${row.year}).` : '';
        $('historyError').textContent = status.error || '';
        peoples();
        chart();
        branches();
        return before;
    }

    /** The peoples of the history shown (a new history may leave some out). */
    function peoples() {
        const names = JSON.stringify(status.species);
        if (names === offeredPeoples) return;
        offeredPeoples = names;
        const wanted = $('who').value;
        $('who').replaceChildren(new Option('Everyone', -1), ...status.species.map((n, i) => new Option(n, i)));
        $('who').value = wanted !== '' && +wanted < status.species.length ? wanted : -1;      // ('': nothing yet)
    }

    const fantasy = () => [...document.querySelectorAll('#fantasy input:checked')].map(box => box.value);
    const restart = () => command({ action: 'reset', seed: Math.max(0, Math.trunc(+$('seed').value || 0)), ...($('fantasyRow').hidden ? {} : { fantasy: fantasy() }) });

    function chart() {
        const canvas = $('chart'), g = canvas.getContext('2d'), s = status.series;
        g.clearRect(0, 0, canvas.width, canvas.height);
        if (s.length < 2) return;
        const top = Math.max(...s.flatMap(r => r.people), 1), last = s.at(-1).year || 1;
        status.species.forEach((name, i) => {
            g.strokeStyle = `rgb(${codeColour(i + 1)})`; g.lineWidth = 1.5; g.beginPath();
            s.forEach((r, k) => g[k ? 'lineTo' : 'moveTo'](r.year / last * canvas.width, canvas.height - 2 - r.people[i] / top * (canvas.height - 4)));
            g.stroke();
        });
    }

    function branches() {
        const shown = $('branch'), other = $('other'), wanted = other.value;
        const others = status.branches.filter(b => b.id !== status.branch);
        const offer = JSON.stringify([status.branch, status.branches.map(b => [b.id, b.name])]);
        if (offer !== offered) {                  // rebuilt only when they change, or an open list would close
            offered = offer;
            shown.replaceChildren(...status.branches.map(b => new Option(b.name, b.id)));
            shown.value = status.branch;
            other.replaceChildren(...others.map(b => new Option(b.name, b.id)));
            const parent = status.branches.find(b => b.id === status.branch)?.parent;
            if (others.some(b => String(b.id) === wanted)) other.value = wanted;
            else if (others.length) other.value = others.some(b => b.id === parent) ? parent : others[0].id;
        }
        $('branchBox').hidden = !status.branches.length;
        $('compareRow').hidden = !others.length;
        $('drop').disabled = !others.length;
        $('queued').textContent = [...status.queued.map(c => `Waiting for year ${c.year}: ${forced(c)}.`),
            ...(status.voided ?? []).map(v => `Year ${v.year}: the ${forced(v.command)} came to nothing (${v.why}).`)].join(' ');
    }

    async function happened() {
        const key = `${status.generation}:${status.events}:${year() ?? status.year}:${year() === null}`;
        if (key === listed) return;
        happenings = status.events ? await get('/api/history/events' + (year() === null ? '' : `?year=${year()}`)) : [];
        listed = key;
        const worth = happenings.filter(telling);
        $('eventCount').textContent = happenings.length ? `(${worth.length} of ${happenings.length})` : '';
        $('eventList').replaceChildren(...worth.slice(-60).reverse().map(e => {
            const dead = e.effects?.deaths ? ` · ${count(e.effects.deaths)} dead` : '';
            const button = el('button', { type: 'button', textContent: `Year ${e.year}: ${e.name || spoken(e.type)} (${spoken(e.type)}, size ${e.size}, ${e.origin})${dead}` });
            button.style.borderLeftColor = MARKS[e.type] || '#fff';
            button.addEventListener('click', () => { const cell = nearest(e.lat, e.lon); read(cell).catch(report); });
            return el('li', {}, button);
        }));
        draw();
    }

    async function connections() {
        const key = `${status.generation}:${status.frames.length}:${year() ?? status.year}:${year() === null}`;
        if (key === charted) return;
        const [next, land] = await Promise.all([get('/api/history/network' + (year() === null ? '' : `?year=${year()}`)),
            get('/api/history/land' + (year() === null ? '' : `?year=${year()}`))]);
        network = next;
        landPicture = land.drowned.length || land.risen.length ? drawLand(land) : null;
        charted = key;
        draw();
    }

    function lines(g, sx, sy, points, perDegree) {
        for (let i = 1; i < points.length; i++) {
            if (apart(points[i][1], points[i - 1][1])) continue;       // across the map's edge
            g.moveTo(sx(points[i - 1][1], points[i - 1][0]), sy(points[i - 1][0]));
            g.lineTo(sx(points[i][1], points[i][0]), sy(points[i][0]));
        }
    }

    /** Roads and sea ways, the places on them, and the way a sickness went. */
    function towns(g, sx, sy, perDegree) {
        if ($('roads').checked) {
            // roads, short sea crossings, then the long lanes of sailing ships (2) and ocean-going ships (3)
            for (const [kind, colour, dash] of [['land', '#ffe9b8b0', []], ['sea', '#9fe8ffb0', [4, 3]], [2, LANES[2] + 'd0', [9, 4]], [3, LANES[3] + 'd0', [9, 4]]]) {
                const mine = r => typeof kind === 'number' ? r.lane === kind : !r.lane && r.sea === (kind === 'sea');
                g.strokeStyle = colour; g.setLineDash(dash);
                for (const [low, high, width] of [[0, 0.1, 0.5], [0.1, 0.3, 1], [0.3, Infinity, 1.8]]) {
                    g.beginPath(); g.lineWidth = width + (typeof kind === 'number' ? 0.7 : 0);
                    for (const r of network.routes) if (mine(r) && r.flow >= low && r.flow < high) lines(g, sx, sy, r.path, perDegree);
                    g.stroke();
                }
            }
            // the open-sea lanes settlers sailed lately, along their great circles over the water
            g.lineWidth = 1.2; g.setLineDash([2, 4]);
            for (const stage of [2, 3]) {
                g.strokeStyle = LANES[stage] + '90'; g.beginPath();
                for (const x of voyageLanes) if (x.stage === stage) lines(g, sx, sy, x.path ?? [x.a_at, x.b_at], perDegree);
                g.stroke();
            }
            g.setLineDash([]);
        }
        if ($('ruins').checked) {
            g.strokeStyle = '#ff8a7a'; g.lineWidth = 1.6;
            const size = Math.max(2.5, Math.min(5, perDegree / 2));
            for (const p of Lore.thin(network.ruins ?? [], { zoom: perDegree * 180 / $('map').height, detail: +$('detail').value, weight: p => p.size ?? p.people ?? 1 })) {
                const x = sx(p.at[1], p.at[0]), y = sy(p.at[0]);
                g.strokeStyle = p.drowned ? '#7fc4ff' : '#ff8a7a';           // drowned ruins: under the sea
                g.beginPath(); g.moveTo(x, y - size); g.lineTo(x + size, y); g.lineTo(x, y + size); g.lineTo(x - size, y); g.closePath(); g.stroke();
            }
            if (perDegree > 5) {
                g.font = 'italic 11px system-ui'; g.fillStyle = '#ffc4ba';
                for (const p of (network.ruins ?? []).filter(p => p.name)) label(g, p.name, sx(p.at[1], p.at[0]) + 6, sy(p.at[0]) + 12);
            }
        }
        if (!$('places').checked) return;
        // village, town, city and deep town marks (lore.js), a crown on each realm's seat; zoomed out, villages are specks
        const capitals = new Set(kingdoms() ? realmsShown.map(r => r.capital) : []);
        const canvas = $('map'), zoom = perDegree * 180 / canvas.height;
        const biggest = Lore.prominent(network.places, { capitals, realms: realmsShown, zoom, detail: +$('detail').value, at: p => {
            const x = sx(p.at[1], p.at[0]), y = sy(p.at[0]);
            return x < -20 || y < -20 || x > canvas.width + 20 || y > canvas.height + 20 ? null : [x, y];
        } });                                              // (the most important first, more as the view closes in: lore.js)
        g.fillStyle = '#fff'; g.strokeStyle = '#000a'; g.lineWidth = 1;
        for (const p of biggest) {
            const deep = (p.under ?? 0) >= Lore.DEEP, x = sx(p.at[1], p.at[0]), y = sy(p.at[0]);
            if (perDegree < 2.5 && p.size < Lore.TOWN && !deep && !capitals.has(p.id)) {
                g.beginPath(); g.arc(x, y, 1.2, 0, 2 * Math.PI); g.fill(); g.stroke();
            } else Lore.settlement(g, x, y + 3, p, capitals.has(p.id), 'night');
        }
        g.font = '11px system-ui';
        for (const p of biggest.filter(p => p.name).slice(0, Math.round(Math.min(120, 3 * perDegree)))) label(g, p.name, sx(p.at[1], p.at[0]) + 10, sy(p.at[0]) - 1);
    }

    function label(g, text, x, y) {
        g.lineWidth = 3; g.strokeStyle = '#000c';
        g.strokeText(text, x, y); g.fillText(text, x, y);
    }

    /** Realm borders (from the realm layer of the year shown) and the names of the larger realms at their capitals. */
    function realmOverlay(g, sx, sy, perDegree, names) {
        if (!kingdoms() || !$('realmLines').checked || bordersKey !== realmKey || !status) return;
        if (!names) { if (borders) worldImage(g, borders); return; }
        const at = new Map(network.places.map(p => [p.id, p.at]));
        const taken = [];
        const most = Math.max(6, Math.round(Math.min(40, 2 * perDegree)));
        for (const r of realmsShown.slice(0, most)) {
            const where = at.get(r.capital);
            if (!where || r.towns < 2 && perDegree < 4) continue;
            const size = Math.round(Math.min(16, 10 + 1.5 * Math.log10(Math.max(r.people, 1) / 1e4 + 1) + (r.towns >= 25 ? 3 : 0)));
            g.font = `600 ${size}px system-ui`;
            const text = r.name.toUpperCase(), width = g.measureText(text).width;
            const x = sx(where[1], where[0]) - width / 2, y = sy(where[0]) - 22;      // (above the capital's crowned mark)
            const box = [x - 2, y - size, x + width + 2, y + 3];
            if (taken.some(b => b[0] < box[2] && box[0] < b[2] && b[1] < box[3] && box[1] < b[3])) continue;
            taken.push(box);
            g.fillStyle = `rgb(${codeColour(r.id + 1).map(c => Math.round(0.45 * c + 140))})`;
            label(g, text, x, y);
            const how = realmHow(r);                            // regime and stance, small, under the name
            if (how && perDegree >= 2) {
                g.font = `italic ${Math.max(9, size - 4)}px system-ui`;
                const w2 = g.measureText(how).width, y2 = y + size - 1;
                const box2 = [sx(where[1], where[0]) - w2 / 2 - 2, y2 - size + 4, sx(where[1], where[0]) + w2 / 2 + 2, y2 + 3];
                if (!taken.some(b => b[0] < box2[2] && box2[0] < b[2] && b[1] < box2[3] && box2[1] < b[3])) {
                    taken.push(box2);
                    label(g, how, sx(where[1], where[0]) - w2 / 2, y2);
                }
            }
        }
    }

    /** "Monarchy, warlike": a realm's regime and (unless neutral) stance, as the realms list of the year shown has them. */
    function realmHow(r) {
        if (!r.regime_label) return '';
        return r.stance && r.stance !== 'neutral' && r.stance_label ? `${r.regime_label}, ${r.stance_label.toLowerCase()}` : r.regime_label;
    }

    /** Land under the sea since a sundering (deep blue) and sea risen to land (sandy), as a picture W × H. */
    function drawLand(land) {
        const code = new Map([...land.drowned.map(c => [c, 1]), ...land.risen.map(c => [c, 2])]);
        const image = new ImageData(W, H), d = image.data;
        for (let i = 0; i < W * H; i++) {
            const k = code.get(rasterCell[i]);
            if (k === 1 && rasterWater[i] !== 1) { d[4 * i] = 28; d[4 * i + 1] = 62; d[4 * i + 2] = 112; d[4 * i + 3] = 235; }
            else if (k === 2) { d[4 * i] = 196; d[4 * i + 1] = 168; d[4 * i + 2] = 112; d[4 * i + 3] = 235; }
        }
        const canvas = new OffscreenCanvas(W, H);
        canvas.getContext('2d').putImageData(image, 0, 0);
        return canvas;
    }

    /** Border pixels between different realms (and between a realm and unruled land), as a picture W × H. */
    function drawBorders(values) {
        const image = new ImageData(W, H), d = image.data;
        const code = c => { const v = values[c]; return v > 0 ? v : 0; };
        const mark = i => { d[4 * i] = 12; d[4 * i + 1] = 12; d[4 * i + 2] = 14; d[4 * i + 3] = 235; };
        for (let y = 0; y < H; y++) {
            for (let x = 0; x < W; x++) {
                const i = y * W + x;
                if (rasterWater[i] === 1) continue;
                const a = code(rasterCell[i]);
                for (const j of y < H - 1 ? [y * W + (x + 1) % W, i + W] : [y * W + (x + 1) % W]) {
                    if (rasterWater[j] === 1) continue;
                    const b = code(rasterCell[j]);
                    if (a !== b) { mark(i); mark(j); }
                }
            }
        }
        const canvas = new OffscreenCanvas(W, H);
        canvas.getContext('2d').putImageData(image, 0, 0);
        return canvas;
    }

    // small happenings in empty country are most of the log: left out unless asked for
    /** The events whose rings are drawn: the worst first, more as the view closes in (the same slider as the settlements). */
    const ringEvents = perDegree => Lore.thin(happenings.filter(telling), { zoom: perDegree * 180 / $('map').height, detail: +$('detail').value,
        weight: e => (e.effects?.deaths ?? 0) + 1000 * (e.size ?? 1) + (e.radius_km ?? 0) });
    const telling = e => $('minor').checked || e.origin !== 'chance' || e.size >= 3 || (e.effects?.deaths ?? 0) >= 100;

    function nearest(lat, lon) {
        const x = Math.min(W - 1, Math.max(0, Math.floor((lon + 180) / 360 * W))), y = Math.min(H - 1, Math.max(0, Math.floor((90 - lat) / 180 * H)));
        return rasterCell[y * W + x];
    }

    /** Rings for what happened in the half century before the year shown. */
    function overlay(g, sx, sy, perDegree) {
        if (!status) return;
        if (!current?.layer.history) {                      // on any other colouring: the realms, if asked for
            realmOverlay(g, sx, sy, perDegree, false); realmOverlay(g, sx, sy, perDegree, true);
            return;
        }
        const shown = year() ?? status.year;
        if (landPicture) worldImage(g, landPicture);
        realmOverlay(g, sx, sy, perDegree, false);
        towns(g, sx, sy, perDegree);
        realmOverlay(g, sx, sy, perDegree, true);
        for (const e of $('marks').checked ? ringEvents(perDegree) : []) {
            if (e.path && e.year <= shown && (e.ended ?? shown) >= shown - 50) {
                g.strokeStyle = MARKS.plague; g.lineWidth = 2; g.beginPath();
                for (const hop of e.path) if (hop.from_at && (hop.year ?? e.year) <= shown) lines(g, sx, sy, [hop.from_at, hop.settlement_at], perDegree);
                g.stroke();
            }
            if (e.year > shown || (e.ended ?? e.year) < shown - 50) continue;
            const radius = Math.max(5, (e.radius_km || 100) / 111 * perDegree);
            g.strokeStyle = MARKS[e.type] || '#fff'; g.lineWidth = 2;
            g.beginPath(); g.arc(sx(e.lon, e.lat), sy(e.lat), radius, 0, 2 * Math.PI); g.stroke();
        }
        if ($('marks').checked) Extras.marks(g, sx, sy, perDegree);          // hazards, plagues and famines (annals)
        drawLore(g, sx, sy, perDegree);                                     // wars, unrest and migration
    }

    // ── wars, unrest and migration on the map, and the people of a place (shared with the realm map: lore.js) ──
    // Hazards, plague and famine have their rings already (Extras.marks); these add the wars of the last 50 years
    // between the realms' capitals, badges for battles, towns taken, risings and fallen realms, and arrows showing
    // which way each people has moved since the frame before.
    const POLITICAL = new Set(['battle', 'taken', 'rising', 'unrest', 'coup', 'realm_fell', 'succession_crisis', 'bankruptcy']);
    let lore = { key: '', marks: null, migration: null, drawn: [] };

    async function loreNow() {
        if (!status?.frames.length) { lore = { key: '', marks: null, migration: null, drawn: [] }; return; }
        const frames = status.frames, shownYear = year() ?? frames[frames.length - 1];
        const key = `${status.generation}:${shownYear}`;
        if (key !== lore.key) lore = { key, marks: null, migration: null, drawn: [] };
        if (kingdoms() && $('warMarks').checked && !lore.marks) {
            const got = await get('/api/history/marks?year=' + shownYear);
            if (lore.key !== key) return;
            lore.marks = Lore.gather({ ...got, troubles: got.troubles.filter(t => POLITICAL.has(t.kind)) });
        }
        if ($('migration').checked && !lore.migration) {
            const i = frames.indexOf(shownYear), n = status.species.length;
            let found = [];
            if (i > 0) {
                const layer = (k, y) => get(`/api/history/layer?key=headcount&species=${k}&year=${y}`, Float32Array);
                const each = y => Promise.all([...Array(n).keys()].map(k => layer(k, y)));
                const [now, before] = await Promise.all([each(shownYear), each(frames[i - 1])]);
                if (lore.key !== key) return;
                found = Lore.migration(now, before, lats, lons);
            }
            lore.migration = found;
        }
        draw();
    }

    function drawLore(g, sx, sy, perDegree) {
        lore.drawn = [];
        if ($('migration').checked && lore.migration?.length) {
            const level = lore.migration.find(l => l.deg * perDegree <= 120) ?? lore.migration[lore.migration.length - 1];
            for (const a of level.arrows) {
                const len = Math.hypot(a.dlat, a.dlon) || 1;
                const length = Math.max(14, Math.min(0.85, 0.35 + a.strength * 3) * level.deg * perDegree);
                Lore.arrow(g, sx(a.lon, a.lat), sy(a.lat), a.dlon / len, -a.dlat / len, length,
                           Lore.PEOPLE_COLOURS[a.species % Lore.PEOPLE_COLOURS.length], Math.min(0.95, 0.55 + a.strength * 3), true);
            }
        }
        if (!lore.marks || !$('warMarks').checked) return;
        const zoom = perDegree * 180 / $('map').height, detail = +$('detail').value;
        for (const w of Lore.thin(lore.marks.pairs, { zoom, detail, weight: Lore.warWeight })) {
            let blon = w.b_at[1];
            if (blon - w.a_at[1] > 180) blon -= 360; else if (w.a_at[1] - blon > 180) blon += 360;   // the short way round
            const mlon = ((w.a_at[1] + blon) / 2 + 540) % 360 - 180, mlat = (w.a_at[0] + w.b_at[0]) / 2;
            const going = w.ended === null;
            g.save();
            g.globalAlpha = going ? 1 : 0.6;
            if (!apart(w.a_at[1], w.b_at[1])) {                  // (a line across the map's edge is left out)
                g.strokeStyle = going ? 'rgba(255,110,90,0.8)' : 'rgba(255,110,90,0.5)'; g.lineWidth = going ? 1.8 : 1.2; g.setLineDash([6, 4]);
                g.beginPath(); g.moveTo(sx(w.a_at[1], w.a_at[0]), sy(w.a_at[0])); g.lineTo(sx(w.b_at[1], w.b_at[0]), sy(w.b_at[0])); g.stroke(); g.setLineDash([]);
            }
            Lore.badge(g, 'swords', sx(mlon, mlat), sy(mlat), going ? 10.5 : 8.5, w.list.length, going);
            g.restore();
            lore.drawn.push({ war: w, at: [sx(mlon, mlat), sy(mlat)] });
        }
        const clusters = [];
        for (const t of Lore.thin(lore.marks.groups, { zoom, detail, weight: Lore.troubleWeight })) {
            const x = sx(t.at[1], t.at[0]) + 11, y = sy(t.at[0]) - 14;
            const near = clusters.find(c => Math.hypot(c.x - x, c.y - y) < 18);
            if (near) near.list.push(...t.list); else clusters.push({ x, y, list: [...t.list] });
        }
        for (const c of clusters) {
            c.list.sort((a, b) => (b.dead ?? 0) - (a.dead ?? 0) || b.year - a.year);
            Lore.badge(g, Lore.TROUBLE_KIND[c.list[0].kind], c.x, c.y, 8.5, c.list.length, c.list.some(e => (e.dead ?? 0) >= 1000));
            lore.drawn.push({ troubles: c.list, at: [c.x, c.y] });
        }
    }

    /** Five people of the 2° stretch of land round a cell, into `box`. */
    async function meetPeople(cell, box, button) {
        const deg = 2, lat0 = 90 - Math.floor((90 - lats[cell]) / deg) * deg, lon0 = -180 + Math.floor((lons[cell] + 180) / deg) * deg;
        button.disabled = true;
        box.textContent = year() === null ? 'Finding the people here…'
            : `Looking back to the year ${year().toLocaleString()}… (the first look at a past year replays the history to it, which can take half a minute)`;
        try {
            const s = await get(`/api/history/society?lat=${lat0}&lon=${lon0}&deg=${deg}` + atYear('&'));
            box.innerHTML = Lore.societyHtml(s, deg, false);
        } catch (error) {
            box.textContent = `Could not find them: ${error.message}`;
        } finally {
            button.disabled = false;
        }
    }

    function trigger(cell) {
        const event = { type: $('kind').value, size: +$('size').value };
        if (event.type === 'sundering') event.how = $('how').value;
        if (cell !== null) event.cell = cell;
        const body = { action: 'trigger', event };
        if (year() !== null) body.year = year() + 1;       // looking back: this starts a branch
        return command(body).then(refresh).catch(report);
    }

    function aim(on) {
        aiming = on;
        $('aim').textContent = on ? 'Click the map… (cancel)' : 'Pick a place';
        $('map').classList.toggle('aiming', on);
    }

    /** True if the click on the map was ours: aiming an event, or a war or unrest badge (screen x, y). */
    function clicked(cell, x, y) {
        const hit = !aiming && x !== undefined ? lore.drawn.find(d => Math.hypot(d.at[0] - x, d.at[1] - y) < 15) : null;
        if (hit) { $('readout').innerHTML = `<div class="then lore">${Lore.describe(hit)}</div>`; return true; }
        if (!aiming) return false;
        aim(false);
        trigger(cell);
        return true;
    }

    async function comparison() {
        const box = $('comparison');
        if ($('compareRow').hidden) { box.textContent = ''; return; }
        const query = new URLSearchParams({ other: $('other').value });
        if (year() !== null) query.set('year', year());
        const c = await get('/api/history/compare?' + query);
        const sum = list => list.reduce((a, b) => a + b, 0);
        const k = c.kingdoms;
        const realmsDiffer = k && (k.only_here_count || k.only_there_count
            || k.realms[0] !== k.realms[1] || k.wars[0] !== k.wars[1]);
        const lines = [];
        if (c.same_people && !realmsDiffer) lines.push(`Year ${c.year}: the two are identical.`);
        else {
            lines.push(`Year ${c.year}: ${count(sum(c.people[0]))} people here, ${count(sum(c.people[1]))} there `
                + `(${c.languages[0]} and ${c.languages[1]} languages); ${c.only_here.length} happenings only here, ${c.only_there.length} only there.`);
            if (k) lines.push(`Kingdoms: ${k.realms[0]} realms here, ${k.realms[1]} there; ${k.wars[0]} wars under way here, `
                + `${k.wars[1]} there; ${k.only_here_count} notable deeds only here, ${k.only_there_count} only there.`);
        }
        const tell = (title, list) => {
            if (!list?.length) return;
            const head = document.createElement('strong');
            head.textContent = title;
            const items = document.createElement('ul');
            for (const x of list.slice(-6)) {
                const li = document.createElement('li');
                li.textContent = `${x.year}: ${x.text}`;
                items.append(li);
            }
            parts.push(head, items);
        };
        const parts = lines.map(text => { const p = document.createElement('div'); p.textContent = text; return p; });
        if (k && realmsDiffer) { tell('Only here (latest):', k.only_here); tell('Only there (latest):', k.only_there); }
        box.replaceChildren(...parts);
    }

    async function refresh() {
        if (busy) return;
        busy = true;
        try {
            const answer = await get('/api/history/status');
            apply(answer);
            // (what was last painted is remembered here: a command's own answer has already been applied)
            const now = `${status.generation}:${status.year}:${status.frames.length > 0}`;
            const moved = now !== painted, switched = painted.split(':')[0] !== String(status.generation);
            const waiting = $('layer').value.startsWith('h:') && current?.layer.key !== $('layer').value;    // chosen before there was anything to show
            if (status.frames.length && (waiting || (moved && (following || switched) && current?.layer.history))) await show();
            if (status.frames.length) { painted = now; await connections(); }
            if (status.frames.length) { await happened(); await comparison(); }
            else { $('eventList').replaceChildren(); $('eventCount').textContent = ''; $('comparison').textContent = ''; }
            await moments();
        } catch (error) {
            $('historyError').textContent = error.message;
        } finally {
            busy = false;
            clearTimeout(timer);
            timer = setTimeout(refresh, status?.playing || status?.starting || status?.branching ? 1200 : 4000);
        }
    }

    /** Bring the kingdoms, seafaring and the realms panel to the moment shown. */
    async function moments() {
        if (!status?.frames.length) {
            offeredRealms = ''; realmsShown = []; offerRealms(); chosen(null);
            $('realmTable').replaceChildren(); $('realmDetail').replaceChildren(); $('faithTable').replaceChildren(); $('chronicleList').replaceChildren();
        }
        await woodsNow();
        await realmsNow();
        await seaView();
        await panel();
        await Extras.moments({ status, year: year(), moment: moment() });
        await loreNow();
    }

    /** What a history layer needs before it is painted: its address and its legend. */
    async function prepare(layer) {
        if (!status?.frames.length) throw new Error('no history yet: press Play');
        const query = new URLSearchParams({ key: layer.history, species: $('who').value });
        if (year() !== null) query.set('year', year());
        layer = { ...layer };
        if (layer.history === 'difference') {
            if ($('compareRow').hidden) throw new Error('there is no other branch yet: force an event in a past year, or press Fork here');
            query.set('other', $('other').value);
        }
        if (layer.history === 'species') layer.legend = ['', ...status.species];
        if (layer.history === 'farmed_since') layer.max = Math.max(100, year() ?? status.year);
        if (layer.history === 'language') {
            const list = await get('/api/history/languages' + (year() === null ? '' : `?year=${year()}`));
            layer.legend = [''];
            for (const x of list) { layer.legend[x.id + 1] = `${x.name} (${count(x.speakers)})`; names.set(x.id, x.name); }
            layer.most = new Set(list.slice(0, 24).map(x => x.id + 1));
        }
        if (layer.history === 'realm') {
            const list = await get('/api/history/realms' + atYear());
            layer.legend = [''];
            for (const r of list) { layer.legend[r.id + 1] = `${r.name} (${r.title})`; realmNames.set(r.id, r.name); }
            layer.most = new Set(list.slice(0, 24).map(r => r.id + 1));
            layer.mostNote = 'The most peopled realms are listed.';
            layer.empty = `No realm stands in ${when()}.`;
        }
        if (layer.history === 'regime') {
            const data = await get('/api/history/regimes' + atYear());
            layer.legend = [''];
            for (const r of data.regimes ?? []) if (r.now) layer.legend[r.code] = `${r.label} (${r.title}): ${r.now} ${r.now === 1 ? 'realm' : 'realms'}`;
            layer.most = new Set((data.regimes ?? []).filter(r => r.now).map(r => r.code));
            layer.mostNote = 'The regimes of the realms standing in the year shown.';
            layer.empty = `No realm stands in ${when()}.`;
            return { address: '/api/history/regime_layer' + atYear(), layer };
        }
        if (layer.history === 'faith') {
            const list = (await get('/api/history/faiths' + atYear())).filter(f => f.ended === null).sort((a, b) => b.towns - a.towns);
            layer.legend = [''];
            for (const f of list) layer.legend[f.id + 1] = `${f.name}, of the ${f.worships}`;
            layer.most = new Set(list.slice(0, 24).map(f => f.id + 1));
            layer.mostNote = 'The faiths held in the most towns are listed. Land shows the faith of the town it trades with.';
            layer.empty = `No faith is held in ${when()}.`;
        }
        if (layer.history === 'wealth') return { address: '/api/history/wealth' + atYear(), layer: { ...layer, note: 'The wealth of the place whose hinterland the land lies in.' } };
        if (layer.history === 'sea') {
            const info = await get('/api/history/seafaring' + atYear());
            layer.legend = info.stages ?? [];
            layer.note = 'The best ships known to the people living there.';
        }
        return { address: '/api/history/layer?' + query, layer };
    }

    /** The town or ruin whose marker is nearest a click, if one is near enough. */
    function settlementAt(at) {
        if (!at) return null;
        let best = null, distance = at.reach;
        const squeeze = Math.max(0.05, Math.cos(at.lat * Math.PI / 180));
        const candidates = [...($('places').checked ? network.places : []), ...($('ruins').checked ? network.ruins ?? [] : [])];
        for (const p of candidates) {
            let dlon = Math.abs(p.at[1] - at.lon);
            if (dlon > 180) dlon = 360 - dlon;
            const d = Math.hypot(p.at[0] - at.lat, dlon * squeeze);
            if (d <= distance) { best = p; distance = d; }
        }
        return best;
    }

    /** The region round the clicked place, as the shown history has it in the year shown, saved by the browser. */
    async function pack() {
        const note = $('packNote'), button = $('pack');
        if (picked < 0) { note.textContent = 'Click a place on the map first.'; return; }
        if (!status?.frames.length) { note.textContent = 'There is no history yet: press Play.'; return; }
        button.disabled = true;
        note.textContent = 'Writing the pack…';
        try {
            const info = await get('/api/cell?id=' + picked);
            const reply = await fetch(`/api/history/export?lat=${info.lat}&lon=${info.lon}&radius=${encodeURIComponent($('packRadius').value)}` + atYear('&'));
            if (!reply.ok) throw new Error((await reply.json()).error);
            const name = /filename="([^"]+)"/.exec(reply.headers.get('Content-Disposition') ?? '')?.[1] ?? 'region.zip';
            const link = el('a', { href: URL.createObjectURL(await reply.blob()), download: name });
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 60000);
            note.textContent = `Saved ${name} with your browser's downloads.`;
        } catch (error) {
            note.textContent = `No pack: ${error.message}`;
        } finally {
            button.disabled = false;
        }
    }

    async function place(cell, at = null) {
        if (!status?.frames.length) return null;
        const info = await get('/api/history/place?cell=' + cell + atYear('&'));
        const hit = settlementAt(at)?.id ?? info.town?.id;
        const told = hit === undefined ? null : await story(hit).catch(error => el('p', { textContent: `No story for this place: ${error.message}` }));
        if (info.drowned) {
            const box = el('div', { className: 'then' });
            if (told) box.append(told);
            box.append(el('h2', { textContent: `Year ${info.year}` }), el('p', { textContent: 'This land lies under the sea: it sank in a sundering.' }));
            box.dataset.ground = `under the sea in year ${info.year} (sunk in a sundering)`;
            return box;
        }
        if (info.risen) {
            const box = el('div', { className: 'then' });
            if (told) box.append(told);
            box.append(el('p', { textContent: 'Land risen from the sea in a sundering: it joins the shores on either side.' }));
            box.dataset.ground = 'land risen from the sea in a sundering';
            return box;
        }
        if (!info.land) return told;
        const box = el('div', { className: 'then' });
        if (told) box.append(told);
        box.append(el('h2', { textContent: `Year ${info.year}` }));
        if (!info.groups.length) box.append(el('p', { textContent: 'Nobody lives here.' }));
        for (const g of info.groups) {
            const lines = [`${g.species}: ${g.people.toLocaleString()} people, ${Math.round(100 * g.farming)} % farming or herding.`,
                `Speaking ${g.language_name ?? 'an unrecorded tongue'}.`];
            const p = g.place_name;
            if (p) lines.push(`They call it ${p.name} (“${p.meaning}”), named in year ${p.given} in ${p.language} as ${p.original}.`);
            box.append(el('p', { textContent: lines.join(' ') }));
            const button = el('button', { type: 'button', textContent: `Compare ${g.language_name ?? 'this language'}` });
            button.addEventListener('click', () => { picks.add(g.language); open(); });
            box.append(button);
        }
        if (info.town) {
            const mark = network.places.find(p => p.id === info.town.id), capital = realmsShown.some(r => r.capital === info.town.id);
            const kind = mark ? Lore.kindOf(mark) : 'settlement';
            box.append(el('p', { textContent: `The ${kind} of ${info.town.name}${capital ? ', seat of its realm' : ''}, ${count(info.town.size)} people`
                + (mark?.under > 0.05 ? `, ${Math.round(100 * mark.under)} % living under the mountain.` : '.') }));
        }
        if (info.magic > 0) box.append(el('p', { textContent: `Magic ${Math.round(100 * info.magic)} %, strain ${Math.round(100 * info.strain)} %.` }));
        if (info.farmed_since !== null) box.append(el('p', { textContent: `Farming reached here in year ${info.farmed_since}.` }));
        if (info.seafaring) box.append(el('p', { textContent: `Best ships known here: ${info.seafaring}.` }));
        for (const line of info.mining ?? []) box.append(el('p', { textContent: line }));
        if (info.groups.length) {                       // five people of the land round here, with their faces
            const meet = el('button', { type: 'button', textContent: 'Meet the people here' }), folk = el('div', { className: 'society' });
            meet.addEventListener('click', () => meetPeople(cell, folk, meet));
            box.append(meet, folk);
        }
        return box;
    }

    /** A town's or ruin's story as of the year shown: for a ruin, why it fell first. */
    async function story(id) {
        const s = await get(`/api/history/story?settlement=${id}` + atYear('&'));
        const t = s.settlement, ruin = t.abandoned !== null && t.abandoned !== undefined;
        const name = t.name || 'an unnamed settlement';
        const box = el('div', { className: 'story' });
        box.append(el('h2', { textContent: ruin ? `Ruins of ${name}` : name }));
        const facts = [ruin ? `Abandoned in year ${t.abandoned}.` : `${count(t.size)} people in year ${s.year}.`, `Founded in year ${t.founded}.`];
        if (t.drowned) facts.push(t.drowned.rose === null ? `Its ruins lie under the sea, drowned in year ${t.drowned.year}.`
            : `Drowned in year ${t.drowned.year}, its ruins rose from the sea again in year ${t.drowned.rose}.`);
        if (t.meaning) facts.push(`The name means “${t.meaning}”${t.language ? ` in ${t.language}` : ''}.`);
        if (!ruin && t.realm !== null && t.realm !== undefined) facts.push(`Part of ${realmName(t.realm)}.`);
        if (!ruin && t.faith !== null && t.faith !== undefined) facts.push(`It keeps the ${faithName(t.faith)} faith.`);
        box.append(el('p', { textContent: facts.join(' ') }));
        if (!ruin) {
            const plan = el('a', { href: `/town?id=${t.id}${atYear('&')}`, textContent: 'Draw its town plan' });
            plan.dataset.page = 'town';
            box.append(el('p', {}, plan));
        }
        if (!ruin) { try { const lines = await Extras.placeLines(t.id, atYear('&')); if (lines) box.append(lines); } catch (error) { /* no economy for this place */ } }
        if (ruin) {
            box.append(el('h3', { textContent: 'Why it lies in ruins' }));
            box.append(el('p', { className: 'why', textContent: s.why?.text ?? (s.kingdoms ? 'No cause was recorded.' : 'Causes are kept only when kingdoms are switched on in the scenario.') }));
        }
        box.append(el('h3', { textContent: `Its story to year ${s.year}` }));
        box.append(el('ol', { className: 'told' }, ...s.story.map(line => el('li', {}, el('b', { textContent: `Year ${line.year}` }), line.text))));
        if (!s.story.length) box.lastChild.append(el('li', { textContent: 'Nothing is recorded yet.' }));
        if (!ruin && kingdoms()) chosen({ id: t.id, name });
        return box;
    }

    const faithName = id => faithsShown.find(f => f.id === id)?.name ?? `faith ${id}`;

    /** The town chosen for a prophet. */
    function chosen(town) {
        chosenTown = town;
        $('prophet').disabled = !town;
        $('prophetTown').textContent = town ? `Chosen town: ${town.name}.` : 'Click a town on the map to choose where a prophet appears.';
    }

    const townName = id => [...network.places, ...(network.ruins ?? [])].find(p => p.id === id)?.name ?? (chosenTown?.id === id ? chosenTown.name : `town ${id}`);
    const forced = c => c.type === 'unrest' ? `unrest in ${realmName(c.realm)}`
        : c.type === 'war' ? `${realmName(c.realm)} makes war on ${realmName(c.against)}`
        : c.type === 'prophet' ? `a prophet in ${townName(c.settlement)}` : spoken(c.type);

    /** The woods cleared by the year shown, for the natural-colour map and the tooltip. */
    async function woodsNow() {
        const key = status?.frames.length ? moment() : '';
        if (key === woodsKey) return;
        const values = key ? await get('/api/history/layer?key=cleared' + atYear('&'), Float32Array) : null;
        if (key && key !== moment()) return;                    // the year moved meanwhile: the next turn fetches it
        woodsKey = key;
        setFelled(values);
    }

    // ── kingdoms ──
    /** The realms (and their borders) of the year shown, for the map, the choices and the panel. */
    async function realmsNow() {
        if (!kingdoms() || !status?.frames.length) return;
        const key = moment();
        if (key !== realmKey) {
            const list = await get('/api/history/realms' + atYear());
            for (const r of list) realmNames.set(r.id, r.name);
            if (key !== moment()) return;                       // the year moved meanwhile: the next turn fetches it
            realmsShown = list; realmKey = key;
            offerRealms();
        }
        if (key !== faithKey) {
            const list = await get('/api/history/faiths' + atYear());
            if (key !== moment()) return;
            faithsShown = list; faithKey = key;
        }
        if ($('realmLines').checked && bordersKey !== key) {
            const values = await get('/api/history/layer?key=realm' + atYear('&'), Float32Array);
            if (key !== moment()) return;
            borders = drawBorders(values); bordersKey = key;
            draw();
        }
    }

    function offerRealms() {
        const offer = JSON.stringify(realmsShown.map(r => [r.id, r.name, r.title]));
        if (offer === offeredRealms) return;                    // rebuilt only when they change, or an open list would close
        offeredRealms = offer;
        for (const [id, fallback] of [['realmA', 0], ['realmB', 1]]) {
            const select = $(id), wanted = select.value;
            select.replaceChildren(...realmsShown.map(r => new Option(`${r.name} (${r.title})`, r.id)));
            if (realmsShown.some(r => String(r.id) === wanted)) select.value = wanted;
            else if (realmsShown.length > fallback) select.value = realmsShown[fallback].id;
        }
        const other = realmsShown.find(r => String(r.id) !== $('realmA').value);
        if ($('realmB').value === $('realmA').value && other) $('realmB').value = other.id;
        $('unrest').disabled = !realmsShown.length;
        $('war').disabled = realmsShown.length < 2;
    }

    function force(event) {
        const body = { action: 'trigger', event };
        if (year() !== null) body.year = year() + 1;           // looking back: this starts a branch
        return command(body).then(refresh).catch(report);
    }

    // ── the realms panel ──
    function tab(name) {
        for (const button of document.querySelectorAll('#kingdoms .tabs button')) button.classList.toggle('on', button.dataset.tab === name);
        for (const id of ['realmsTab', 'faithsTab', 'chronicleTab']) $(id).hidden = id !== name;
        panelKey = '';
        return panel();
    }

    async function panel() {
        if ($('kingdoms').hidden || !status) return;
        if (!status.frames.length) { $('kingdomYear').textContent = 'No history yet: press Play.'; return; }
        const key = `${moment()}:${openRealm}:${$('chronicleRealm').value}:${document.querySelector('#kingdoms .tabs .on')?.dataset.tab}`;
        if (key === panelKey) return;
        await realmsNow();
        const shown = moment();
        $('kingdomYear').textContent = year() === null ? `As things stand now, in year ${status.year.toLocaleString()}.`
            : `As things stood in year ${year().toLocaleString()}. Slide the timeline to the end for the present.`;
        if (!$('realmsTab').hidden) await realmTable();
        if (!$('faithsTab').hidden) faithTable();
        if (!$('chronicleTab').hidden) await chronicle();
        if (shown === moment()) panelKey = key;
    }

    function realmTable() {
        const table = $('realmTable');
        const head = el('tr', {}, ...['Realm', 'Ruler', 'Faith', 'Towns', 'People', 'Unrest'].map(t => el('th', { textContent: t })));
        const rows = realmsShown.map(r => {
            const swatch = el('i'); swatch.style.background = `rgb(${codeColour(r.id + 1).map(Math.round)})`;
            const row = el('tr', { className: 'pick' + (r.id === openRealm ? ' chosen' : '') },
                el('td', {}, swatch, `${r.name}, ${r.title} of ${status.species[r.species] ?? 'people'}`, r.regime_label ? el('small', { textContent: ` (${r.regime_label}${r.stance && r.stance !== 'neutral' ? `, ${r.stance_label}` : ''})` }) : ''),
                el('td', { textContent: (r.ruler ? `${r.ruler_title ? r.ruler_title + ' ' : ''}${r.ruler.name}` : 'none') }),
                el('td', { textContent: r.faith !== null && r.faith >= 0 ? faithName(r.faith) : 'none' }),
                el('td', { className: 'n', textContent: r.towns }),
                el('td', { className: 'n', textContent: count(r.people) }),
                el('td', { className: 'n', textContent: unrest(r.unrest) }));
            row.addEventListener('click', () => { openRealm = r.id; panel().catch(report); });
            return row;
        });
        table.replaceChildren(head, ...rows);
        if (!rows.length) table.append(el('tr', {}, el('td', { textContent: `No realm stands in ${when()}.` })));
        return openRealm === null ? $('realmDetail').replaceChildren(el('p', { textContent: 'Click a realm for its rulers, wars and chronicle.' })) : realmDetail(openRealm);
    }

    const CAME = { founder: 'founder', heir: 'heir', child: 'a child heir', chosen: 'chosen after a crisis', usurper: 'usurper' };
    const WENT = { 'old age': 'died of old age', natural: 'died', plague: 'died of plague', battle: 'fell in battle', overthrown: 'overthrown', 'realm fell': 'lost the realm' };
    const PEACE = { ended: 'it ended', 'no front': 'it petered out', conquered: 'ended in conquest', peace: 'ended in peace', fell: 'ended when a side fell' };
    const FELL = { conquered: 'conquered', collapse: 'it fell apart', dwindled: 'it dwindled away' };
    const word = (table, key) => table[key] ?? spoken(String(key));
    const unrest = v => v >= 1 ? 'rising' : v >= 0.6 ? 'high' : v >= 0.3 ? 'some' : 'calm';

    async function realmDetail(id) {
        const [r, told] = await Promise.all([get(`/api/history/realm?id=${id}` + atYear('&')),
            get(`/api/history/chronicle?realm=${id}` + atYear('&'))]);
        realmNames.set(r.id, r.name);
        const box = $('realmDetail');
        box.replaceChildren(el('h2', { textContent: `${r.name}, ${r.title}` }));
        const facts = [];
        if (r.founded > r.year) facts.push(`It had not yet risen in year ${r.year}; it rose in year ${r.founded}.`);
        else {
            facts.push(`Founded in year ${r.founded} by ${status.species[r.species] ?? 'people'}${r.language ? ` speaking ${r.language}` : ''}${r.meaning ? `; the name means “${r.meaning}”` : ''}.`);
            if (r.ended !== null) facts.push(`It came to an end in year ${r.ended}${r.end ? ` (${word(FELL, r.end)})` : ''}.`);
            else facts.push(`Capital: ${r.capital_name ?? 'an unnamed town'}. ${r.towns} towns, ${count(r.people)} people; unrest ${unrest(r.unrest)}.`);
        }
        box.append(el('p', { textContent: facts.join(' ') }));
        if (r.regime && r.founded <= r.year) {            // regime, stance and money as they stood in the year shown
            const money = el('dl', { className: 'economy' });
            const add = (k, v) => money.append(el('dt', { textContent: k }), el('dd', { textContent: v }));
            const coin = v => `${Math.round(v).toLocaleString()} coin`;
            add('Regime', `${r.regime_label}; the ruler is a ${r.ruler_title}`);
            add('Stance', r.stance_label);
            if (r.treasury !== undefined) {
                add('Treasury', r.treasury < 0 ? `in debt by ${coin(-r.treasury)}` : coin(r.treasury) + (r.treasury_years !== null ? ` (${r.treasury_years} years of income)` : ''));
                add('Income', `${coin(r.income_year)} a year`);
                add('Debt limit', coin(r.debt_limit));
                if (r.bankrupt) add('Bankrupt', 'yes: most of its debt was repudiated');
                const flows = Object.entries(r.flows ?? {}).filter(([, v]) => Math.abs(v) >= 1).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 5);
                if (flows.length) add('Biggest flows', flows.map(([k, v]) => `${k} ${v < 0 ? '−' : '+'}${Math.round(Math.abs(v)).toLocaleString()}`).join(', '));
            }
            const log = (r.regime_log ?? []).map(([y, k]) => `${y}: ${k}`);
            if (log.length > 1) add('Regimes so far', log.join(', '));
            box.append(money);
        }
        if (r.emblem) {                                   // its arms as they stood, drawn by the server (histsim/emblems.py)
            const pic = el('div', { className: 'emblemPic' });
            pic.innerHTML = r.emblem.svg;
            box.append(el('h3', { textContent: 'Arms' }), el('div', { className: 'emblem' }, pic, el('div', {},
                el('p', { className: 'blazon', textContent: r.emblem.blazon }),
                el('ol', { className: 'told' }, ...[...r.emblem.story].reverse().map(s =>
                    el('li', {}, el('b', { textContent: `Year ${s.year}` }), ` ${s.text}`))))));
        }
        box.append(el('h3', { textContent: 'Rulers' }), el('ol', {}, ...r.rulers.map(x => el('li', {
            textContent: `${x.full_name}: ${x.crowned}–${x.died ?? (r.ended !== null ? '?' : 'now')}${x.how ? `, ${word(CAME, x.how)}` : ''}${x.end ? `; ${word(WENT, x.end)}` : ''}.` }))));
        if (!r.rulers.length) box.lastChild.append(el('li', { textContent: 'None yet.' }));
        box.append(el('h3', { textContent: 'Wars' }), el('ol', {}, ...[...r.wars].reverse().map(w => {
            const other = w.a === r.id ? w.b_name : w.a_name, side = w.a === r.id ? 'against' : 'attacked by';
            return el('li', { textContent: `${w.began}–${w.ended ?? 'going on'}: ${side} ${other}${w.outcome ? `; ${word(PEACE, w.outcome)}` : ''}${w.dead ? `, about ${count(w.dead)} dead` : ''}.` });
        })));
        if (!r.wars.length) box.lastChild.append(el('li', { textContent: 'None.' }));
        box.append(el('h3', { textContent: `Its chronicle to year ${year() ?? status.year}, newest first` }),
            el('ol', { className: 'told' }, ...[...told].reverse().map(line => el('li', {}, el('b', { textContent: `Year ${line.year}` }), line.text))));
        if (!told.length) box.lastChild.append(el('li', { textContent: 'Nothing is recorded yet.' }));
    }

    function faithTable() {
        const head = el('tr', {}, ...['Faith', 'Worships', 'Arose', 'Prophet', 'Towns'].map(t => el('th', { textContent: t })));
        const list = [...faithsShown].sort((a, b) => (a.ended !== null) - (b.ended !== null) || b.towns - a.towns || a.id - b.id);
        const rows = list.map(f => {
            const swatch = el('i'); swatch.style.background = `rgb(${codeColour(f.id + 1).map(Math.round)})`;
            return el('tr', { className: f.ended === null ? '' : 'gone' },
                el('td', {}, swatch, f.name),
                el('td', { textContent: f.worships }),
                el('td', { textContent: `year ${f.founded}` + (f.ended !== null ? `, gone by ${f.ended}` : '') }),
                el('td', { textContent: f.prophet ?? '' }),
                el('td', { className: 'n', textContent: f.towns }));
        });
        $('faithTable').replaceChildren(head, ...rows);
        if (!rows.length) $('faithTable').append(el('tr', {}, el('td', { textContent: `No faith had arisen by ${when()}.` })));
    }

    async function chronicle() {
        const select = $('chronicleRealm'), wanted = select.value;
        const choices = [new Option('The whole world', ''), ...realmsShown.map(r => new Option(r.name, r.id))];
        if (wanted && !realmsShown.some(r => String(r.id) === wanted)) choices.push(new Option(realmName(+wanted), wanted));
        const offer = JSON.stringify(choices.map(o => [o.value, o.text]));
        if (select.dataset.offer !== offer) { select.replaceChildren(...choices); select.value = wanted; select.dataset.offer = offer; }
        const query = new URLSearchParams();
        if (select.value !== '') query.set('realm', select.value);
        if (year() !== null) query.set('year', year());
        const told = await get('/api/history/chronicle?' + query);
        $('chronicleList').replaceChildren(...[...told].reverse().map(line => el('li', { className: `kind-${line.kind ?? ''}` },
            el('span', { className: 'icon', textContent: Extras.ICONS[line.kind] ?? '' }), el('b', { textContent: `Year ${line.year}` }), line.text)));
        if (!told.length) $('chronicleList').append(el('li', { textContent: 'Nothing is recorded yet.' }));
    }

    // ── seafaring ──
    async function seaView() {
        if (!seafaring() || !status) return;
        if (!status.frames.length) { $('seaSummary').textContent = 'No history yet.'; $('seaFirsts').replaceChildren(); voyageLanes = []; return; }
        const key = moment();
        if (key === seaKey) return;
        const info = await get('/api/history/seafaring' + atYear());
        if (key !== moment()) return;
        seaKey = key;
        if (!info.enabled) { $('seaSummary').textContent = 'Seafaring is switched off in this scenario.'; return; }
        const best = status.species.map((n, i) => `${n}: ${info.stages[info.summary?.stage?.[i] ?? 0]}`).join('; ');
        voyageLanes = info.lanes;
        draw();
        const lanes = info.lanes.length;
        $('seaSummary').textContent = `In year ${info.year}, the best ships known — ${best}. `
            + `Voyages to settle new shores so far: ${(info.summary?.voyages ?? 0).toLocaleString()}`
            + (lanes ? `, over ${lanes} open-sea ${lanes === 1 ? 'lane' : 'lanes'} used lately.` : '.')
            + ' Trade ships use the dashed sea routes on the map.';
        const firsts = [
            ...info.log.map(x => ({ year: x.year, at: x.at, text: x.how === 'invented'
                ? `${x.species_name} invented ${x.stage_name}${x.first ? '' : ' again, somewhere else'}.`
                : `${x.species_name} first learned ${x.stage_name} from others.` })),
            ...info.landfalls.filter(x => x.first).map(x => ({ year: x.year, at: x.at,
                text: `${x.species_name} sailed across open sea to a shore where nobody lived (about ${count(x.people)} settlers).` })),
        ].sort((a, b) => a.year - b.year);
        $('seaFirsts').replaceChildren(...firsts.map(f => {
            const button = el('button', { type: 'button', textContent: `Year ${f.year}: ${f.text}` });
            button.addEventListener('click', () => read(nearest(f.at[0], f.at[1])).catch(report));
            return el('li', {}, button);
        }));
        if (!firsts.length) $('seaFirsts').append(el('li', { textContent: 'Nothing yet beyond rafts.' }));
    }

    // ── the languages panel ──
    async function open() {
        $('tongues').hidden = false;
        const [living, tree] = await Promise.all([get('/api/history/languages'), get('/api/history/tree')]);
        for (const x of tree) names.set(x.id, x.name);
        if (!picks.size) for (const x of living.slice(0, 3)) picks.add(x.id);
        const list = $('languageList');
        list.replaceChildren();
        const chosen = [...picks].filter(id => tree.some(x => x.id === id));
        for (const x of [...living.slice(0, 60), ...tree.filter(t => chosen.includes(t.id) && !living.some(l => l.id === t.id))]) {
            const box = el('input', { type: 'checkbox', checked: picks.has(x.id) });
            box.addEventListener('change', () => { box.checked ? picks.add(x.id) : picks.delete(x.id); words().catch(report); });
            const swatch = el('i'); swatch.style.background = `rgb(${codeColour(x.id + 1)})`;
            list.append(el('label', { className: 'check' }, box, swatch, `${x.name} · ${count(x.speakers)}`));
        }
        drawTree(tree);
        const speaker = $('speaker'), was = +speaker.value;
        speaker.replaceChildren(...living.slice(0, 200).map(x => el('option', { value: x.id, textContent: `${x.name} · ${count(x.speakers)}` })));
        if (living.some(x => x.id === was)) speaker.value = was;
        $('said').textContent = ''; $('grammar').replaceChildren();
        await words();
    }

    async function say(event) {
        event.preventDefault();
        const said = $('said');
        $('grammar').replaceChildren();
        try {
            const reply = await get(`/api/history/phrase?id=${+$('speaker').value}&text=${encodeURIComponent($('phrase').value)}`);
            said.replaceChildren(el('strong', { textContent: reply.text }), el('br'), `Word for word: ${reply.gloss.join(' ')}`);
            $('grammar').replaceChildren(...reply.grammar.map(line => el('li', { textContent: line })));
        } catch (error) { said.textContent = error.message; }
    }

    async function dictionary() {
        const button = $('dictionary'), said = $('said');
        button.disabled = true;
        try {
            const reply = await fetch(`/api/history/dictionary?id=${+$('speaker').value}`);
            if (!reply.ok) throw new Error((await reply.json()).error);
            const name = /filename="([^"]+)"/.exec(reply.headers.get('Content-Disposition') || '')?.[1] ?? 'dictionary.zip';
            const link = el('a', { href: URL.createObjectURL(await reply.blob()), download: name });
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 10000);
            said.textContent = `Saved ${name}.`;
        } catch (error) { said.textContent = error.message; }
        finally { button.disabled = false; }
    }

    async function words() {
        const table = $('wordTable'), pairs = $('pairs');
        table.replaceChildren(); pairs.replaceChildren();
        const ids = [...picks].slice(-8);
        if (!ids.length) return;
        const data = await get(`/api/history/words?ids=${ids.join(',')}&count=60`);
        const head = table.insertRow();
        head.append(el('th', { textContent: `Year ${data.year}` }), ...data.languages.map(l => el('th', { textContent: l.name })));
        data.meanings.forEach((meaning, i) => {
            const row = table.insertRow();
            row.append(el('th', { textContent: meaning }), ...data.languages.map(l => el('td', { textContent: l.words[i] })));
        });
        const name = id => data.languages.find(l => l.id === id).name;
        for (const p of data.pairs) pairs.append(el('li', { textContent: `${name(p.a)} and ${name(p.b)}: ${Math.round(100 * p.shared)} % of words inherited from a common root, ${Math.round(100 * (p.borrowed ?? 0))} % alike through borrowing, ${Math.round(100 * p.intelligibility)} % understood` + (p.traded?.flat().length ? `. Words carried by trade: ${[...new Set(p.traded.flat())].join(', ')}` : '') }));
    }

    function drawTree(tree) {
        const children = new Map();
        for (const x of tree) { const key = x.parent ?? -1; if (!children.has(key)) children.set(key, []); children.get(key).push(x); }
        const list = nodes => el('ul', {}, ...nodes.map(x => {
            const button = el('button', { type: 'button', className: x.died === null ? 'living' : 'gone',
                textContent: `${x.name} · ${x.born}–${x.died ?? 'now'}${x.died === null ? ` · ${count(x.speakers)}` : ''}` });
            button.addEventListener('click', () => { picks.add(x.id); open().catch(report); });
            const item = el('li', {}, button);
            if (children.has(x.id)) item.append(list(children.get(x.id)));
            return item;
        }));
        $('tree').replaceChildren(list(children.get(-1) ?? []));
    }

    const report = error => { $('historyError').textContent = error.message; };

    function start() {
        world.layers.push(...LAYERS.filter(l => l.needs === 'kingdoms' ? kingdoms() : l.needs === 'seafaring' ? seafaring() : l.needs === 'mining' ? mining() : l.needs === 'economy' ? economy() : l.needs === 'politics' ? !!world.scenario.politics : true));
        Extras.start();
        $('kingdomBox').hidden = $('openKingdoms').hidden = $('realmLinesRow').hidden = $('warMarksRow').hidden = !kingdoms();
        for (const id of ['warMarks', 'migration']) $(id).addEventListener('change', () => loreNow().then(draw).catch(report));
        $('seaBox').hidden = !seafaring();
        $('settlementKey').innerHTML = Lore.settlementKey('night');
        for (const item of document.querySelectorAll('#routeKey .seaOnly')) item.hidden = !seafaring();
        offerRealms();
        $('unrest').addEventListener('click', () => force({ type: 'unrest', realm: +$('realmA').value, amount: 1 }));
        $('war').addEventListener('click', () => {
            if ($('realmA').value === $('realmB').value) return report(new Error('choose two different realms'));
            force({ type: 'war', realm: +$('realmA').value, against: +$('realmB').value });
        });
        $('prophet').addEventListener('click', () => chosenTown && force({ type: 'prophet', settlement: chosenTown.id }));
        $('openKingdoms').addEventListener('click', () => { $('kingdoms').hidden = false; $('tongues').hidden = true; $('technology').hidden = true; $('gallery').hidden = true; panelKey = ''; panel().catch(report); });
        $('closeKingdoms').addEventListener('click', () => { $('kingdoms').hidden = true; });
        for (const button of document.querySelectorAll('#kingdoms .tabs button')) button.addEventListener('click', () => tab(button.dataset.tab).catch(report));
        $('chronicleRealm').addEventListener('change', () => panel().catch(report));
        $('realmLines').addEventListener('change', () => { bordersKey = ''; draw(); realmsNow().then(draw).catch(report); });
        $('ruins').addEventListener('change', draw);
        const choices = world.scenario.fantasy ?? [];
        $('fantasyRow').hidden = !choices.length;
        $('fantasy').replaceChildren(...choices.map(s => {
            const box = el('input', { type: 'checkbox', value: s.id, checked: s.in });
            // before a history has begun, the choice holds at once; afterwards, from “Start again”
            box.addEventListener('change', () => { if (!status?.frames.length) restart().then(refresh).catch(report); });
            return el('label', { className: 'check' }, box, ` ${s.name}`);
        }));
        $('seed').value = world.scenario.time.seed ?? 1;
        $('play').addEventListener('click', () => {
            following = true;
            const first = !status?.frames.length;
            command({ action: status?.playing ? 'pause' : 'play' }).then(() => {
                if (first && !current?.layer.history) $('layer').value = 'h:people';
                return refresh();
            }).catch(report);
        });
        window.addEventListener('histsim-shown', () => refresh().catch(report));     // (back from the realm map or the book)
        $('stride').addEventListener('click', () => { following = true; command({ action: 'step', years: 100 }).then(refresh).catch(report); });
        $('restart').addEventListener('click', () => {
            if (status?.frames.length && !confirm('Start a new history? The one shown will be lost unless you saved it.')) return;
            restart().then(refresh).catch(report);
        });
        // closing the window keeps the history: it is saved as "Autosave" (shown with the world's saved histories)
        window.addEventListener('pagehide', () => {
            if (!leaving && status?.frames.length && !status.loading && !$('appBar').hidden && status.year !== savedYear)
                fetch('/api/app/history_save', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify({ auto: true }) }).catch(() => {});
        });
        // the app's own buttons (only where the app, not a bare viewer, is serving)
        fetch('/api/app/current').then(r => r.ok ? r.json() : null).then(c => {
            if (!c) return;
            $('appBar').hidden = false;
            const leave = to => async () => {              // save, close the world, and go on to `to`
                try {
                    $('home').disabled = $('settings').disabled = true;
                    $('saveNote').textContent = 'Saving and closing…';
                    leaving = true;      // (the world is closed after this: the page leaving then must not save it again)
                    if (status?.frames.length && !status.loading && status.year !== savedYear) await fetch('/api/app/history_save', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify({ auto: true }) });
                    await fetch('/api/app/close', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: '{}' }); location.href = to; } catch (e) { leaving = false; $('home').disabled = $('settings').disabled = false; $('saveNote').textContent = ''; report(e); }
            };
            $('home').addEventListener('click', leave('/'));
            $('settings').addEventListener('click', leave(`/start#/edit/${c.world}`));
            $('saveHistory').addEventListener('click', async () => {
                const name = prompt('A name for this saved history:', `Year ${status?.year ?? 0}`);
                if (name === null) return;
                const r = await fetch('/api/app/history_save', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify({ name, kind: $('saveKind').value }) });
                const b = await r.json().catch(() => ({}));
                $('saveNote').textContent = r.ok ? 'Saved.' : (b.error || 'Could not save.');
                if (r.ok) savedYear = status?.year;
            });
        }).catch(() => {});
        $('speed').addEventListener('change', () => command({ action: 'speed', years_a_second: +$('speed').value }).catch(report));
        $('timeline').addEventListener('input', () => {
            following = +$('timeline').value >= +$('timeline').max;
            apply(status);
            if (current?.layer.history) show();
            happened().then(connections).then(comparison).then(moments).catch(report);
        });
        $('trigger').addEventListener('click', () => trigger(null));
        const howShown = () => { $('howRow').hidden = $('kind').value !== 'sundering'; };
        $('kind').addEventListener('change', howShown);
        howShown();
        $('pack').addEventListener('click', pack);
        $('here').addEventListener('click', () => (picked >= 0 ? trigger(picked) : report(new Error('click a place on the map first'))));
        $('aim').addEventListener('click', () => aim(!aiming));
        for (const id of ['marks', 'roads', 'places']) $(id).addEventListener('change', draw);
        $('minor').addEventListener('change', () => { listed = ''; happened().catch(report); });
        const act = body => { following = true; command(body).then(refresh).catch(report); };
        $('branch').addEventListener('change', () => act({ action: 'switch', branch: +$('branch').value }));
        $('fork').addEventListener('click', () => act({ action: 'branch', year: year() ?? status.year }));
        $('rewind').addEventListener('click', () => {
            const to = year();
            if (to === null) return report(new Error('slide the timeline back to the year to return to'));
            if (confirm(`Go back to year ${to}? What this branch recorded after it is discarded.`)) act({ action: 'rewind', year: to });
        });
        $('drop').addEventListener('click', () => { if (confirm('Drop this branch?')) act({ action: 'drop', branch: status.branch }); });
        $('other').addEventListener('change', () => { comparison().catch(report); if (current?.layer.history === 'difference') show(); });
        $('who').addEventListener('change', () => { if (current?.layer.history) show(); });
        $('phraseForm').addEventListener('submit', say);
        $('dictionary').addEventListener('click', dictionary);
        $('openTongues').addEventListener('click', () => { $('kingdoms').hidden = true; $('technology').hidden = true; $('gallery').hidden = true; open().catch(report); });
        $('closeTongues').addEventListener('click', () => { $('tongues').hidden = true; });
    }

    /** What the event rings under screen point (x, y) are (the rings of "Mark events on history maps"), as tooltip lines. */
    function ringsAt(x, y, sx, sy, perDegree) {
        if (!$('marks').checked || !status) return [];
        const shown = year() ?? status.year, out = [];
        for (const e of ringEvents(perDegree)) {
            if (e.year > shown || (e.ended ?? e.year) < shown - 50 || e.lon === undefined) continue;
            const radius = Math.max(5, (e.radius_km || 100) / 111 * perDegree), d = Math.hypot(sx(e.lon, e.lat) - x, sy(e.lat) - y);
            if (Math.abs(d - radius) > 6 && d > Math.min(radius, 8)) continue;
            out.push(`<b>${spoken(e.type).replace(/^./, c => c.toUpperCase())}</b>, year ${e.year}` + (e.size ? ` (size ${e.size})` : '') + (e.radius_km ? `<br>reached about ${Math.round(e.radius_km).toLocaleString()} km` : ''));
        }
        return out;
    }

    return { start, refresh, prepare, place, overlay, clicked, ringsAt, thinned: (list, perDegree, weight) => Lore.thin(list, { zoom: perDegree * 180 / $('map').height, detail: +$('detail').value, weight }) };
})();
