'use strict';

// The history: play and pause the run, look back along it, and read its peoples and languages.
const History = (() => {
    let status = null, timer = null, following = true, busy = false, names = new Map(), picks = new Set();
    let happenings = [], aiming = false, listed = '', painted = '', offered = '';
    let network = { places: [], routes: [] }, charted = '';
    const MARKS = { eruption: '#ff5a36', curse_winter: '#8fd3ff', wild_surge: '#d98cff', drought: '#ffcc55', plague: '#c9f26b' };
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
    ].map(l => ({ ...l, group: 'History', land: true, history: l.key.slice(2) }));

    const year = () => {
        if (following || !status?.frames.length) return null;
        return status.frames[Math.min(+$('timeline').value, status.frames.length - 1)];
    };

    async function command(body) {
        const response = await fetch('/api/history/control', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify(body) });
        const answer = await response.json();
        if (!response.ok) throw new Error(answer.error || response.statusText);
        apply(answer);
    }

    function apply(next) {
        const before = status;
        status = next;
        if (before && before.generation !== status.generation) { picks.clear(); names.clear(); happenings = []; listed = ''; network = { places: [], routes: [] }; charted = ''; following = true; }
        const started = status.year > 0 || status.frames.length > 0;
        $('play').textContent = status.playing ? 'Pause' : 'Play';
        $('timeline').max = Math.max(0, status.frames.length - 1);
        if (following) $('timeline').value = $('timeline').max;
        const shown = year() ?? status.year;
        $('year').textContent = status.starting ? 'Founding the first peoples…'
            : status.branching ? 'Replaying the years to branch from…'
            : !started ? 'Not started' : `Year ${shown.toLocaleString()}${following ? '' : ' (looking back)'}`
            + (status.playing && status.rate ? ` · ${status.rate} years a second` : '');
        const row = year() === null ? status.series.at(-1) : status.series.find(s => s.year === shown);
        $('totals').textContent = row ? `${status.species.map((n, i) => `${n} ${count(row.people[i])}`).join(' · ')}. `
            + `${Math.round(100 * row.farming_share)} % farm or herd; ${row.languages} languages; ${row.places ?? 0} settlements (year ${row.year}).` : '';
        $('historyError').textContent = status.error || '';
        chart();
        branches();
        return before;
    }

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
        $('queued').textContent = status.queued.map(c => `Waiting for year ${c.year}: ${spoken(c.type)}.`).join(' ');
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
        network = await get('/api/history/network' + (year() === null ? '' : `?year=${year()}`));
        charted = key;
        draw();
    }

    function lines(g, sx, sy, points, perDegree) {
        for (let i = 1; i < points.length; i++) {
            if (Math.abs(points[i][1] - points[i - 1][1]) > 180) continue;       // across the map's edge
            g.moveTo(sx(points[i - 1][1]), sy(points[i - 1][0]));
            g.lineTo(sx(points[i][1]), sy(points[i][0]));
        }
    }

    /** Roads and sea ways, the places on them, and the way a sickness went. */
    function towns(g, sx, sy, perDegree) {
        if ($('roads').checked) {
            for (const sea of [false, true]) {
                g.strokeStyle = sea ? '#9fe8ffb0' : '#ffe9b8b0'; g.setLineDash(sea ? [4, 3] : []);
                for (const [low, high, width] of [[0, 0.1, 0.5], [0.1, 0.3, 1], [0.3, 2, 1.8]]) {
                    g.beginPath(); g.lineWidth = width;
                    for (const r of network.routes) if (r.sea === sea && r.flow >= low && r.flow < high) lines(g, sx, sy, r.path, perDegree);
                    g.stroke();
                }
            }
            g.setLineDash([]);
        }
        if (!$('places').checked) return;
        g.fillStyle = '#fff'; g.strokeStyle = '#000a'; g.lineWidth = 1;
        const biggest = [...network.places].sort((a, b) => b.size - a.size);
        for (const p of biggest) {
            const radius = Math.max(1, Math.min(7, Math.sqrt(p.size) / 60 * Math.min(2, perDegree / 3)));
            g.beginPath(); g.arc(sx(p.at[1]), sy(p.at[0]), radius, 0, 2 * Math.PI); g.fill(); g.stroke();
        }
        g.font = '11px system-ui'; g.lineWidth = 3; g.strokeStyle = '#000c';
        for (const p of biggest.filter(p => p.name).slice(0, Math.round(Math.min(120, 3 * perDegree)))) {
            g.strokeText(p.name, sx(p.at[1]) + 5, sy(p.at[0]) - 4); g.fillText(p.name, sx(p.at[1]) + 5, sy(p.at[0]) - 4);
        }
    }

    // small happenings in empty country are most of the log: left out unless asked for
    const telling = e => $('minor').checked || e.origin !== 'chance' || e.size >= 3 || (e.effects?.deaths ?? 0) >= 100;

    function nearest(lat, lon) {
        const x = Math.min(W - 1, Math.max(0, Math.floor((lon + 180) / 360 * W))), y = Math.min(H - 1, Math.max(0, Math.floor((90 - lat) / 180 * H)));
        return rasterCell[y * W + x];
    }

    /** Rings for what happened in the half century before the year shown. */
    function overlay(g, sx, sy, perDegree) {
        if (!status || !current?.layer.history) return;
        const shown = year() ?? status.year;
        towns(g, sx, sy, perDegree);
        for (const e of $('marks').checked ? happenings.filter(telling) : []) {
            if (e.path && e.year <= shown && (e.ended ?? shown) >= shown - 50) {
                g.strokeStyle = MARKS.plague; g.lineWidth = 2; g.beginPath();
                for (const hop of e.path) if (hop.from_at && (hop.year ?? e.year) <= shown) lines(g, sx, sy, [hop.from_at, hop.settlement_at], perDegree);
                g.stroke();
            }
            if (e.year > shown || (e.ended ?? e.year) < shown - 50) continue;
            const radius = Math.max(5, (e.radius_km || 100) / 111 * perDegree);
            g.strokeStyle = MARKS[e.type] || '#fff'; g.lineWidth = 2;
            g.beginPath(); g.arc(sx(e.lon), sy(e.lat), radius, 0, 2 * Math.PI); g.stroke();
        }
    }

    function trigger(cell) {
        const event = { type: $('kind').value, size: +$('size').value };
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

    /** True if the click on the map was ours. */
    function clicked(cell) {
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
        box.textContent = c.same_people ? `Year ${c.year}: the two are identical.`
            : `Year ${c.year}: ${count(sum(c.people[0]))} people here, ${count(sum(c.people[1]))} there `
            + `(${c.languages[0]} and ${c.languages[1]} languages); ${c.only_here.length} happenings only here, ${c.only_there.length} only there.`;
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
        } catch (error) {
            $('historyError').textContent = error.message;
        } finally {
            busy = false;
            clearTimeout(timer);
            timer = setTimeout(refresh, status?.playing || status?.starting || status?.branching ? 1200 : 4000);
        }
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
        return { address: '/api/history/layer?' + query, layer };
    }

    async function place(cell) {
        if (!status?.frames.length) return null;
        const info = await get('/api/history/place?cell=' + cell + (year() === null ? '' : `&year=${year()}`));
        if (!info.land) return null;
        const box = el('div');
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
        if (info.town) box.append(el('p', { textContent: `The settlement of ${info.town.name}, ${count(info.town.size)} people.` }));
        if (info.magic > 0) box.append(el('p', { textContent: `Magic ${Math.round(100 * info.magic)} %, strain ${Math.round(100 * info.strain)} %.` }));
        if (info.farmed_since !== null) box.append(el('p', { textContent: `Farming reached here in year ${info.farmed_since}.` }));
        return box;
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
        await words();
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
        world.layers.push(...LAYERS);
        $('who').replaceChildren(new Option('Everyone', -1), ...world.scenario.species.map((n, i) => new Option(n, i)));
        $('seed').value = world.scenario.time.seed ?? 1;
        $('play').addEventListener('click', () => {
            following = true;
            const first = !status?.frames.length;
            command({ action: status?.playing ? 'pause' : 'play' }).then(() => {
                if (first && !current?.layer.history) $('layer').value = 'h:people';
                return refresh();
            }).catch(report);
        });
        $('stride').addEventListener('click', () => { following = true; command({ action: 'step', years: 100 }).then(refresh).catch(report); });
        $('restart').addEventListener('click', () => command({ action: 'reset', seed: Math.max(0, Math.trunc(+$('seed').value || 0)) }).then(refresh).catch(report));
        $('speed').addEventListener('change', () => command({ action: 'speed', years_a_second: +$('speed').value }).catch(report));
        $('timeline').addEventListener('input', () => {
            following = +$('timeline').value >= +$('timeline').max;
            apply(status);
            if (current?.layer.history) show();
            happened().then(connections).then(comparison).catch(report);
        });
        $('trigger').addEventListener('click', () => trigger(null));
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
        $('openTongues').addEventListener('click', () => open().catch(report));
        $('closeTongues').addEventListener('click', () => { $('tongues').hidden = true; });
    }

    return { start, refresh, prepare, place, overlay, clicked };
})();
