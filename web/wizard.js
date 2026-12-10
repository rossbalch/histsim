'use strict';
// The guided steps for a new world (or a world's settings): planet, peoples, history, review.
const Wizard = (() => {
    const { h, api, toast, fail, clock } = App;
    const STEPS = ['Planet', 'Peoples', 'History', 'Review'];
    const OPTIONAL_BUILD = ['water', 'radius_km', 'tilt_deg', 'temperature', 'rainfall', 'climate_shape'];
    const DETAIL = [
        { id: 'draft', name: 'Draft', help: 'Quick to build, rougher coasts and fewer places.', build: { detail_cells: 160000, sim_cells: 40000 } },
        { id: 'standard', name: 'Standard', help: 'A good balance (about a minute to build).', build: { detail_cells: 480000, sim_cells: 120000 } },
        { id: 'fine', name: 'Fine', help: 'The most detail; slower and larger.', build: { detail_cells: 640000, sim_cells: 160000 } },
    ];
    // memory (MB of the computer) a build wants: measured peaks were about 1 GB at every level, with room to spare
    const NEEDS = { draft: 2000, standard: 3000, fine: 4000 };
    // what the sliders cover: the useful part of each range, for fine control (the box beside takes the whole range)
    const SLIDER = {
        years: [500, 12000], time_myr: [50, 500], snapshot_every: [10, 200], history_cells: [5000, 100000], detail_cells: [100000, 1200000],
        sim_cells: [20000, 300000], climate_shape: [0.1, 5], growth: [0, 2.5], lifespan: [20, 300], movement: [0, 2.5], farming: [0, 2.5],
        seafaring: [0, 2.5], warlike: [0, 2.5], found_size: [0, 2.5], span: [0, 2.5], town_min: [0, 2.5], hearth_rate: [0, 3], spread_rate: [0, 3],
        rate: [0, 3], war: [0, 3], amplitude: [0, 3], sea_per_degree: [0, 30], plague: [0, 3], famine: [0, 3], shortage: [0, 3], migration: [0, 3],
        change_rate: [0, 3], looks_pace: [0, 5], eruption: [0, 5], curse_winter: [0, 5], wild_surge: [0, 5], drought: [0, 5], earthquake: [0, 5],
        tsunami: [0, 5], flood: [0, 5], sundering: [0, 5],
    };
    let root, state, memory = null;

    // "random": drawn by the simulator when the history begins, so it stays unknown until then
    const RANDOM = 'random';
    function randomLanguages(species) {
        for (const s of species) s.foundations = Array(s.founders || 1).fill(RANDOM);
        return species;
    }

    // ── data helpers: a scenario is nested tables, found by a section id such as "world.build" ──
    const table = (data, path) => path.split('.').reduce((t, k) => (t[k] ??= {}), data);
    const dice = () => Math.floor(Math.random() * 1000000);
    const sections = () => App.schema.sections;
    const section = id => sections().find(s => s.id === id);
    const fieldOf = (sid, key) => section(sid).fields.find(f => f.key === key);

    async function show(container, id) {
        root = container; stop();
        if (memory === null) memory = (await api.get('/api/app/system').catch(() => ({}))).memory_mb || 0;
        state = { id, step: 0, visited: new Set([0]), name: 'My world', planet: 'earthlike', data: null, preview: null, previewTimer: null, detail: 'fine', meta: null };
        if (id) {
            const w = await api.get(`/api/app/world?id=${id}`);
            state.data = w.scenario; state.name = w.meta.name; state.planet = w.meta.planet; state.meta = w.meta;
            const b = state.data.world.build;
            state.detail = (DETAIL.find(d => d.build.detail_cells === b.detail_cells && d.build.sim_cells === b.sim_cells) || { id: 'custom' }).id;
            state.step = 0;
        } else {
            state.data = JSON.parse(JSON.stringify(App.presets.new_world));
            randomLanguages(state.data.species);
        }
        for (const s of sections()) table(state.data, s.id);                    // (every section there, so a switch has somewhere to live)
        draw();
    }
    function stop() { if (state && state.previewTimer) clearInterval(state.previewTimer); }

    // ── the frame: steps, content, back and next ──
    function draw() {
        const body = h('div', {});
        [planet, peoples, history, review][state.step](body);
        const last = state.step === STEPS.length - 1;
        const buttons = () => h('div', { class: 'buttons' },          // (above and below: long steps need no scrolling to move on)
            h('button', { disabled: state.step === 0, onclick: () => go(state.step - 1) }, 'Back'),
            last ? null : h('button', { class: 'primary', onclick: () => go(state.step + 1) }, 'Next'),
            h('button', { onclick: () => { stop(); location.hash = '#/'; } }, 'Cancel'));
        root.replaceChildren(
            h('h1', {}, state.id ? `Settings of ${state.name}` : 'New world'),
            h('div', { class: 'steps' }, STEPS.map((name, i) => h('button', { class: `${i === state.step ? 'on' : ''} ${state.visited.has(i) && i < state.step ? 'done' : ''}`, onclick: () => go(i) }, `${i + 1}. ${name}`))),
            buttons(),
            body,
            buttons());
        if (state.step === 0) showPreview();                                // (the preview pane is in the page now)
    }
    function go(i) { state.step = i; state.visited.add(i); draw(); window.scrollTo(0, 0); }

    // ── controls made from the settings schema ──
    function control(f, tbl, onchange) {
        const set = v => { if (v === null) delete tbl[f.key]; else tbl[f.key] = v; onchange && onchange(); };
        const val = () => (f.key in tbl ? tbl[f.key] : f.default);
        const wrap = (input, shown) => h('div', { class: 'field' }, h('div', { class: 'top' }, h('b', {}, f.label), shown || ''), input, f.help ? h('div', { class: 'help' }, f.help) : '');
        if (f.kind === 'switch') {
            const box = h('input', { type: 'checkbox', onchange: () => set(box.checked) }); box.checked = !!val();
            return h('label', { class: 'check' }, box, h('span', {}, h('b', {}, f.label), f.help ? h('span', { class: 'help' }, ` ${f.help}`) : ''));
        }
        if (f.kind === 'choice') {
            const sel = h('select', { onchange: () => set(sel.value) }, f.choices.map(c => h('option', { value: c }, c.replace('_', ' '))));
            sel.value = val(); return wrap(sel);
        }
        if (f.kind === 'text') { const inp = h('input', { type: 'text', value: tbl[f.key] ?? '', oninput: () => set(inp.value) }); return wrap(inp); }
        if (['int', 'number', 'seed', 'climate'].includes(f.kind)) return numeric(f, tbl, set, val, wrap);
        return h('div', {});
    }
    function numeric(f, tbl, set, val, wrap) {
        const optional = !!f.optional;
        const on = () => f.key in tbl && tbl[f.key] !== null && tbl[f.key] !== undefined;
        const inp = h('input', { type: 'number', step: f.step || (f.kind === 'int' || f.kind === 'seed' ? 1 : 'any'), min: f.min, max: f.max });
        const [low, high] = SLIDER[f.key] || [f.min, f.max];
        const slider = f.min != null && f.max != null && f.kind !== 'seed' ? h('input', { type: 'range', min: low, max: high, step: f.step || 'any' }) : null;
        const shown = h('span', { class: 'val' });
        const sync = () => {
            const v = on() ? tbl[f.key] : val();
            inp.value = typeof v === 'number' ? v : ''; if (slider) slider.value = typeof v === 'number' ? v : (low + high) / 2; shown.textContent = v == null ? 'as the planet makes it' : (typeof v === 'number' ? +v.toFixed(3) : v);
            inp.disabled = optional && !on(); if (slider) slider.disabled = optional && !on();
        };
        const apply = raw => { let v = f.kind === 'int' || f.kind === 'seed' ? Math.round(+raw) : +raw; if (!isFinite(v)) return; v = Math.min(f.max ?? v, Math.max(f.min ?? v, v)); set(v); sync(); };
        inp.addEventListener('change', () => apply(inp.value));
        if (slider) slider.addEventListener('input', () => { set(f.kind === 'int' ? Math.round(+slider.value) : +slider.value); sync(); });
        const parts = [];
        if (optional) {
            const box = h('input', { type: 'checkbox', onchange: () => { if (box.checked) set(val() ?? (f.min + f.max) / 2 ?? 0); else set(null); sync(); } }); box.checked = on();
            parts.push(h('label', { class: 'check' }, box, 'Choose this'));
            if (f.kind === 'climate') {
                const rand = h('input', { type: 'checkbox', onchange: () => { set(rand.checked ? 'random' : 0); sync(); } }); rand.checked = tbl[f.key] === 'random';
                parts.push(h('label', { class: 'check' }, rand, 'Draw it from the seed'));
            }
        }
        const row = h('div', { class: 'row' }, inp, f.kind === 'seed' ? h('button', { type: 'button', onclick: () => { set(dice()); sync(); } }, 'Roll a new one') : '');
        sync();
        return wrap(h('div', {}, ...parts, slider || '', row), shown);
    }
    function range4(f, tbl) {
        const v = (tbl[f.key] ||= [...(f.default || [0, 0, 0, 0])]);
        return h('div', { class: 'field' }, h('b', {}, f.label), h('div', { class: 'help' }, f.help),
            h('div', { class: 'range4' }, v.map((x, i) => h('input', { type: 'number', value: x, onchange: e => { v[i] = +e.target.value; } }))));
    }

    // ── step 1: the planet ──
    function planet(body) {
        const build = state.data.world.build;
        const choose = p => {
            for (const k of OPTIONAL_BUILD) delete build[k];
            Object.assign(build, p.build); state.planet = p.id;
            state.detail = (DETAIL.find(d => d.build.detail_cells === build.detail_cells) || { id: 'custom' }).id;
            state.preview = null; draw();
        };
        const presets = h('div', { class: 'presets' }, App.presets.planets.map(p => h('button', { class: p.id === state.planet ? 'on' : '', onclick: () => choose(p) }, h('b', {}, p.name), h('span', {}, p.help))));
        const sec = section('world.build');
        const simple = sec.fields.filter(f => f.level === 'simple');
        const advanced = sec.fields.filter(f => f.level === 'advanced' && !['history_cells', 'detail_cells', 'sim_cells'].includes(f.key));
        const touch = () => { state.preview = null; showPreview(); };
        const detail = h('div', { class: 'field' }, h('b', {}, 'Detail'), h('div', { class: 'help' }, 'How finely the land is drawn and how many places the history runs on.'),
            h('div', { class: 'presets' }, DETAIL.map(d => h('button', { class: state.detail === d.id ? 'on' : '', onclick: () => { Object.assign(build, d.build); state.detail = d.id; draw(); } }, h('b', {}, d.name), h('span', {}, d.help)))));
        const left = h('div', {}, h('div', { class: 'panel' }, h('h2', {}, 'Start from a kind of planet'), presets),
            h('div', { class: 'panel' }, h('h2', {}, 'Shape it'), ...simple.map(f => control(f, build, touch)), detail,
                h('details', {}, h('summary', {}, 'More planet settings'), ...advanced.map(f => control(f, build, touch)),
                    ...['history_cells', 'detail_cells', 'sim_cells'].map(k => control(fieldOf('world.build', k), build)))));
        const pane = h('div', { id: 'previewPane' });
        body.append(h('div', { class: 'two' }, left, h('div', {}, h('div', { class: 'panel' }, h('h2', {}, 'Preview'), pane))));
    }
    function previewBuild() {
        const b = {}; for (const [k, v] of Object.entries(state.data.world.build)) if (v != null) b[k] = v;
        return b;
    }
    function showPreview() {
        const pane = document.getElementById('previewPane'); if (!pane) return;
        const p = state.preview;
        const box = h('div', { class: 'preview' });
        const info = h('p', { class: 'help' });
        const buttons = h('div', { class: 'buttons' });
        if (p && p.state === 'done') { box.replaceChildren(h('img', { src: p.image, alt: 'The planet as a flat map' })); info.textContent = previewFacts(p); }
        else if (p && p.state === 'running') { box.replaceChildren('Making the preview...'); info.textContent = `${clock(p.seconds)} so far`; }
        else if (p && p.state === 'failed') { box.replaceChildren(h('span', { class: 'error' }, p.error || 'The preview failed.')); }
        else box.replaceChildren('See this planet as a flat map before building it. A preview takes about 40 seconds.');
        const running = p && p.state === 'running';
        buttons.append(h('button', { class: 'primary', disabled: running, onclick: () => startPreview() }, p && p.state === 'done' ? 'Preview again' : 'Preview this planet'),
            h('button', { disabled: running, onclick: () => { state.data.world.build.seed = dice(); draw(); startPreview(); } }, 'Try another seed'));
        const bar = running ? h('div', { class: 'bar' }, h('i', { style: `width:${Math.round((p.fraction || 0) * 100)}%` })) : '';
        pane.replaceChildren(box, bar, info, buttons,
            h('p', { class: 'help' }, 'The preview shows the land and sea. The full world adds climate, rivers, resources and more detail, but keeps these coasts and mountains.'));
    }
    const previewFacts = p => p.facts ? `About ${Math.round((p.facts.land_share || 0) * 100)}% land; the highest peak is about ${Math.round(p.facts.highest_m || 0).toLocaleString()} m.` : '';
    async function startPreview() {
        try {
            const key = JSON.stringify(previewBuild());
            state.preview = await api.post('/api/app/preview', { build: previewBuild() });
            state.previewKey = key; showPreview();
            clearInterval(state.previewTimer);
            if (state.preview.state === 'running') state.previewTimer = setInterval(async () => {
                try {
                    state.preview = await api.get(`/api/app/preview?id=${state.preview.id}`); showPreview();
                    if (state.preview.state !== 'running') clearInterval(state.previewTimer);
                } catch (e) { clearInterval(state.previewTimer); fail(e); }
            }, 1000);
        } catch (e) { fail(e); }
    }

    // ── step 2: the peoples ──
    function peoples(body) {
        const list = state.data.species;
        const used = new Set(list.map(s => s.id));
        const options = App.presets.species.filter(t => !used.has(t.id));
        const add = h('select', { id: 'addSpecies' }, h('option', { value: '' }, 'Add a people...'), options.map(t => h('option', { value: t.id }, `${t.name}: ${t.help}`)));
        add.addEventListener('change', () => { const t = options.find(o => o.id === add.value); if (t) { list.push(...randomLanguages([JSON.parse(JSON.stringify(t.species))])); draw(); } });
        body.append(h('p', { class: 'help' }, 'These are the peoples the history starts with. Each starts in several founding groups, and each group speaks its own language, with sounds drawn from a real one. Choose it, or leave it Random.'),
            h('div', { class: 'buttons' }, h('button', { onclick: () => { randomLanguages(list); draw(); } }, 'Set all to random')),
            uniquePanel(list),
            ...list.map((s, i) => speciesCard(s, i)),
            options.length ? h('div', { class: 'panel' }, add) : '');
    }
    // ── made-up peoples ──
    const MOST_UNIQUE = 6;
    const numbered = list => list.filter(s => s.unique).forEach((s, k) => { s.name = `Unique people ${k + 1}`; });
    const makeUnique = async count => (await api.get(`/api/app/unique?count=${count}&seed=${dice()}`)).species;
    function uniquePanel(list) {
        const have = list.filter(s => s.unique).length;
        const count = h('input', { type: 'number', min: 0, max: MOST_UNIQUE, value: have, onchange: async e => {
            const want = Math.max(0, Math.min(MOST_UNIQUE, +e.target.value | 0));
            try {
                if (want > have) list.push(...await makeUnique(want - have));
                else for (let k = list.length - 1, extra = have - want; k >= 0 && extra > 0; k--) if (list[k].unique && list.length > 1) { list.splice(k, 1); extra--; }
                numbered(list); draw();
            } catch (error) { fail(error); }
        } });
        return h('div', { class: 'panel' }, h('label', {}, 'Unique peoples', count),
            h('div', { class: 'help' }, `Up to ${MOST_UNIQUE} peoples made up for this world: their own way of life, build and features, with languages drawn at random. Each takes its name from its own language when the history begins. Every extra people makes the history a little slower.`));
    }
    function faces(s) {
        const box = h('div', { class: 'faces' });
        const seed = [...(s.id || '')].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 100000, 7);
        box.show = async () => {
            try {
                const hue = s.unique && s.hues && s.hues.length ? s.hues[seed % s.hues.length] : '';
                const got = await Promise.all([0, 1, 2].map(k => api.get(`/api/app/face?body=${s.body || 'human'}&marks=${(s.marks || []).join(',')}&hue=${k === 2 ? hue : ''}&seed=${seed + k}`)));
                box.replaceChildren(...got.map(g => h('img', { alt: `A face of ${s.name}`, src: `data:image/svg+xml,${encodeURIComponent(g.svg)}` })));
            } catch (e) { box.textContent = e.message; }
        };
        box.show();
        return box;
    }

    function speciesCard(s, i) {
        const list = state.data.species;
        const fixFounders = () => {
            const n = Math.max(1, s.founders | 0); s.founders = n;
            const kept = (s.foundations || []).slice(0, n);
            while (kept.length < n) kept.push(RANDOM);
            s.foundations = kept;
        };
        if (!s.foundations || !s.foundations.length) fixFounders();
        const groups = h('div', { class: 'groups' }, s.foundations.map((f, k) => groupBox(s, k)));
        const founders = h('input', { type: 'number', min: 1, max: 8, value: s.founders, onchange: e => { s.founders = Math.max(1, Math.min(8, +e.target.value | 0)); fixFounders(); draw(); } });
        const simple = App.schema.species.filter(f => f.level === 'simple' && !['id', 'name', 'founders', 'foundations', 'fantasy', 'body', 'marks', 'unique', 'about'].includes(f.key));
        const advanced = App.schema.species.filter(f => f.level === 'advanced');
        const field = f => f.kind === 'range4' ? range4(f, s) : f.kind === 'latlon' || f.kind === 'knacks' || f.kind === 'hues' || f.kind === 'foundations' ? null : control(f, s);
        const name = h('input', { type: 'text', value: s.name || s.id, oninput: e => { s.name = e.target.value; } });
        const portraits = faces(s);
        const body = h('select', { onchange: e => { s.body = e.target.value; portraits.show(); } }, App.schema.bodies.map(b => h('option', { value: b }, b)));
        body.value = s.body || 'human';
        const marks = h('div', { class: 'marks' }, App.schema.marks.map(m => {
            const box = h('input', { type: 'checkbox', checked: (s.marks || []).includes(m), onchange: e => {
                s.marks = App.schema.marks.filter(x => x === m ? e.target.checked : (s.marks || []).includes(x));
                portraits.show();
            } });
            return h('label', { class: 'check' }, box, ` ${m.replace('_', ' ')}`);
        }));
        const reroll = s.unique ? h('button', { onclick: async () => {
            try { list[i] = (await makeUnique(1))[0]; numbered(list); draw(); } catch (error) { fail(error); }
        } }, 'Make another') : '';
        return h('div', { class: 'species' },
            h('header', {}, h('b', {}, s.name || s.id), s.unique ? h('span', { class: 'badge' }, 'Unique') : s.fantasy ? h('span', { class: 'badge' }, 'Fantasy') : '', reroll,
                h('button', { class: 'danger', disabled: list.length < 2, onclick: () => { list.splice(i, 1); draw(); } }, 'Remove')),
            s.about ? h('p', { class: 'help' }, s.about) : '',
            portraits,
            h('div', { class: 'two' }, h('div', {}, s.unique ? h('p', { class: 'help' }, 'Named in their own language when the history begins.') : h('label', {}, 'Name', name),
                    h('label', {}, 'Build', body)),
                h('div', {}, h('label', {}, 'Founding groups', founders), h('div', { class: 'help' }, 'Separate beginnings, each with a language of its own.'))),
            h('details', {}, h('summary', {}, 'Features'), marks),
            h('h3', {}, 'Languages'), groups,
            h('details', {}, h('summary', {}, 'Where they thrive and how they live'), ...simple.map(field)),
            h('details', {}, h('summary', {}, 'More settings'), ...advanced.map(field)));
    }
    function groupBox(s, k) {
        const sel = h('select', {}, h('option', { value: RANDOM }, 'Random'),
            App.schema.foundations.map(f => h('option', { value: f.id }, f.name)));
        sel.value = s.foundations[k];
        const sample = h('div', { class: 'sample' });
        let seed = 1;
        const more = h('button', { class: 'link', onclick: () => { seed++; show(); } }, 'More samples');
        const show = async () => {
            more.hidden = sel.value === RANDOM;
            if (sel.value === RANDOM) { sample.textContent = 'Chosen when the history begins, and a surprise until then.'; return; }
            try {
                const r = await api.get(`/api/app/sample?foundation=${sel.value}&seed=${seed}`);
                sample.replaceChildren(h('b', {}, 'Words: '), r.words.join(', '), h('br'), h('b', {}, 'Names: '), r.names.join(', '));
            } catch (e) { sample.textContent = e.message; }
        };
        sel.addEventListener('change', () => { s.foundations[k] = sel.value; seed = 1; show(); });
        show();
        return h('div', { class: 'group' }, h('b', {}, `Group ${k + 1}`), sel, sample, more);
    }

    // ── step 3: the history ──
    function history(body) {
        const d = state.data;
        const time = d.time;
        const years = control(fieldOf('time', 'years'), time), seed = control(fieldOf('time', 'seed'), time);
        body.append(h('div', { class: 'panel' }, h('h2', {}, 'How long'), h('div', { class: 'two' }, years, seed)));
        const features = h('div', {});
        const render = () => {
            features.replaceChildren(...sections().filter(s => !['world.build', 'time', 'events.rate'].includes(s.id)).map(featureCard));
        };
        const rates = section('events.rate');
        body.append(h('div', { class: 'panel' }, h('h2', {}, 'What happens in this world'), h('p', { class: 'help' }, 'Switch parts of the simulation on or off. Everything is on by default; each part has settings under "More".'), features));
        body.append(h('div', { class: 'panel' }, h('details', {}, h('summary', {}, 'How often each catastrophe comes'), h('p', { class: 'help' }, rates.help), ...rates.fields.map(f => control(f, table(d, 'events.rate'))))));
        render();
        function featureCard(sec) {
            const tbl = table(d, sec.id);
            const enabledField = sec.fields.find(f => f.key === 'enabled');
            const locked = enabledField && enabledField.needs && !flag(enabledField.needs);
            const on = !enabledField || (!!tbl.enabled && !locked);
            const toggle = enabledField ? h('input', { type: 'checkbox', disabled: locked, onchange: e => { tbl.enabled = e.target.checked; cascade(); render(); } }) : null;
            if (toggle) toggle.checked = on;
            const rest = sec.fields.filter(f => f.key !== 'enabled');
            const simple = rest.filter(f => f.level === 'simple'), more = rest.filter(f => f.level === 'advanced');
            const ctl = f => f.needs && !flag(f.needs) ? null : control(f, tbl);
            return h('div', { class: `feature ${on ? '' : 'off'}` },
                h('div', { class: 'head' }, toggle, h('label', {}, sec.title), locked ? h('span', { class: 'help' }, `Needs ${titleOfNeed(enabledField.needs)}`) : ''),
                h('div', { class: 'help' }, enabledField ? enabledField.help || sec.help : sec.help),
                on ? [...simple.map(ctl), more.length ? h('details', {}, h('summary', {}, 'More'), ...more.map(ctl)) : ''] : '');
        }
        function flag(path) { const [sid, key] = [path.slice(0, path.lastIndexOf('.')), path.slice(path.lastIndexOf('.') + 1)]; return !!table(d, sid)[key]; }
        function titleOfNeed(path) { return section(path.slice(0, path.lastIndexOf('.'))).title.toLowerCase(); }
        function cascade() {                                               // a part that needs another goes off with it
            for (let again = true; again;) {
                again = false;
                for (const sec of sections()) {
                    const f = sec.fields.find(x => x.key === 'enabled');
                    if (f && f.needs && table(d, sec.id).enabled && !flag(f.needs)) { table(d, sec.id).enabled = false; again = true; }
                }
            }
        }
    }

    // ── step 4: review ──
    function review(body) {
        const d = state.data, b = d.world.build;
        const on = sec => !!table(d, sec).enabled;
        const names = state.data.species.map(s => s.name || s.id).join(', ');
        const featuresOn = sections().filter(s => s.fields.some(f => f.key === 'enabled') && on(s.id)).map(s => s.title.toLowerCase());
        const name = h('input', { type: 'text', value: state.name, maxlength: 60, oninput: e => { state.name = e.target.value; } });
        const message = h('p', { class: 'error', role: 'alert' });
        const need = NEEDS[state.detail] || 0;
        const tight = memory && need && memory < need;
        const warn = tight ? h('div', { class: 'feature' }, h('b', {}, 'This computer may be short of memory. '),
            `It has about ${Math.round(memory / 1024)} GB and a ${(DETAIL.find(x => x.id === state.detail) || {}).name} world is happiest with ${need / 1024} GB or more.`,
            h('div', { class: 'buttons' }, ...DETAIL.filter(x => NEEDS[x.id] <= memory).slice(-1).map(x => h('button', { onclick: () => { Object.assign(state.data.world.build, x.build); state.detail = x.id; draw(); } }, `Use ${x.name} detail instead`)))) : '';
        const planetNote = [b.water != null ? `sea ${Math.round(b.water * 100)}%` : '', b.tilt_deg != null ? `tilt ${b.tilt_deg}°` : '', b.radius_km != null ? `radius ${b.radius_km} km` : '',
            b.temperature != null ? `warmth ${b.temperature}` : '', b.rainfall != null ? `rainfall ${b.rainfall}` : ''].filter(Boolean).join(', ');
        const primary = h('button', { class: 'primary', onclick: () => finish(true, message) }, state.id ? 'Save changes' : 'Create world and build it');
        const buttons = h('div', { class: 'buttons' }, primary, state.id ? '' : h('button', { onclick: () => finish(false, message) }, 'Create without building'));
        body.append(h('div', { class: 'panel summary' }, h('h2', {}, 'Review'),
            h('label', {}, 'Name of the world', name),
            h('dl', {},
                h('dt', {}, 'Planet'), h('dd', {}, `${(App.presets.planets.find(p => p.id === state.planet) || { name: 'Custom' }).name}, seed ${b.seed}, ${Math.round(b.continents * 100)}% continental crust${planetNote ? `, ${planetNote}` : ''}`),
                h('dt', {}, 'Detail'), h('dd', {}, (DETAIL.find(x => x.id === state.detail) || { name: 'Custom' }).name),
                h('dt', {}, 'Peoples'), h('dd', {}, names),
                h('dt', {}, 'History'), h('dd', {}, `${d.time.years.toLocaleString()} years, seed ${d.time.seed}`),
                h('dt', {}, 'Switched on'), h('dd', {}, featuresOn.join(', ') || 'nothing but farming')),
            warn, message, buttons,
            state.id && state.meta && state.meta.state === 'ready' ? h('p', { class: 'help' }, 'Changing the planet needs it to be built again. History settings, raiding among them, take effect when you next continue or start a history.') : ''));
        api.post('/api/app/check', { scenario: d }).then(r => { if (!r.ok) message.textContent = r.error; }).catch(() => {});
    }
    async function finish(buildIt, message) {
        message.textContent = '';
        try {
            const check = await api.post('/api/app/check', { scenario: state.data });
            if (!check.ok) { message.textContent = check.error; return; }
            let id = state.id;
            if (id) {
                await api.post('/api/app/update', { id, scenario: state.data });
                if (state.name !== state.meta.name) await api.post('/api/app/rename', { id, name: state.name });
                const meta = (await api.get(`/api/app/world?id=${id}`)).meta;
                if (meta.state === 'unbuilt' || meta.stale.length) { await App.build(id); return; }
                toast('Saved'); location.hash = '#/'; return;
            }
            const made = await api.post('/api/app/create', { name: state.name, scenario: state.data, planet: state.planet });
            if (buildIt) await App.build(made.id); else { toast('Created'); location.hash = '#/'; }
        } catch (e) { message.textContent = e.message; }
    }
    return { show };
})();
