'use strict';
// The plan of one settlement: drawn by the server as SVG in named layers, shown here to pan and zoom, with each layer
// switched on or off, and saved as SVG or PNG as it is shown.
(() => {
    const $ = id => document.getElementById(id);
    const query = new URLSearchParams(location.search);
    const year = query.get('year');
    const LAYERS_KEY = 'histsim.town.layers';
    let svg = null, whole = null, view = null, shown = null, wanted = 0;

    async function get(address) {
        const reply = await fetch(address);
        const body = await reply.json();
        if (!reply.ok) throw new Error(body.error ?? reply.statusText);
        return body;
    }
    const count = n => n.toLocaleString('en-GB');
    const atYear = lead => year === null ? '' : `${lead}year=${encodeURIComponent(year)}`;

    // ── layers ──
    const boxes = [...document.querySelectorAll('#bar [data-layer]')];
    function remembered() {
        try { return new Set(JSON.parse(localStorage.getItem(LAYERS_KEY)) ?? []); } catch { return new Set(); }
    }
    function layers() {
        for (const box of boxes) $('plan').classList.toggle(`hide-${box.dataset.layer}`, !box.checked);
        try { localStorage.setItem(LAYERS_KEY, JSON.stringify(boxes.filter(b => !b.checked).map(b => b.dataset.layer))); } catch { /* private window */ }
    }

    // ── looking about ──
    const apply = () => svg?.setAttribute('viewBox', view.join(' '));
    /** The plan point under a point of the screen (the picture keeps its shape within the space). */
    function under(clientX, clientY) {
        const m = svg.getScreenCTM().inverse();
        return [m.a * clientX + m.c * clientY + m.e, m.b * clientX + m.d * clientY + m.f];
    }
    function controls() {
        const plan = $('plan');
        let drag = null;
        plan.addEventListener('pointerdown', e => { if (!svg) return; drag = under(e.clientX, e.clientY); plan.setPointerCapture(e.pointerId); plan.classList.add('dragging'); });
        plan.addEventListener('pointermove', e => {
            if (!drag) return;
            const now = under(e.clientX, e.clientY);
            view[0] += drag[0] - now[0]; view[1] += drag[1] - now[1];
            apply();
        });
        for (const end of ['pointerup', 'pointercancel']) plan.addEventListener(end, () => { drag = null; plan.classList.remove('dragging'); });
        plan.addEventListener('wheel', e => {
            if (!svg) return;
            e.preventDefault();
            const [x, y] = under(e.clientX, e.clientY);
            const wide = Math.min(whole[2] * 1.5, Math.max(40, view[2] * Math.exp(e.deltaY * 0.0015)));
            const k = wide / view[2];
            view = [x - (x - view[0]) * k, y - (y - view[1]) * k, wide, view[3] * k];
            apply();
        }, { passive: false });
        $('whole').addEventListener('click', () => { if (svg) { view = [...whole]; apply(); } });
        const hidden = remembered();
        for (const box of boxes) { box.checked = !hidden.has(box.dataset.layer); box.addEventListener('change', layers); }
        layers();
        $('save').addEventListener('click', () => save().catch(error => { $('status').textContent = `No export: ${error.message}`; }));
        $('town').addEventListener('change', () => show(+$('town').value));
    }

    // ── export ──
    /** The part of the plan on screen, in plan units. */
    function onScreen() {
        const r = svg.getBoundingClientRect();
        const [x0, y0] = under(r.left, r.top), [x1, y1] = under(r.right, r.bottom);
        const left = Math.max(x0, 0), top = Math.max(y0, 0);
        return [left, top, Math.max(Math.min(x1, whole[2]) - left, 1), Math.max(Math.min(y1, whole[3]) - top, 1)];
    }
    function download(blob, name) {
        const link = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: name });
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    }
    async function save() {
        const format = $('format').value, box = $('cropped').checked ? onScreen() : whole;
        const copy = svg.cloneNode(true);
        for (const check of boxes) if (!check.checked) copy.querySelectorAll(`.l-${check.dataset.layer}`).forEach(el => el.remove());
        // a name plate and scale bar sit in the corners of the whole plan: a part of it leaves them behind
        const wide = format === 'svg' ? box[2] : +format, high = Math.round(wide * box[3] / box[2]);
        copy.setAttribute('viewBox', box.join(' '));
        copy.setAttribute('width', Math.round(wide));
        copy.setAttribute('height', format === 'svg' ? Math.round(box[3]) : high);
        const text = new XMLSerializer().serializeToString(copy);
        const file = `${shown.name.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || 'town'}-year-${shown.year}`;
        const blob = new Blob([text], { type: 'image/svg+xml;charset=utf-8' });
        if (format === 'svg') { download(blob, `${file}.svg`); $('status').textContent = ''; return; }
        $('status').textContent = 'Drawing the picture…';
        $('save').disabled = true;
        const url = URL.createObjectURL(blob);
        try {
            const image = new Image();
            await new Promise((done, failed) => { image.onload = done; image.onerror = () => failed(new Error('the plan could not be drawn')); image.src = url; });
            const canvas = Object.assign(document.createElement('canvas'), { width: Math.round(wide), height: high });
            canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
            const png = await new Promise(done => canvas.toBlob(done, 'image/png'));
            if (!png) throw new Error('that size is too large for this browser: choose a smaller one');
            download(png, `${file}.png`);
            $('status').textContent = '';
        } finally {
            URL.revokeObjectURL(url);
            $('save').disabled = false;
        }
    }

    // ── the plan ──
    async function show(id) {
        const ask = ++wanted;
        $('status').textContent = 'Drawing the town…';
        $('save').disabled = true;
        try {
            const town = await get(`/api/history/town?settlement=${id}${atYear('&')}`);
            if (ask !== wanted) return;
            const parsed = new DOMParser().parseFromString(town.svg, 'image/svg+xml').documentElement;
            if (parsed.nodeName !== 'svg') throw new Error('the plan came out broken');
            svg = document.importNode(parsed, true);
            whole = svg.getAttribute('viewBox').split(/\s+/).map(Number);
            view = [...whole];
            // nothing is drawn past the edge of the plan, whatever the shape of the window
            const NS = 'http://www.w3.org/2000/svg';
            const page = document.createElementNS(NS, 'g'), clip = document.createElementNS(NS, 'clipPath');
            const edge = document.createElementNS(NS, 'rect');
            ['x', 'y', 'width', 'height'].forEach((key, i) => edge.setAttribute(key, whole[i]));
            clip.id = 'page';
            clip.append(edge);
            page.setAttribute('clip-path', 'url(#page)');
            page.append(...svg.childNodes);
            svg.append(clip, page);
            shown = town;
            $('plan').replaceChildren(svg);
            const facts = [`${town.name}, year ${count(town.year)}: ${count(town.people)} people (${town.species})${town.capital ? ', seat of its realm' : ''}.`,
                `On ${town.ground}${town.river ? ', by a river' : ''}${town.coast ? ', on the coast' : ''}; ${town.building}${town.walls ? ', walled' : ''}.`];
            const per = (town.metres_per_unit || 1) ** 2;
            if (per > 1) facts.push(`Too great to draw house by house: each house on the plan stands for a block of about ${count(per)}, and the scale bar is ${town.metres_per_unit} times as wide.`);
            if (town.drawn * per < town.people * 0.98) facts.push(`The plan shows its old heart, home to about ${count(town.drawn * per)}.`);
            if (town.peak > town.people * 1.3) facts.push(`Once home to ${count(town.peak)}, it has streets now deserted.`);
            if (town.works && town.works.length) facts.push(`Its works: ${town.works.map(([name, k]) => (k > 1 ? `${name} ×${k}` : name)).join(', ')}.`);
            if (town.peoples && town.peoples.length) facts.push(`Other peoples live here: ${town.peoples.map(([name, share]) => `${name} (${Math.round(share * 100)}%)`).join(', ')}.`);
            if (town.faiths && town.faiths.length) facts.push(`Faiths: ${town.faiths.join(', ')}.`);
            facts.push('Districts are a picture: tinted violet for the noble, amber for merchants, green for artisans, brown for the lower town, grey for works, blue for the learned, red for the garrison and teal for other peoples. Their classes follow the town\'s wealth, trade and technology that year.');
            $('about').textContent = facts.join(' ');
            document.title = `${town.name}: town plan`;
            $('save').disabled = false;
            $('status').textContent = '';
        } catch (error) {
            if (ask !== wanted) return;
            svg = null; $('plan').replaceChildren(); $('about').textContent = '';
            $('status').textContent = `No plan: ${error.message}`;
        }
    }

    async function start() {
        controls();
        let id = query.has('id') ? +query.get('id') : null;
        try {
            const network = await get('/api/history/network' + atYear('?'));
            const places = [...network.places].sort((a, b) => b.size - a.size);
            $('town').replaceChildren(...places.map(p => new Option(`${p.name || `Settlement ${p.id}`} (${count(p.size)})`, p.id)));
            if (id === null) id = places[0]?.id ?? null;
        } catch (error) {
            $('status').textContent = `No settlements: ${error.message}`;
            return;
        }
        if (id === null) { $('status').textContent = 'Nobody has founded a settlement yet.'; return; }
        $('town').value = id;
        await show(id);
    }

    start();
})();
