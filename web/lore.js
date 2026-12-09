'use strict';

// What the realm map (atlas.js) and the world viewer (history.js) share: the glyphs and badges of wars and
// troubles, how the server's marks are gathered for drawing, migration arrows from two frames' headcounts, and the
// society panel of a few people of one stretch of land.
const Lore = (() => {
    const INK = '#4a3a28';
    const escape = text => String(text).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
    const PEOPLE_COLOURS = ['#a4472f', '#4d6688', '#4e7a35', '#8a5a9a', '#b08a2a', '#3f8a86'];

    const TROUBLE_KIND = {
        earthquake: 'quake', sundered: 'quake', eruption: 'volcano', flood: 'waves', sea_rose: 'waves', river_moved: 'waves',
        sea_fell: 'waves', plague: 'skull', famine: 'bowl', shortage: 'bowl', battle: 'swords', taken: 'swords',
        rising: 'flame', unrest: 'flame', coup: 'flame', realm_fell: 'crown', succession_crisis: 'crown', bankruptcy: 'coin',
    };
    const TROUBLE_WORD = {
        earthquake: 'Earthquake', sundered: 'Sundering', eruption: 'Eruption', flood: 'Flood', sea_rose: 'The sea rose',
        river_moved: 'A river moved', sea_fell: 'The sea fell', plague: 'Plague', famine: 'Famine', shortage: 'Shortage',
        battle: 'Battle', taken: 'Town taken', rising: 'Rising', unrest: 'Unrest', coup: 'Coup', realm_fell: 'A realm fell',
        succession_crisis: 'Succession crisis', bankruptcy: 'Bankruptcy',
    };
    const GLYPH_COLOUR = { quake: '#7a4a24', volcano: '#a8331f', waves: '#2f6f93', skull: '#3d3a36', bowl: '#8a6a1f',
        swords: '#7a2b2b', flame: '#b8501c', crown: '#8a6a1f', coin: '#8a6a1f' };

    /** The glyph of a kind of trouble, centred at (x, y), about r across. */
    function glyph(g, kind, x, y, r) {
        const c = GLYPH_COLOUR[kind] ?? INK;
        g.strokeStyle = c; g.fillStyle = c; g.lineWidth = Math.max(1.2, r / 5); g.lineCap = 'round'; g.lineJoin = 'round';
        g.beginPath();
        if (kind === 'quake') {
            g.moveTo(x - r * 0.15, y - r * 0.75); g.lineTo(x + r * 0.25, y - r * 0.25); g.lineTo(x - r * 0.25, y + r * 0.1);
            g.lineTo(x + r * 0.2, y + r * 0.45); g.lineTo(x - r * 0.05, y + r * 0.8); g.stroke();
        } else if (kind === 'volcano') {
            g.moveTo(x - r * 0.75, y + r * 0.6); g.lineTo(x - r * 0.2, y - r * 0.25); g.lineTo(x + r * 0.2, y - r * 0.25);
            g.lineTo(x + r * 0.75, y + r * 0.6); g.closePath(); g.fillStyle = '#6b4a34'; g.fill();
            g.beginPath(); g.moveTo(x, y - r * 0.35); g.lineTo(x - r * 0.25, y - r * 0.8); g.moveTo(x, y - r * 0.35); g.lineTo(x + r * 0.05, y - r * 0.9);
            g.moveTo(x, y - r * 0.35); g.lineTo(x + r * 0.3, y - r * 0.75); g.stroke();
        } else if (kind === 'waves') {
            for (const dy of [-0.3, 0.25]) {
                g.moveTo(x - r * 0.7, y + dy * r);
                g.quadraticCurveTo(x - r * 0.35, y + (dy - 0.3) * r, x, y + dy * r);
                g.quadraticCurveTo(x + r * 0.35, y + (dy + 0.3) * r, x + r * 0.7, y + dy * r);
            }
            g.stroke();
        } else if (kind === 'skull') {
            g.arc(x, y - r * 0.12, r * 0.5, 0, 2 * Math.PI); g.fill();
            g.fillRect(x - r * 0.28, y + r * 0.2, r * 0.56, r * 0.4);
            g.fillStyle = '#f4ecd6';
            g.beginPath(); g.arc(x - r * 0.2, y - r * 0.1, r * 0.13, 0, 2 * Math.PI); g.arc(x + r * 0.2, y - r * 0.1, r * 0.13, 0, 2 * Math.PI); g.fill();
        } else if (kind === 'bowl') {
            g.arc(x, y - r * 0.05, r * 0.6, 0, Math.PI); g.closePath(); g.fill();
            g.beginPath(); g.moveTo(x - r * 0.7, y - r * 0.6); g.lineTo(x + r * 0.7, y + r * 0.7); g.stroke();   // empty: struck through
        } else if (kind === 'swords') {
            for (const s of [-1, 1]) {
                g.moveTo(x - s * r * 0.65, y + r * 0.65); g.lineTo(x + s * r * 0.6, y - r * 0.6);
                g.moveTo(x - s * r * 0.55, y + r * 0.25); g.lineTo(x - s * r * 0.25, y + r * 0.55);
            }
            g.stroke();
        } else if (kind === 'flame') {
            g.moveTo(x, y + r * 0.7);
            g.bezierCurveTo(x - r * 0.75, y + r * 0.5, x - r * 0.3, y - r * 0.3, x, y - r * 0.8);
            g.bezierCurveTo(x + r * 0.1, y - r * 0.2, x + r * 0.7, y, x, y + r * 0.7); g.fill();
        } else if (kind === 'crown') {
            g.moveTo(x - r * 0.6, y + r * 0.45); g.lineTo(x - r * 0.6, y - r * 0.35); g.lineTo(x - r * 0.3, y);
            g.lineTo(x, y - r * 0.5); g.lineTo(x + r * 0.3, y); g.lineTo(x + r * 0.6, y - r * 0.35); g.lineTo(x + r * 0.6, y + r * 0.45);
            g.closePath(); g.fill();
            g.strokeStyle = '#f4ecd6'; g.beginPath(); g.moveTo(x - r * 0.15, y - r * 0.2); g.lineTo(x + r * 0.05, y + r * 0.4); g.stroke();   // cracked
        } else if (kind === 'coin') {
            g.arc(x, y, r * 0.5, 0, 2 * Math.PI); g.stroke();
            g.beginPath(); g.moveTo(x - r * 0.6, y + r * 0.6); g.lineTo(x + r * 0.6, y - r * 0.6); g.stroke();
        }
    }

    function badge(g, kind, x, y, r, count, deadly) {
        g.save();
        g.shadowColor = 'rgba(0,0,0,0.25)'; g.shadowBlur = 3;
        g.fillStyle = '#f7f0dc'; g.strokeStyle = deadly ? '#7a2b2b' : '#8a7550'; g.lineWidth = deadly ? 1.8 : 1.2;
        g.beginPath(); g.arc(x, y, r, 0, 2 * Math.PI); g.fill(); g.shadowBlur = 0; g.stroke();
        glyph(g, kind, x, y, r * 0.95);
        if (count > 1) {
            g.font = `bold 9px Georgia, serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.letterSpacing = '0px';
            g.fillStyle = '#7a2b2b'; g.beginPath(); g.arc(x + r * 0.85, y - r * 0.85, 6, 0, 2 * Math.PI); g.fill();
            g.fillStyle = '#fff'; g.fillText(String(count), x + r * 0.85, y - r * 0.8);
        }
        g.restore();
    }

    /** The server's marks for a year, ready to draw: troubles at one place together (the worst first), and wars
     *  between the same two realms as one pair listing each. */
    function gather(got) {
        const groups = new Map();
        for (const t of got.troubles) {
            if (!TROUBLE_KIND[t.kind] || !t.at) continue;
            const id = t.at.join(',');
            if (!groups.has(id)) groups.set(id, { at: t.at, list: [] });
            groups.get(id).list.push(t);
        }
        for (const g of groups.values()) g.list.sort((a, b) => (b.dead ?? 0) - (a.dead ?? 0) || b.year - a.year);
        const pairs = new Map();
        for (const w of got.wars) {
            if (!w.a_at || !w.b_at) continue;
            const id = Math.min(w.a, w.b) + ':' + Math.max(w.a, w.b);
            if (!pairs.has(id)) pairs.set(id, { ...w, list: [] });
            const pair = pairs.get(id);
            pair.list.push(w);
            if (w.ended === null) pair.ended = null;
        }
        return { year: got.year, wars: got.wars, pairs: [...pairs.values()], troubles: got.troubles, groups: [...groups.values()] };
    }

    /** Tooltip text for a drawn badge: { war } or { troubles }. */
    function describe(hit) {
        if (hit.war) {
            const w = hit.war;
            return `<b>War</b>: ${escape(w.a_name)} against ${escape(w.b_name)}<br>` + w.list.map(e => '<i>'
                + (e.ended === null ? `since ${e.began.toLocaleString()}, still fought` : `${e.began.toLocaleString()} to ${e.ended.toLocaleString()}${e.outcome ? ', ' + escape(e.outcome) : ''}`) + '</i>').join('<br>');
        }
        const list = hit.troubles;
        return list.slice(0, 6).map(e => `<b>${escape(TROUBLE_WORD[e.kind] ?? e.kind)}</b>, ${e.year.toLocaleString()}`
            + (e.dead ? ` <span style="opacity:.8">(${Math.round(e.dead).toLocaleString()} dead)</span>` : '')
            + `<br><span style="font-size:12px">${escape(e.text)}</span>`).join('<br>') + (list.length > 6 ? `<br><i>and ${list.length - 6} more</i>` : '');
    }

    /** Migration arrows from two frames' headcounts per species (cells' lat and lon in degrees): for tiles of each
     *  size in `sizes` (degrees), where a people's weight has shifted across a tile and its eight neighbours since
     *  the frame before. [{ deg, arrows: [{ lat, lon, dlat, dlon, species, strength }] }]. */
    function migration(now, before, lat, lon, sizes = [8, 4, 2]) {
        return sizes.map(deg => {
            const cols = Math.round(360 / deg), rows = Math.round(180 / deg), tiles = cols * rows, arrows = [];
            for (let k = 0; k < now.length; k++) {
                if (!before[k]) continue;
                const a = new Float64Array(tiles), ax = new Float64Array(tiles), ay = new Float64Array(tiles);
                const b = new Float64Array(tiles), bx = new Float64Array(tiles), by = new Float64Array(tiles);
                for (let c = 0; c < lat.length; c++) {
                    const vn = now[k][c], vb = before[k][c];
                    if (!(vn > 0) && !(vb > 0)) continue;
                    const col = Math.min(cols - 1, Math.floor((lon[c] + 180) / deg)), row = Math.min(rows - 1, Math.floor((90 - lat[c]) / deg));
                    const t = row * cols + col, dx = lon[c] + 180 - (col + 0.5) * deg, dy = 90 - lat[c] - (row + 0.5) * deg;
                    if (vn > 0) { a[t] += vn; ax[t] += vn * dx; ay[t] += vn * dy; }
                    if (vb > 0) { b[t] += vb; bx[t] += vb * dx; by[t] += vb * dy; }
                }
                let most = 0;
                for (const v of a) most = Math.max(most, v);
                const least = Math.max(100, most * 0.02);
                for (let row = 0; row < rows; row++) for (let col = 0; col < cols; col++) {
                    const t = row * cols + col;
                    if (a[t] < least) continue;
                    let an = 0, sx = 0, sy = 0, bn = 0, tx = 0, ty = 0;
                    for (let dr = -1; dr <= 1; dr++) {
                        const r = row + dr;
                        if (r < 0 || r >= rows) continue;
                        for (let dc = -1; dc <= 1; dc++) {
                            const u = r * cols + ((col + dc + cols) % cols);
                            an += a[u]; sx += ax[u] + a[u] * dc * deg; sy += ay[u] + a[u] * dr * deg;
                            bn += b[u]; tx += bx[u] + b[u] * dc * deg; ty += by[u] + b[u] * dr * deg;
                        }
                    }
                    if (!(an > 0) || !(bn > 0)) continue;
                    const mx = sx / an - tx / bn, my = sy / an - ty / bn, moved = Math.hypot(mx, my) / (deg * Math.SQRT2);
                    if (moved < 0.04) continue;
                    arrows.push({ lat: 90 - (row + 0.5) * deg - ay[t] / a[t], lon: (col + 0.5) * deg - 180 + ax[t] / a[t],
                                  dlat: -my, dlon: mx, species: k, strength: moved });
                }
            }
            return { deg, arrows };
        });
    }

    /** One migration arrow from (x, y), unit direction (ux, uy) on screen, `length` pixels. */
    function arrow(g, x, y, ux, uy, length, colour, alpha, halo = false) {
        const xa = x + ux * 7, ya = y + uy * 7, x1 = xa + ux * length, y1 = ya + uy * length;
        const hx = x1 - ux * 7, hy = y1 - uy * 7;
        const shaft = () => { g.beginPath(); g.moveTo(xa, ya); g.quadraticCurveTo((xa + x1) / 2 - uy * length * 0.12, (ya + y1) / 2 + ux * length * 0.12, x1, y1); };
        const head = () => { g.beginPath(); g.moveTo(x1, y1); g.lineTo(hx - uy * 4, hy + ux * 4); g.lineTo(hx + uy * 4, hy - ux * 4); g.closePath(); };
        g.save();
        g.globalAlpha = alpha; g.lineCap = 'round'; g.lineJoin = 'round';
        if (halo) {                                      // a pale edge, to stand out on a busy map
            g.strokeStyle = 'rgba(255,248,232,0.8)'; g.lineWidth = 4.6; shaft(); g.stroke(); head(); g.stroke();
        }
        g.strokeStyle = colour; g.fillStyle = colour; g.lineWidth = 2.2;
        shaft(); g.stroke(); head(); g.fill();
        g.restore();
    }

    function societyHtml(s, deg, close = true) {
        const head = s.place ? `The folk of ${escape(s.place)}` : 'The folk of this land';
        const ruled = s.realms.length
            ? s.realms.map(r => `${escape(r.name)}${r.at_war ? ' <span class="war">at war</span>' : r.fought ? ' <span class="war">lately at war</span>' : ''}`).join(', ')
            : null;
        const farm = s.farming >= 0.6 ? 'mostly farmers' : s.farming >= 0.25 ? 'farmers and foragers' : 'foragers and herders';
        const towns = s.towns.length
            ? s.towns.map(t => `${escape(t.name)} (${t.people.toLocaleString()})`).join(', ') + (s.town_count > s.towns.length ? `, and ${s.town_count - s.towns.length} more` : '')
            : (s.town_count ? `${s.town_count} unnamed ${s.town_count === 1 ? 'village' : 'villages'}` : null);
        const folk = s.folk.map(p => `<figure>
            <div class="face">${p.svg}</div>
            <figcaption><b>${escape(p.name ?? 'Unnamed')}</b><br>${escape(p.who)}, ${p.years}, ${escape(p.trade)}
            <br><span class="dim">${escape(p.species)}${p.language && p.language !== '?' ? ', speaks ' + escape(p.language) : ''}</span></figcaption>
        </figure>`).join('');
        const troubles = s.troubles.length
            ? `<h3>Lately</h3><ul>${s.troubles.map(t => `<li><b>${t.year.toLocaleString()}</b>: ${escape(t.text)}</li>`).join('')}</ul>` : '';
        return `${close ? '<button class="close" type="button" aria-label="Close">×</button>' : ''}
            <h2>${head}</h2>
            <p class="dim">Year ${s.year.toLocaleString()}; a ${deg}° stretch of land</p>
            <p>${s.people.toLocaleString()} people: ${s.peoples.map(p => `${escape(p.name)} ${p.people.toLocaleString()}`).join(', ')}.
            ${farm[0].toUpperCase() + farm.slice(1)}. ${ruled ? `Ruled by ${ruled}.` : 'No realm rules here.'}
            ${towns ? `Towns: ${towns}.` : 'No towns yet.'}</p>
            <div class="folk">${folk}</div>${troubles}`;
    }

    // ── settlements: village, town and city, capitals, and the deep towns under the mountains ──
    const TOWN = 5000, CITY = 20000, DEEP = 0.5;      // people; share living under the mountain
    const tier = size => size >= CITY ? 'city' : size >= TOWN ? 'town' : 'village';
    /** What a place is called on the map: "city", "deep town" and so on. */
    const kindOf = p => ((p.under ?? 0) >= DEEP ? 'deep ' : '') + tier(p.size);
    const STYLES = {
        paper: { ink: '#3a2c1e', fill: '#f4ecd6', dark: '#2b211a', rock: '#9c8a6a', crown: '#b08a2a', lamp: '#f0b440', width: 1.2 },
        night: { ink: '#000000cc', fill: '#ffffff', dark: '#1b1b1f', rock: '#b9b0a2', crown: '#ffd24a', lamp: '#ffc04a', width: 1.1 },
    };

    /** A settlement's mark with its foot at (x, y): its size, whether it lies under the mountain, and a crown for
     *  the seat of a realm. `style`: 'paper' (the realm map) or 'night' (the world viewer). Returns the mark's height. */
    function settlement(g, x0, y0, p, capital, style = 'paper', scale = 1.3) {
        const s = STYLES[style], size = tier(p.size), deep = (p.under ?? 0) >= DEEP;
        g.save();
        g.translate(x0, y0); g.scale(scale, scale);      // drawn about its foot, at (0, 0)
        const x = 0, y = 0;
        g.lineWidth = s.width / scale; g.strokeStyle = s.ink; g.lineJoin = 'round';
        let top;
        if (deep) {                                      // a mountain with a dark door at its foot
            const w = size === 'city' ? 8 : size === 'town' ? 6.5 : 5, h = w * 1.15;
            if (size === 'city') {                       // a second peak behind
                g.fillStyle = s.rock; g.beginPath();
                g.moveTo(x + w * 0.1, y - h * 0.5); g.lineTo(x + w * 0.75, y - h * 1.1); g.lineTo(x + w * 1.4, y); g.lineTo(x + w * 0.6, y);
                g.closePath(); g.fill(); g.stroke();
            }
            g.fillStyle = s.rock; g.beginPath();
            g.moveTo(x - w, y); g.lineTo(x, y - h); g.lineTo(x + w, y); g.closePath(); g.fill(); g.stroke();
            const dw = w * 0.38, dh = h * 0.45;
            g.fillStyle = s.dark; g.beginPath();
            g.moveTo(x - dw, y); g.lineTo(x - dw, y - dh + dw); g.arc(x, y - dh + dw, dw, Math.PI, 0); g.lineTo(x + dw, y); g.closePath(); g.fill();
            g.fillStyle = s.lamp; g.beginPath(); g.arc(x, y - dw * 0.9, dw * 0.45, 0, 2 * Math.PI); g.fill();   // lamplight within
            top = y - h;
        } else if (size === 'city') {                    // walls with three towers and a gate
            const w = 6, h = 5.5;
            g.fillStyle = s.fill;
            g.beginPath(); g.rect(x - w, y - h, 2 * w, h); g.fill(); g.stroke();
            for (const tx of [-w, -1.5, w - 3]) { g.beginPath(); g.rect(x + tx, y - h - 3, 3, 3); g.fill(); g.stroke(); }
            g.fillStyle = s.dark; g.fillRect(x - 1.2, y - 3, 2.4, 3);
            top = y - h - 3;
        } else if (size === 'town') {                    // a ringed dot
            g.fillStyle = s.fill; g.beginPath(); g.arc(x, y - 3.4, 3.4, 0, 2 * Math.PI); g.fill(); g.stroke();
            g.fillStyle = s.ink; g.beginPath(); g.arc(x, y - 3.4, 1.3, 0, 2 * Math.PI); g.fill();
            top = y - 6.8;
        } else {                                         // a village: a small dot
            g.fillStyle = style === 'night' ? s.fill : s.ink; g.beginPath(); g.arc(x, y - 2, 2, 0, 2 * Math.PI); g.fill(); g.stroke();
            top = y - 4;
        }
        if (capital) {                                   // a crown over the seat of a realm
            const cy = top - 2;
            g.fillStyle = s.crown; g.strokeStyle = s.ink;
            g.beginPath();
            g.moveTo(x - 4, cy); g.lineTo(x - 4, cy - 4); g.lineTo(x - 2, cy - 2); g.lineTo(x, cy - 5);
            g.lineTo(x + 2, cy - 2); g.lineTo(x + 4, cy - 4); g.lineTo(x + 4, cy); g.closePath(); g.fill(); g.stroke();
            top = cy - 5;
        }
        g.restore();
        return (y - top) * scale;
    }

    /** The small key of the settlement marks, as HTML (for a legend). */
    function settlementKey(style = 'paper') {
        const canvas = document.createElement('canvas'), items = [];
        for (const [label, p, capital] of [['village', { size: 1000 }], ['town', { size: 8000 }], ['city', { size: 40000 }],
                                           ['deep town (under the mountain)', { size: 8000, under: 1 }], ['capital', { size: 8000 }, true]]) {
            canvas.width = 30; canvas.height = 26;
            const g = canvas.getContext('2d');
            settlement(g, 15, 22, p, capital, style);
            items.push(`<span class="settlementKey"><img alt="" src="${canvas.toDataURL()}" width="30" height="26">${label}</span>`);
        }
        return items.join(' ');
    }

    return { INK, PEOPLE_COLOURS, TOWN, CITY, DEEP, tier, kindOf, settlement, settlementKey, TROUBLE_KIND, TROUBLE_WORD, GLYPH_COLOUR, glyph, badge, gather, describe, migration, arrow, societyHtml, escape };
})();
