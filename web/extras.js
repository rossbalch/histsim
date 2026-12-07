'use strict';

// The economy, climate and characters of a history: wealth in the info panel, the technology table, the climate
// strip and the gallery of character cards. Each part hides itself where the scenario leaves it off. History
// (history.js) calls moments() with the moment shown, and placeLines() for a clicked settlement.
// Recorded frames carry compact wealth, technology, regime, climate and card data, so a year looked back to is shown
// at once. Only what a frame lacks (a place's arms and goods, a realm's money, one card's bonds, or any frame made by
// an older run) makes the server re-run the history to that year (and remember a few).
const Extras = (() => {
    const el = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
    const count = v => Math.round(v).toLocaleString();
    const SPELLS = { cold: '#8fd3ff', warm: '#ff9f40', dry: '#ffcc55', wet: '#4f8fff' };
    const HOW = { local: 'found locally', trade: 'learned by trade', spread: 'spread from a neighbour', leap: 'a leap', cascade: 'followed on from another' };
    const ATTRS = ['might', 'cunning', 'ambition', 'mercy', 'zeal', 'curiosity', 'charm', 'wisdom'];
    const flag = name => !!world.scenario[name];
    let keys = { climate: '', tech: '', cards: '', regimes: '' };
    let offered = false;

    const query = (ctx, ...more) => {
        const q = new URLSearchParams();
        if (ctx.year !== null) q.set('year', ctx.year);
        for (const [k, v] of more) if (v !== '' && v !== undefined) q.set(k, v);
        const text = q.toString();
        return text ? '?' + text : '';
    };
    const report = error => { $('historyError').textContent = error.message; };

    function start() {
        $('openTech').hidden = !flag('economy');
        $('openGallery').hidden = !flag('characters');
        $('climateBox').hidden = !flag('climate');
        $('openTech').addEventListener('click', () => { hideOthers('technology'); $('technology').hidden = false; keys.tech = ''; if (last) moments(last).catch(report); });
        $('openGallery').addEventListener('click', () => { hideOthers('gallery'); $('gallery').hidden = false; keys.cards = ''; if (last) moments(last).catch(report); });
        $('closeTech').addEventListener('click', () => { $('technology').hidden = true; });
        $('closeGallery').addEventListener('click', () => { $('gallery').hidden = true; });
        for (const id of ['cardCalling', 'cardRarity', 'cardSpecies', 'cardMost']) $(id).addEventListener('change', () => { keys.cards = ''; if (last) moments(last).catch(report); });
    }

    function hideOthers(keep) {
        for (const id of ['tongues', 'kingdoms', 'technology', 'gallery']) if (id !== keep) $(id).hidden = true;
    }

    function reset() {
        keys = { climate: '', tech: '', cards: '', regimes: '' };
        $('regimeNow').textContent = '';
        $('regimeChart').getContext('2d').clearRect(0, 0, 400, 400);
        $('regimeKey').replaceChildren();
        $('techTable').replaceChildren(); $('cardList').replaceChildren(); $('cardDetail').replaceChildren();
        $('climateNow').textContent = '';
        $('climateChart').getContext('2d').clearRect(0, 0, 400, 400);
        offered = false;
    }

    let last = null;
    /** Bring the climate strip and any open panel to the moment shown. ctx: { status, year (null: now), moment }. */
    async function moments(ctx) {
        last = ctx;
        if (!ctx.status?.frames.length) return;
        if (flag('climate')) await climate(ctx);
        if (flag('politics')) await regimes(ctx);
        if (flag('economy') && !$('technology').hidden) await technology(ctx);
        if (flag('characters') && !$('gallery').hidden) await gallery(ctx);
    }

    // ── climate ──
    async function climate(ctx) {
        if (keys.climate === ctx.moment) return;
        const data = await get('/api/history/climate' + query(ctx));
        keys.climate = ctx.moment;
        $('climateBox').hidden = !data.enabled;
        if (!data.enabled) return;
        const warm = data.degrees >= 0 ? '+' : '';
        const wet = data.rain >= 0 ? '+' : '';
        const now = data.spells.filter(s => s.start <= data.year && data.year <= s.end).map(s => s.kind);
        $('climateNow').textContent = `Year ${data.year.toLocaleString()}: ${warm}${data.degrees.toFixed(1)} °C, rain ${wet}${Math.round(100 * data.rain)} %`
            + (now.length ? `; a ${now.join(' and ')} spell` : '') + '.';
        const canvas = $('climateChart'), g = canvas.getContext('2d'), w = canvas.width, h = canvas.height;
        g.clearRect(0, 0, w, h);
        const last = Math.max(data.year, 1), x = y => y / last * (w - 2) + 1;
        for (const s of data.spells) {                       // spells as bands behind the lines
            g.fillStyle = SPELLS[s.kind] + '55';
            g.fillRect(x(s.start), 0, Math.max(1.5, x(Math.min(s.end, last)) - x(s.start)), h);
        }
        g.strokeStyle = '#ffffff30'; g.lineWidth = 1; g.beginPath(); g.moveTo(0, h / 2); g.lineTo(w, h / 2); g.stroke();
        const swing = Math.max(2.5, ...data.series.map(r => Math.abs(r[1])));
        const rainSwing = Math.max(0.25, ...data.series.map(r => Math.abs(r[2])));
        for (const [col, scale, colour] of [[1, swing, '#ff8a5c'], [2, rainSwing, '#6fb4ff']]) {
            g.strokeStyle = colour; g.lineWidth = 1.3; g.beginPath();
            data.series.forEach((r, i) => g[i ? 'lineTo' : 'moveTo'](x(r[0]), h / 2 - r[col] / scale * (h / 2 - 3)));
            g.stroke();
        }
        $('climateKey').replaceChildren(...[['temperature', '#ff8a5c'], ['rain', '#6fb4ff'], ...Object.entries(SPELLS)].map(([n, c]) => {
            const i = el('i'); i.style.background = c; return el('span', {}, i, n);
        }));
    }

    // ── realms by regime: a stacked strip of standing realms over time, from the realms' regime logs ──
    async function regimes(ctx) {
        if (keys.regimes === ctx.moment) return;
        const data = await get('/api/history/regimes' + query(ctx));
        keys.regimes = ctx.moment;
        $('regimeBox').hidden = !data.enabled || !data.regimes.length;
        if (!data.enabled) return;
        const list = data.regimes;
        $('regimeNow').textContent = `Realms in year ${data.year.toLocaleString()}: ` + (list.filter(r => r.now).map(r => `${r.now} ${r.label}`).join(', ') || 'none')
            + `. ${data.changes} changes of regime so far.`;
        const canvas = $('regimeChart'), g = canvas.getContext('2d'), w = canvas.width, h = canvas.height;
        g.clearRect(0, 0, w, h);
        const top = Math.max(1, ...data.years.map((_, i) => list.reduce((s, r) => s + r.counts[i], 0)));
        const last = Math.max(data.year, 1), x = y => y / last * (w - 2) + 1, yy = v => h - v / top * (h - 2) - 1;
        const base = data.years.map(() => 0);
        list.forEach(r => {
            g.fillStyle = `rgb(${codeColour(r.code).map(Math.round)})`;
            g.beginPath();
            data.years.forEach((y, i) => g[i ? 'lineTo' : 'moveTo'](x(y), yy(base[i] + r.counts[i])));
            for (let i = data.years.length - 1; i >= 0; i--) g.lineTo(x(data.years[i]), yy(base[i]));
            g.fill();
            r.counts.forEach((c, i) => { base[i] += c; });
        });
        $('regimeKey').replaceChildren(...list.map(r => { const i = el('i'); i.style.background = `rgb(${codeColour(r.code).map(Math.round)})`; return el('span', {}, i, r.label); }));
    }

    // ── technologies ──
    async function technology(ctx) {
        if (keys.tech === ctx.moment) return;
        const data = await get('/api/history/economy' + query(ctx));
        keys.tech = ctx.moment;
        $('techYear').textContent = !data.enabled ? 'This scenario has no economy.'
            : `${data.now ? 'As things stand now, in' : 'As things stood in'} year ${data.year.toLocaleString()}: ${data.places} living settlements.`
            + (data.now || data.recorded ? '' : ' Re-run to that year.')
            + (data.lost ? ` ${data.lost} losses of knowledge so far.` : '');
        const head = el('tr', {}, ...['Technology', 'Age', 'Places that know it', 'First learned'].map(t => el('th', { textContent: t })));
        const rows = data.techs.map(t => { const row = el('tr', { className: t.places ? 'tech' : 'tech gone', title: t.places ? 'Click for the places that know it' : '' },
            el('td', { textContent: t.name }),
            el('td', { textContent: t.age }),
            el('td', { className: 'n', textContent: `${count(t.places)}${data.places ? ` (${Math.round(100 * t.places / data.places)} %)` : ''}` }),
            el('td', { textContent: t.first ? `year ${t.first.year}, ${HOW[t.first.how] ?? t.first.how}${t.first.place ? ` at ${t.first.place}` : ''}` : t.places ? 'before the record began (a founding skill)' : 'not yet' }));
            if (t.places) row.addEventListener('click', () => holders(ctx, t, row).catch(report));
            return row; });
        $('techTable').replaceChildren(head, ...rows);
    }

    /** Open or close the list of places that know one technology, under its row (from the recorded year's bitset). */
    async function holders(ctx, t, row) {
        if (row.nextSibling?.className === 'holders') { row.nextSibling.remove(); return; }
        const data = await get('/api/history/tech_places' + query(ctx, ['tech', t.id]));
        const shown = data.places.slice().sort((a, b) => b.wealth - a.wealth).slice(0, 60);
        const text = shown.map(p => `${p.name} (${Math.round(100 * p.wealth)} %)`).join(', ') + (data.places.length > shown.length ? `, and ${data.places.length - shown.length} more` : '');
        row.after(el('tr', { className: 'holders' }, el('td', { colSpan: 4, textContent: `Known in ${data.places.length} places, the richest first: ${text}` })));
    }

    // ── characters ──
    function offerFilters(data) {
        if (offered) return;
        offered = true;
        $('cardCalling').replaceChildren(new Option('Any calling', ''), ...data.callings.map(c => new Option(c, c)));
        $('cardRarity').replaceChildren(new Option('Any rarity', ''), ...data.rarities.map(c => new Option(c, c)));
        $('cardSpecies').replaceChildren(new Option('Any people', ''), ...data.species.map(s => new Option(s.name, s.id)));
    }

    async function gallery(ctx) {
        const filters = ['cardCalling', 'cardRarity', 'cardSpecies', 'cardMost'].map(id => $(id).value);
        const key = `${ctx.moment}:${filters}`.replace(/:(\d+):/, (_, y) => `:${Math.floor(+y / 50)}:`);
        if (keys.cards === key) return;
        const data = await get('/api/history/cards' + query(ctx, ['calling', $('cardCalling').value], ['rarity', $('cardRarity').value],
            ['species', $('cardSpecies').value], ['most', $('cardMost').value || 60]));
        keys.cards = key;
        if (!data.enabled) { $('cardSummary').textContent = 'This scenario has no characters.'; $('cardList').replaceChildren(); return; }
        offerFilters(data);
        const s = data.summary;
        $('cardSummary').textContent = `${s.cards} people with cards of ${s.characters} named, ${s.bonds} bonds. `
            + (data.cards.length ? `Showing ${data.cards.length}, greatest first; deeds as they stood then.` : 'No cards match.');
        $('cardList').replaceChildren(...data.cards.map(card));
    }

    function card(c) {
        const art = el('img', { className: 'portrait', alt: `Portrait of ${c.name}`, width: 120, height: 120, loading: 'lazy', src: `/api/history/portrait?id=${c.id}&size=120` });
        const attrs = el('div', { className: 'attrs' }, ...ATTRS.map(a => el('span', { title: `${a} ${c.attributes[a]}`, textContent: `${a.slice(0, 3)} ${c.attributes[a]}` })));
        const bonds = c.bonds.map(b => {
            const button = el('button', { type: 'button', textContent: b.name, title: b.because?.join('; ') ?? '' });
            button.addEventListener('click', () => open(b.with).catch(report));
            return el('li', {}, `${b.kind}: `, button);
        });
        return el('article', { className: `card ${c.rarity}` },
            el('div', { className: 'top' }, art, el('div', {},
                el('h3', { textContent: c.name }),
                c.epithet ? el('p', { className: 'epithet', textContent: c.epithet }) : '',
                el('p', { textContent: `${c.species} ${c.calling}` }),
                el('p', { className: 'rarity', textContent: c.rarity }),
                el('p', { className: 'years', textContent: `${c.born}–${c.died ?? 'now'}` + (c.home ? `, of ${c.home}` : '') }))),
            attrs,
            el('p', { className: 'traits', textContent: c.traits.join(', ') }),
            el('ul', { className: 'deeds' }, ...c.deeds.slice(0, 4).map(d => el('li', {}, el('b', { textContent: d.year }), ` ${d.text}`))),
            bonds.length ? el('ul', { className: 'bonds' }, ...bonds.slice(0, 8)) : '');
    }

    /** One card, by id, shown above the list (reached by clicking a bond). */
    async function open(id) {
        const c = await get(`/api/history/card?id=${id}` + (last && last.year !== null ? `&year=${last.year}` : ''));
        const close = el('button', { type: 'button', textContent: 'Close card' });
        close.addEventListener('click', () => $('cardDetail').replaceChildren());
        $('cardDetail').replaceChildren(el('div', { className: 'cardRow' }, card(c), close));
        $('cardDetail').scrollIntoView({ block: 'nearest' });
    }

    // ── a settlement's economy, for the info panel ──
    async function placeLines(id, atYear) {
        if (!flag('economy')) return null;
        const e = await get(`/api/history/place_economy?settlement=${id}` + atYear);
        if (!e.enabled || e.wealth === null) return null;
        const wealth = e.wealth >= 0.75 ? 'rich' : e.wealth >= 0.55 ? 'comfortable' : e.wealth >= 0.4 ? 'middling' : e.wealth >= 0.2 ? 'poor' : 'very poor';
        const box = el('dl', { className: 'economy' });
        const add = (k, v) => box.append(el('dt', { textContent: k }), el('dd', { textContent: v }));
        add('Wealth', `${Math.round(100 * e.wealth)} % (${wealth})`);
        add('Arms', `${Math.round(100 * e.arms)} %`);
        add('Technologies', `${e.techs} of ${e.of}`);
        add('Best goods', e.goods.length ? e.goods.join(', ') : 'none to speak of');
        return box;
    }

    return { start, reset, moments, placeLines, open };
})();
