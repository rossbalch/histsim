'use strict';
// The chronicle book: the recorded history set out as a book, with arms, portraits and pieces of the map. Every word
// comes from the records and a few set phrases; nothing is made up and no language model is used.
(() => {
    const $ = id => document.getElementById(id);
    const get = async (path, type) => {
        const r = await fetch(path);
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
        return type ? new type(await r.arrayBuffer()) : r.json();
    };
    function el(tag, attrs, ...kids) {
        const node = document.createElement(tag);
        for (const [k, v] of Object.entries(attrs || {})) if (k === 'text') node.textContent = v; else node.setAttribute(k, v);
        for (const kid of kids.flat()) if (kid != null && kid !== '') node.append(kid);
        return node;
    }
    const sheet = (...kids) => el('section', { class: 'sheet' }, ...kids);
    const number = v => Math.round(v).toLocaleString();
    const pick = (list, n) => list[Math.abs(n * 2654435761 % 9973) % list.length];
    const ORDINAL = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth', 'Ninth', 'Tenth', 'Eleventh', 'Twelfth'];
    const plural = (n, one, many = one + 's') => `${n === 0 ? 'no' : number(n)} ${n === 1 ? one : many}`;
    const joined = list => list.length < 2 ? list.join('') : `${list.slice(0, -1).join(', ')} and ${list.at(-1)}`;

    let world, status, raster;

    // ── what an age was like, from the kinds of things recorded in it ──
    const NATURE = /^(flood|earthquake|eruption|tsunami|drought|glacier_|sea_|delta_|coast_|river_|climate_)/;
    const THEMES = [
        [/^(war|battle|conquered|sacked|razed|town_taken|rising|coup)/, 'War', ['It was an age of swords.', 'Few who lived then knew a long peace.', 'Armies were seldom idle.']],
        [/^(plague|famine|disease|migration)/, 'Hardship', ['It was an age of lean years.', 'Hunger and sickness walked the roads.']],
        [/^(faith|prophet|temple)/, 'Faith', ['New altars were raised, and old ones abandoned.', 'Prophets were listened to.']],
        [/^(realm_founded|founded|succession)/, 'Crowns', ['New banners were raised over old fields.', 'It was an age of beginnings.']],
        [/^(discovery|institution|mining)/, 'Learning', ['It was an age of clever hands.', 'Much was found out that had not been known.']],
        [NATURE, 'Upheaval', ['The earth itself was restless.', 'Sky and ground turned against the living.']],
    ];
    /** The doings of people, and of nature only what killed or reshaped (a few of those). */
    function worthTelling(lines) {
        const people = lines.filter(l => !NATURE.test(l.kind)), nature = lines.filter(l => NATURE.test(l.kind) && !/few died/.test(l.text));
        const some = nature.filter((l, i) => i % Math.max(1, Math.ceil(nature.length / 3)) === 0);
        return [...people, ...some].sort((a, b) => a.year - b.year || a.id - b.id);
    }
    function theme(lines) {
        let best = null, most = 0;
        for (const t of THEMES) {
            if (t[1] === 'Upheaval' && best) break;              // (nature names an age only when people did little)
            const n = lines.filter(l => t[0].test(String(l.kind))).length;
            if (n > most) { most = n; best = t; }
        }
        return best || [null, 'Quiet', ['Little troubled the land that the chroniclers thought worth the ink.']];
    }

    // ── pieces of the map ──
    async function loadRaster() {
        const [elev, water, cell] = await Promise.all([get('/api/raster_elevation_m', Int16Array), get('/api/raster_water', Uint8Array), get('/api/raster_cell', Int32Array)]);
        return { elev, water, cell, W: world.raster.width, H: world.raster.height };
    }
    /** A canvas of the world round (lat, lon), `span` degrees wide: parchment, coasts, heights, a realm and its towns. */
    function mapPiece(lat, lon, span, owner, realm, places, w = 720, h = 420) {
        const canvas = el('canvas', { class: 'map', width: w, height: h });
        const g = canvas.getContext('2d'), image = g.createImageData(w, h), px = image.data;
        const { elev, water, cell, W, H } = raster;
        const perPx = span / w, top = Math.min(90 - h * perPx, Math.max(-90, lat - h * perPx / 2)), north = top + h * perPx, west = lon - span / 2;
        const sample = (x, y) => {
            const fx = ((west + x * perPx + 540) % 360) / 360 * W, fy = (90 - (north - y * perPx)) / 180 * H;
            return Math.min(H - 1, Math.max(0, Math.floor(fy))) * W + (Math.floor(fx) % W + W) % W;
        };
        const mine = new Uint8Array(w * h), wet = new Uint8Array(w * h);
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
            const i = sample(x, y), q = y * w + x;
            wet[q] = water[i];
            mine[q] = owner && !water[i] && owner[cell[i]] === realm + 1 ? 1 : 0;
        }
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
            const q = y * w + x, i = sample(x, y);
            let rgb;
            if (wet[q]) rgb = [190, 208, 208];
            else {
                const e = Math.max(0, elev[i]), k = Math.min(1.1, Math.max(0.82, 1 + (elev[sample(x + 3, y + 3)] - elev[i]) / -2500));
                const high = Math.min(1, e / 3500);
                rgb = [(226 - 50 * high) * k, (212 - 62 * high) * k, (172 - 66 * high) * k];
                if (mine[q]) rgb = [rgb[0] * 0.9 + 22, rgb[1] * 0.82, rgb[2] * 0.82];
            }
            const coast = x + 1 < w && y + 1 < h && (!!wet[q] !== !!wet[q + 1] || !!wet[q] !== !!wet[q + w]);
            const border = x + 1 < w && y + 1 < h && !wet[q] && (mine[q] !== mine[q + 1] || mine[q] !== mine[q + w]);
            if (coast) rgb = [92, 74, 54];
            if (border) rgb = [122, 43, 43];
            px[4 * q] = rgb[0]; px[4 * q + 1] = rgb[1]; px[4 * q + 2] = rgb[2]; px[4 * q + 3] = 255;
        }
        g.putImageData(image, 0, 0);
        const boxes = [];
        for (const p of [...places].sort((a, b) => b.size - a.size)) {
            const x = (((p.at[1] - west) % 360 + 360) % 360) / perPx, y = (north - p.at[0]) / perPx;
            if (x < 10 || x > w - 10 || y < 20 || y > h - 4) continue;
            const capital = p.capital === true;
            Lore.settlement(g, x, y, p, capital, 'paper', 1.2);
            if (!p.name || (!capital && p.size < Lore.TOWN && boxes.length > 14)) continue;
            g.font = `${capital ? '600 15px' : '13px'} 'Palatino Linotype', Georgia, serif`;
            const box = [x + 12, y - 14, x + 12 + g.measureText(p.name).width, y + 2];
            if (boxes.some(b => b[0] < box[2] && box[0] < b[2] && b[1] < box[3] && box[1] < b[3])) continue;
            boxes.push(box);
            g.lineWidth = 3; g.strokeStyle = 'rgba(239,228,200,0.9)'; g.strokeText(p.name, x + 12, y - 3);
            g.fillStyle = '#3d2f20'; g.fillText(p.name, x + 12, y - 3);
        }
        return canvas;
    }

    // ── gathering ──
    async function gather() {
        const [now, current] = await Promise.all([get('/api/history/status'), get('/api/world')]);
        status = now; world = current;
        const end = status.year;
        const ages = Math.max(1, Math.min(8, Math.round(end / 500))), length = Math.ceil(end / ages / 50) * 50;
        const spans = [];
        for (let from = 0; from < end; from += length) spans.push([from, Math.min(end, from + length)]);
        const lines = await Promise.all(spans.map(async ([from, to]) =>
            worthTelling((await get(`/api/history/chronicle?year=${to}&most=1000`)).filter(l => l.year > from || from === 0))));
        const cards = await get('/api/history/cards?most=300').catch(() => ({ cards: [] }));
        // the realms that ever mattered: look at a spread of recorded years
        const frames = status.frames, step = Math.max(1, Math.floor(frames.length / 24)), years = frames.filter((f, i) => i % step === 0 || i === frames.length - 1);
        const seen = new Map();
        for (const list of await Promise.all(years.map(y => get(`/api/history/realms?year=${y}`).catch(() => []))))
            for (const r of list) {
                const had = seen.get(r.id);
                if (!had || (r.peak_people ?? r.people) >= (had.peak_people ?? had.people)) seen.set(r.id, r);
            }
        const great = [...seen.values()].sort((a, b) => (b.peak_people ?? b.people) - (a.peak_people ?? a.people)).slice(0, 8);
        return { end, spans, lines, cards: cards.cards || [], great, realms: seen.size };
    }

    const portrait = (c, size) => el('img', { src: `/api/history/portrait?id=${c.id}&size=${size}`, alt: `Portrait of ${c.name}`, width: size, height: size });
    const titled = c => c.name + (c.epithet ? ` ${c.epithet}` : '');
    const calling = c => `${c.species} ${c.calling}`.toLowerCase();

    // ── the pages ──
    function cover(d) {
        const places = [];
        return sheet(el('h1', { text: `The Chronicle of ${world.name}` }), el('p', { class: 'sub', text: `Being a true record of its peoples, realms and notable persons, to the year ${number(d.end)}` }),
            mapPiece(0, 0, 360, null, -1, places, 720, 360), el('p', { class: 'caption', text: 'The known world.' }));
    }
    function contents(d) {
        return el('section', { class: 'sheet', id: 'contents' }, el('h2', { text: 'Contents' }), el('div', { class: 'rule', text: '✦✦✦' }),
            el('p', { class: 'lead', text: `Here are set down ${plural(d.spans.length, 'age')} of the world. In them ${plural(d.realms, 'realm')} left a mark in these pages, and ${plural(d.cards.length, 'person', 'persons')} did enough to be remembered by name. The greatest of each are told at length further on.` }),
            el('h3', { text: 'The ages' }), el('ol', {}, d.spans.map(([a, b], i) => el('li', {}, el('a', { href: `#age${i}`, text: `The ${ORDINAL[i] || i + 1} Age: ${theme(d.lines[i])[1]} (years ${number(a)} to ${number(b)})` })))),
            el('h3', { text: 'Great realms' }), el('ol', {}, d.great.map(r => el('li', {}, el('a', { href: `#realm${r.id}`, text: `${r.name}, ${r.title}` })))));
    }
    function age(d, i) {
        const [from, to] = d.spans[i], lines = d.lines[i], t = theme(lines);
        const born = d.cards.filter(c => c.born > from - 20 && c.born <= to - 20).slice(0, 4);
        const kinds = pattern => lines.filter(l => pattern.test(String(l.kind))).length;
        const tally = [[kinds(/^realm_founded/), 'new realm'], [kinds(/^(war|battle|conquered|sacked|razed|town_taken)/), 'deed of war', 'deeds of war'], [kinds(/^(realm_fell|abandoned)/), 'fall'], [kinds(/^discovery/), 'discovery', 'discoveries'], [kinds(/^(plague|famine|disease)/), 'pestilence or dearth', 'pestilences and dearths']]
            .filter(x => x[0] > 0).map(x => plural(...x));
        const opening = `${pick(t[2], from + i)} The ${(ORDINAL[i] || String(i + 1)).toLowerCase()} age ran from the year ${number(from)} to the year ${number(to)}`
            + (tally.length ? `, and the chroniclers count in it ${joined(tally)}.` : '.');
        const told = lines.length > 60 ? lines.filter((l, k) => k % Math.ceil(lines.length / 60) === 0) : lines;
        return el('section', { class: 'sheet', id: `age${i}` },
            el('h2', { text: `The ${ORDINAL[i] || i + 1} Age` }), el('p', { class: 'sub', text: `of ${t[1]}` }),
            el('p', { class: 'lead', text: opening }),
            born.length ? el('div', { class: 'portraits' }, born.map(c => el('figure', {}, portrait(c, 110), el('figcaption', { text: `${titled(c)}, ${calling(c)}, born ${number(c.born)}` })))) : '',
            el('ol', { class: 'annals' }, told.map(l => el('li', {}, el('b', { text: `Year ${number(l.year)}` }), el('span', { text: l.text })))),
            told.length ? '' : el('p', { class: 'sub', text: 'Nothing is recorded.' }),
            told.length < lines.length ? el('p', { class: 'caption', text: `A choice of ${told.length} of the ${lines.length} things recorded.` }) : '');
    }
    async function realmPages(d) {
        const pages = [];
        for (const r of d.great) {
            const peak = Math.min(d.end, r.peak_year ?? d.end);
            const [full, net, owner] = await Promise.all([
                get(`/api/history/realm?id=${r.id}`), get(`/api/history/network?year=${peak}`),
                get(`/api/history/layer?key=realm&year=${peak}`, Float32Array).catch(() => null)]);
            const rulers = full.rulers || [], wars = full.wars || [];
            const seat = net.places.find(p => p.id === full.capital) || net.places.find(p => p.id === r.capital);
            const how = [`${r.name} arose in the year ${number(r.founded)}`,
                full.ended != null ? `and came to its end in the year ${number(full.ended)}` : 'and stands yet'].join(' ') + '.';
            const best = `At its greatest, about the year ${number(peak)}, it numbered ${number(r.peak_people ?? r.people)} souls in ${plural(r.peak_towns ?? r.towns, 'town')}.`;
            const crowned = rulers.length ? `${plural(rulers.length, 'ruler')} held it${rulers.length > 1 ? `; the first was ${rulers[0].full_name} and the last ${rulers.at(-1).full_name}` : `: ${rulers[0].full_name}`}.` : '';
            const fought = wars.length ? `It fought ${plural(wars.length, 'war')}, against ${joined([...new Set(wars.map(w => w.a === r.id ? w.b_name : w.a_name))].slice(0, 5))}.` : 'No war of its own is recorded.';
            const arms = full.emblem ? el('figure', { class: 'arms' }) : '';
            if (arms) { arms.innerHTML = full.emblem.svg; arms.append(el('figcaption', { text: full.emblem.blazon })); }
            let piece = '';
            if (seat) {
                const places = net.places.map(p => ({ ...p, capital: p.id === seat.id }));
                const own = owner ? places.filter(p => Math.abs(p.at[0] - seat.at[0]) < 30) : places;
                const wide = Math.max(24, Math.min(80, 16 + Math.sqrt(r.peak_towns ?? r.towns) * 6));
                piece = [mapPiece(seat.at[0], seat.at[1], wide, owner, r.id, own),
                    el('p', { class: 'caption', text: `The lands of ${r.name} about the year ${number(peak)}, and its seat at ${seat.name || 'an unnamed town'}.` })];
            }
            pages.push(el('section', { class: 'sheet', id: `realm${r.id}` }, el('h2', { text: r.name }), el('p', { class: 'sub', text: r.title }), arms,
                el('p', { class: 'lead', text: [how, best, crowned, fought].filter(Boolean).join(' ') }), piece,
                rulers.length ? [el('h3', { text: 'Its rulers' }), el('ol', { class: 'annals' }, rulers.slice(-24).map(x =>
                    el('li', {}, el('b', { text: number(x.crowned) }), el('span', { text: x.full_name }))))] : ''));
        }
        return pages;
    }
    function people(d) {
        const best = d.cards.slice(0, 24);
        return el('section', { class: 'sheet', id: 'people' }, el('h2', { text: 'People of note' }), el('p', { class: 'sub', text: 'The most remembered, greatest first' }),
            best.length ? best.map(c => el('article', { class: 'person' }, portrait(c, 130), el('div', {},
                el('h3', { text: titled(c) }),
                el('p', { class: 'rank', text: `${c.rarity} ${calling(c)}, ${number(c.born)} to ${c.died == null ? 'the present' : number(c.died)}${c.home ? `, of ${c.home}` : ''}` }),
                c.traits?.length ? el('p', { text: `Remembered as ${joined(c.traits)}.` }) : '',
                c.life?.length ? el('ul', { class: 'life' }, c.life.map(x => el('li', {}, el('b', { text: number(x.year) }), ` ${x.text}`)))
                    : (c.deeds || []).slice(0, 3).map(x => el('p', { text: `In ${number(x.year)}: ${x.text}` })))))
                : el('p', { class: 'sub', text: 'Nobody has yet done enough to be set down here.' }));
    }

    async function write() {
        const book = $('book');
        try {
            const d = await gather();
            if (!d.end) { book.replaceChildren(sheet(el('h2', { text: 'The pages are blank' }), el('p', { class: 'sub', text: 'No history has been lived yet. Press Play in the world viewer or the realm map, then write the book again.' }))); return; }
            raster ||= await loadRaster();
            document.title = `The Chronicle of ${world.name}`;
            const annals = el('div', { id: 'annals' }, d.spans.map((_, i) => age(d, i)));
            const realms = el('div', { id: 'realms' }, await realmPages(d));
            book.replaceChildren(cover(d), contents(d), annals, realms, people(d));
        } catch (error) {
            book.replaceChildren(sheet(el('p', { class: 'sub', text: `The book could not be written: ${error.message}` })));
        }
    }
    $('rewrite').addEventListener('click', write);
    // opened again after the history has moved on: write it afresh
    window.addEventListener('message', e => {
        if (e.origin === location.origin && e.data?.histsim === 'shown') get('/api/history/status').then(s => { if (s.year !== status?.year) write(); }).catch(() => {});
    });
    write();
})();
