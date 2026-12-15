'use strict';
// The app's start page: your worlds, making a new one (wizard.js), and watching one being built.
const App = (() => {
    const $ = id => document.getElementById(id);
    const view = () => $('view');
    let schema = null, presets = null, timer = null;

    // ── talking to the engine ──
    async function call(path, options) {
        const response = await fetch(path, options);
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(body.error || `${response.status} ${response.statusText}`);
        return body;
    }
    const api = {
        get: path => call(path),
        post: (path, body) => call(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify(body || {}) }),
    };

    // ── small helpers ──
    function h(tag, attrs, ...kids) {
        const node = document.createElement(tag);
        for (const [k, v] of Object.entries(attrs || {})) {
            if (v === false || v == null) continue;
            if (k === 'class') node.className = v;
            else if (k === 'text') node.textContent = v;
            else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
            else if (k === 'style') node.style.cssText = v;
            else node.setAttribute(k, v === true ? '' : v);
        }
        for (const kid of kids.flat()) if (kid != null && kid !== false) node.append(kid.nodeType ? kid : document.createTextNode(kid));
        return node;
    }
    function toast(message, bad) {
        const t = $('toast');
        t.textContent = message; t.className = bad ? 'bad' : ''; t.hidden = false;
        clearTimeout(toast.timer); toast.timer = setTimeout(() => { t.hidden = true; }, bad ? 7000 : 3500);
    }
    const fail = error => toast(error.message || String(error), true);
    const clock = seconds => seconds == null ? '' : seconds >= 90 ? `${Math.round(seconds / 60)} min` : `${Math.max(1, Math.round(seconds))} s`;
    function stop() { clearInterval(timer); timer = null; }
    function poll(fn, every) { stop(); timer = setInterval(() => fn().catch(() => {}), every); }

    // ── routes ──
    function route() {
        stop();
        const [, name, id] = location.hash.split('/');
        const shown = name === 'new' ? Wizard.show(view(), null) : name === 'edit' && id ? Wizard.show(view(), id)
            : name === 'build' && id ? building(id) : home();
        return Promise.resolve(shown).catch(fail);
    }

    // ── home: the library ──
    async function home() {
        const { worlds } = await api.get('/api/app/worlds');
        const grid = h('div', { class: 'grid' });
        const draw = list => {
            grid.replaceChildren(h('div', { class: 'card new', onclick: () => { location.hash = '#/new'; } },
                h('div', { class: 'plus' }, '+'), h('b', {}, 'New world'), h('span', { class: 'help' }, 'Choose a planet and its peoples, then watch their history.')),
                ...list.map(card));
        };
        view().replaceChildren(h('h1', {}, 'Your worlds'),
            h('p', { class: 'help' }, worlds.length ? 'Open a world to watch its history, or make a new one.' : 'Nothing here yet. Make your first world.'), grid);
        draw(worlds);
        if (worlds.some(w => w.state === 'building')) poll(async () => { if (location.hash === '' || location.hash === '#/') draw((await api.get('/api/app/worlds')).worlds); }, 2000);
    }

    function card(w) {
        const pic = h('div', { class: 'pic', style: w.thumbnail ? `background-image:url(/api/app/thumbnail?id=${w.id}&t=${encodeURIComponent(w.created)})` : '' }, w.thumbnail ? '' : 'Not built yet');
        const state = w.state === 'ready' ? h('span', { class: 'badge ready' }, 'Ready')
            : w.state === 'building' ? h('span', { class: 'badge building' }, 'Building')
            : h('span', { class: 'badge' }, 'Not built');
        const stale = w.state === 'ready' && w.stale.length ? h('span', { class: 'badge stale', title: w.stale.join('\n') }, 'Planet changed') : null;
        const buttons = [];
        if (w.state === 'ready') {
            const enter = h('button', { class: 'primary', onclick: () => open(w.id).catch(fail) }, 'Open');
            api.get(`/api/app/histories?id=${w.id}`).then(({ histories }) => {      // say so when opening carries one on
                if (histories.length) { enter.textContent = `Continue (year ${histories[0].year})`; enter.title = `Carries on “${histories[0].name}”, saved last`; }
            }).catch(() => {});
            buttons.push(enter, h('button', { onclick: () => saves(w).catch(fail) }, 'Saved histories'));
        }
        if (w.state === 'unbuilt' || stale) buttons.push(h('button', { class: w.state === 'unbuilt' ? 'primary' : '', onclick: () => build(w.id).catch(fail) }, w.state === 'unbuilt' ? 'Build planet' : 'Rebuild planet'));
        if (w.state === 'building') buttons.push(h('button', { class: 'primary', onclick: () => { location.hash = `#/build/${w.id}`; } }, 'Watch build'));
        buttons.push(h('button', { onclick: () => { location.hash = `#/edit/${w.id}`; } }, 'Settings'),
            h('button', { onclick: () => duplicate(w).catch(fail) }, w.state === 'ready' ? 'New history on this planet' : 'Copy'),
            h('button', { onclick: () => rename(w).catch(fail) }, 'Rename'),
            h('button', { class: 'danger', onclick: () => remove(w).catch(fail) }, 'Delete'));
        return h('div', { class: 'card' }, pic,
            h('div', { class: 'body' }, h('div', { class: 'name' }, w.name), h('div', { class: 'meta' }, state, stale, w.planet ? planetName(w.planet) : ''),
                h('div', { class: 'actions' }, ...buttons)));
    }
    const planetName = id => (presets.planets.find(p => p.id === id) || {}).name || '';

    /** Open a world where it was left: the history still loaded, else the one saved last (or `save`), else a new one. */
    async function open(id, save) {
        if (open.busy) return;
        open.busy = true;
        try {
            const now = await api.get('/api/app/current');
            const running = !save && now.world === id && (await api.get('/api/history/status')).frames.length > 0;
            if (!running) {
                const saved = save || (await api.get(`/api/app/histories?id=${id}`)).histories[0];
                toast(saved ? `Loading the history saved at year ${saved.year}…` : 'Opening the world…');
                await api.post('/api/app/open', { id });
                if (saved) await api.post('/api/app/history_load', { history: saved.id });
            }
            location.href = '/#atlas';                    // the realm map is the first thing seen of a world
        } finally { open.busy = false; }
    }
    async function build(id) { await api.post('/api/app/build', { id }); location.hash = `#/build/${id}`; }
    async function duplicate(w) {
        const name = prompt(w.state === 'ready' ? 'Name for the new world (same planet, a new history):' : 'Name for the copy:', `${w.name} (copy)`);
        if (name === null) return;
        await api.post('/api/app/duplicate', { id: w.id, name }); toast('Done'); route();
    }
    async function rename(w) {
        const name = prompt('New name:', w.name);
        if (!name) return;
        await api.post('/api/app/rename', { id: w.id, name }); route();
    }
    async function remove(w) {
        if (!confirm(`Delete "${w.name}" and its saved histories? This cannot be undone.`)) return;
        await api.post('/api/app/delete', { id: w.id }); route();
    }
    async function saves(w) {
        const { histories } = await api.get(`/api/app/histories?id=${w.id}`);
        const dialog = h('dialog', {});
        const close = () => { dialog.close(); dialog.remove(); };
        const list = h('ul', { class: 'saves' }, histories.length ? histories.map(s => h('li', {},
            h('span', {}, h('b', {}, s.name), ` (year ${s.year}, ${s.mb} MB${s.kind === 'state' ? ', opens at once' : s.kind === 'recipe' ? ', played again on opening' : ''}, ${new Date(s.saved).toLocaleString()})`),
            h('button', { class: 'primary', onclick: () => { close(); open(w.id, s).catch(fail); } }, 'Continue'),   // (closed first: a message under it is not seen)
            h('button', { class: 'danger', onclick: async () => { if (!confirm('Delete this saved history?')) return; try { await api.post('/api/app/open', { id: w.id }); await api.post('/api/app/history_delete', { history: s.id }); close(); saves(w); } catch (e) { fail(e); } } }, 'Delete')))
            : h('li', {}, 'None yet. Save a history from the viewer while it runs.'));
        dialog.append(h('h2', {}, `Saved histories of ${w.name}`), list, h('div', { class: 'buttons' }, h('button', { onclick: close }, 'Close')));
        document.body.append(dialog); dialog.showModal();
    }

    // ── watching a build ──
    async function building(id) {
        const bar = h('i'), stage = h('p', { class: 'stage' }, 'Starting...'), left = h('p', { class: 'help' }), big = h('div', { class: 'big' }, '0%');
        const actions = h('div', { class: 'buttons' });
        const meta0 = await api.get(`/api/app/world?id=${id}`);
        view().replaceChildren(h('h1', {}, `Building ${meta0.meta.name}`),
            h('p', { class: 'help' }, 'The planet is being made from its plates up. This takes a minute or two; you can leave this page and come back.'),
            h('div', { class: 'panel' }, big, h('div', { class: 'bar' }, bar), stage, left, actions));
        let job = meta0.meta.job;
        const cancel = h('button', { class: 'danger', onclick: async () => { try { await api.post('/api/app/cancel', { job }); } catch (e) { fail(e); } } }, 'Cancel');
        const tick = async () => {
            if (!job) { const m = (await api.get(`/api/app/world?id=${id}`)).meta; job = m.job; if (!job) return finished(m.state === 'ready' ? { state: 'done' } : { state: 'cancelled' }); }
            const s = await api.get(`/api/app/job?id=${job}`);
            bar.style.width = `${Math.round(s.fraction * 100)}%`; big.textContent = `${Math.round(s.fraction * 100)}%`;
            stage.textContent = s.state === 'running' ? (s.stage || 'Starting...') : '';
            left.textContent = s.state === 'running' ? `${clock(s.seconds)} so far${s.left != null ? `, about ${clock(s.left)} to go` : ''}` : '';
            if (s.state === 'running') actions.replaceChildren(cancel); else finished(s);
        };
        const finished = s => {
            stop();
            if (s.state === 'done') {
                bar.style.width = '100%'; big.textContent = '100%'; stage.textContent = 'Your world is ready.'; left.textContent = '';
                actions.replaceChildren(h('button', { class: 'primary', onclick: () => open(id).catch(fail) }, 'Open the world'), h('button', { onclick: () => { location.hash = '#/'; } }, 'Back to your worlds'));
            } else {
                stage.textContent = s.state === 'cancelled' ? 'The build was cancelled.' : (s.error || 'The build failed.'); stage.className = s.state === 'failed' ? 'error' : 'stage';
                actions.replaceChildren(h('button', { class: 'primary', onclick: () => build(id).catch(fail) }, 'Try again'), h('button', { onclick: () => { location.hash = `#/edit/${id}`; } }, 'Change settings'), h('button', { onclick: () => { location.hash = '#/'; } }, 'Back to your worlds'));
            }
        };
        await tick();
        if (timer === null && job) poll(tick, 1000);
    }

    // ── library folder and about ──
    async function folder() {
        const info = await api.get('/api/app/library');
        $('folderNow').textContent = info.path; $('folderFree').textContent = `${info.free_gb} GB free`;
        $('folderPath').value = ''; $('folderError').textContent = '';
        $('folderPath').disabled = $('folderApply').disabled = $('folderMove').disabled = info.fixed;
        if (info.fixed) $('folderError').textContent = 'This folder is set by the HISTSIM_HOME setting of this computer.';
        $('folderDialog').showModal();
    }
    async function applyFolder() {
        try {
            await api.post('/api/app/library', { path: $('folderPath').value, move: $('folderMove').checked });
            $('folderDialog').close(); toast('The library is now in the new folder'); route();
        } catch (e) { $('folderError').textContent = e.message; }
    }

    async function start() {
        try { [schema, presets] = await Promise.all([api.get('/api/app/schema'), api.get('/api/app/presets')]); }
        catch (e) { view().replaceChildren(h('p', { class: 'error' }, `Cannot reach histsim: ${e.message}`)); return; }
        $('folderButton').addEventListener('click', () => folder().catch(fail));
        $('folderApply').addEventListener('click', applyFolder);
        $('aboutButton').addEventListener('click', () => $('aboutDialog').showModal());
        window.addEventListener('hashchange', () => route());
        route();
    }
    return { start, api, h, $, toast, fail, clock, poll, stop, get schema() { return schema; }, get presets() { return presets; }, build, open };
})();
