'use strict';

// The world viewer. The server sends one value per simulation cell; raster_cell says which cell each pixel falls in.
const $ = id => document.getElementById(id);
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const RAMPS = {
    height: [[0, [8, 24, 58]], [0.45, [58, 110, 165]], [0.571, [150, 195, 215]], [0.572, [72, 122, 68]], [0.66, [168, 160, 98]], [0.8, [128, 94, 66]], [1, [245, 245, 245]]],
    temperature: [[0, [70, 40, 130]], [0.25, [60, 110, 200]], [0.5, [170, 220, 230]], [0.65, [240, 230, 140]], [0.82, [230, 120, 50]], [1, [140, 20, 30]]],
    rain: [[0, [205, 180, 130]], [0.15, [220, 215, 160]], [0.35, [120, 185, 110]], [0.65, [40, 130, 160]], [1, [30, 40, 130]]],
    water: [[0, [214, 205, 180]], [0.5, [90, 170, 200]], [1, [15, 55, 140]]],
    green: [[0, [196, 180, 145]], [0.35, [190, 200, 110]], [0.7, [80, 150, 70]], [1, [12, 75, 45]]],
    heat: [[0, [45, 48, 62]], [0.35, [120, 55, 110]], [0.7, [225, 100, 55]], [1, [255, 235, 140]]],
    differ: [[0, [190, 45, 45]], [0.35, [225, 150, 120]], [0.5, [196, 192, 184]], [0.65, [125, 165, 220]], [1, [35, 75, 175]]],
};
const SEA = [38, 62, 94], BLANK = [90, 90, 96];

let world, W, H, rasterCell, rasterElev, rasterWater, rivers, lats, lons, shadeLut;
let current = null;                       // { layer, values, wind }
let picture = null;                       // the painted world, W × H
let view = { scale: 0, x: 0, y: 0 };      // screen = picture * scale + (x, y); 0: fitted to the window
let picked = -1, request = 0;
let natural = null;                       // the natural-colour picture, 3 bytes a pixel (see buildNatural)

async function get(path, type) {
    const response = await fetch(path);
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || response.statusText);
    return type ? new type(await response.arrayBuffer()) : response.json();
}

function rampColour(stops, t) {
    t = Math.min(1, Math.max(0, t));
    let i = 1;
    while (i < stops.length - 1 && stops[i][0] < t) i++;
    const [a, ca] = stops[i - 1], [b, cb] = stops[i], f = (t - a) / (b - a || 1);
    return [0, 1, 2].map(k => ca[k] + f * (cb[k] - ca[k]));
}

/** A distinct colour for each code of a legend. */
function codeColour(code) {
    const hue = (code * 137.508) % 360, light = 0.42 + 0.2 * (code % 3) / 2, sat = 0.55;
    const f = n => {
        const k = (n + hue / 30) % 12;
        return 255 * (light - sat * Math.min(light, 1 - light) * Math.max(-1, Math.min(k - 3, 9 - k, 1)));
    };
    return [f(0), f(8), f(4)];
}

const position = (layer, v) => layer.scale === 'log'
    ? Math.log(Math.max(v, layer.min) / layer.min) / Math.log(layer.max / layer.min)
    : (v - layer.min) / (layer.max - layer.min);

function cellColours(layer, values) {
    const n = world.cells, out = new Uint8ClampedArray(3 * n);
    for (let c = 0; c < n; c++) {
        const v = values[c];
        let rgb;
        if (Number.isNaN(v)) rgb = null;
        else if (layer.palette) rgb = layer.palette[v] || BLANK;
        else if (layer.kind === 'code') rgb = v === 0 ? BLANK : codeColour(v);
        else if (layer.scale === 'log' && v <= 0) rgb = BLANK;
        else rgb = rampColour(RAMPS[layer.ramp], position(layer, v));
        out.set(rgb || SEA, 3 * c);
    }
    return out;
}

/** Hillshade from the detail heights: light from the north-west. */
function buildShade() {
    shadeLut = new Float32Array(W * H).fill(1);
    for (let y = 1; y < H - 1; y++) {
        const squeeze = Math.max(0.15, Math.cos((0.5 - (y + 0.5) / H) * Math.PI));
        for (let x = 0; x < W; x++) {
            const i = y * W + x;
            if (rasterWater[i]) continue;
            const dx = (rasterElev[y * W + (x + 1) % W] - rasterElev[y * W + (x + W - 1) % W]) / squeeze;
            const dy = rasterElev[i + W] - rasterElev[i - W];
            shadeLut[i] = Math.min(1.3, Math.max(0.6, 1 + (dx + dy) / 3500));
        }
    }
}

// ── natural colour: what the land would look like from above ──
// Each climate zone (Köppen) gets the colour of what grows there: rain forest, savanna, steppe, desert, broadleaf
// and conifer forest, tundra, ice. Waterlogged ground darkens toward marsh; heights turn to bare rock, then snow.
// The sea deepens in colour offshore. The history layers are laid over this, faintly (see paint).
const NATURE = {
    Af: [34, 82, 40], Am: [42, 90, 44], Aw: [108, 124, 64],
    BWh: [200, 170, 118], BWk: [178, 160, 124], BSh: [146, 142, 88], BSk: [132, 136, 98],
    Cfa: [60, 104, 52], Cfb: [70, 112, 58], Cfc: [84, 112, 78], Csa: [128, 130, 80], Csb: [118, 126, 78], Csc: [104, 116, 78],
    Cwa: [76, 108, 56], Cwb: [82, 112, 62], Cwc: [88, 110, 70],
    Dfa: [64, 98, 56], Dfb: [58, 90, 56], Dfc: [50, 76, 58], Dfd: [62, 78, 66], Dsa: [104, 116, 76], Dsb: [92, 108, 70],
    Dsc: [58, 78, 62], Dsd: [70, 82, 70], Dwa: [70, 100, 58], Dwb: [64, 94, 58], Dwc: [54, 78, 60], Dwd: [66, 80, 68],
    ET: [128, 126, 108], EF: [232, 236, 240],
};
const ROCK = [122, 114, 106], SNOW = [238, 240, 244], MARSH = [64, 88, 68];

async function buildNatural() {
    const names = world.layers.find(l => l.key === 'koppen')?.legend ?? [];
    const [koppen, wetland] = await Promise.all([
        get('/api/layer?key=koppen', Float32Array), get('/api/layer?key=wetland', Float32Array).catch(() => null)]);
    const out = new Uint8ClampedArray(3 * W * H);
    const mix = (a, b, f) => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
    for (let i = 0; i < W * H; i++) {
        const water = rasterWater[i], e = rasterElev[i];
        let rgb;
        if (water === 1) rgb = mix([46, 96, 132], [12, 30, 62], Math.min(1, Math.max(0, -e / 4500)) ** 0.6);
        else if (water === 2) rgb = [48, 92, 128];
        else {
            const c = rasterCell[i], k = names[koppen[c]] ?? '';
            rgb = NATURE[k] ?? [110, 116, 84];
            const wet = wetland ? wetland[c] : 0;
            if (wet > 0) rgb = mix(rgb, MARSH, Math.min(0.6, wet * 0.8));
            if (k !== 'EF') {
                if (e > 2400) rgb = mix(rgb, ROCK, Math.min(1, (e - 2400) / 1600));
                if (e > 4300) rgb = mix(rgb, SNOW, Math.min(1, (e - 4300) / 1200));
            }
            const grain = 1 + 0.05 * (((i * 2654435761) >>> 0) / 4294967296 - 0.5);   // a little texture
            rgb = rgb.map(v => v * grain);
        }
        out[3 * i] = rgb[0]; out[3 * i + 1] = rgb[1]; out[3 * i + 2] = rgb[2];
    }
    natural = out;
}

function paint() {
    const { layer, values } = current;
    const colours = cellColours(layer, values), image = new ImageData(W, H), data = image.data;
    const shade = $('shade').checked, height = layer.key === 'elevation_m';
    const over = natural && (layer.kind === 'natural' || layer.history);       // drawn on the natural colours
    const strength = layer.history ? +$('tint').value / 100 : 0;
    for (let i = 0; i < W * H; i++) {
        const water = rasterWater[i];
        let r, g, b;
        if (over) {
            r = natural[3 * i]; g = natural[3 * i + 1]; b = natural[3 * i + 2];
            if (strength > 0 && water === 0) {           // under a history map the land is muted toward grey, so its colours read
                const grey = 0.3 * r + 0.55 * g + 0.15 * b;
                r += (grey - r) * 0.7; g += (grey - g) * 0.7; b += (grey - b) * 0.7;
            }
            if (strength > 0 && water !== 1) {           // the history's colour laid over the land, faintly
                const c = 3 * rasterCell[i], cr = colours[c], cg = colours[c + 1], cb = colours[c + 2];
                const none = (cr === SEA[0] && cg === SEA[1] && cb === SEA[2]) || (cr === BLANK[0] && cg === BLANK[1] && cb === BLANK[2]);
                if (!none && water !== 2) { r += (cr - r) * strength; g += (cg - g) * strength; b += (cb - b) * strength; }
            }
        } else if (height) {                                    // heights from the detail raster, so coasts are crisp
            const v = water === 1 ? Math.min(rasterElev[i], -1) : Math.max(rasterElev[i], 1);
            [r, g, b] = water === 2 ? [90, 150, 200] : rampColour(RAMPS.height, position(layer, v));
        } else {
            const c = 3 * rasterCell[i];
            r = colours[c]; g = colours[c + 1]; b = colours[c + 2];
            if (layer.land) {                            // the detail coastline wins over the cells'
                if (water === 1) [r, g, b] = SEA;
                else if (water === 2) [r, g, b] = [70, 120, 165];
                else if (r === SEA[0] && g === SEA[1] && b === SEA[2]) [r, g, b] = BLANK;
            }
        }
        let k = shade ? shadeLut[i] : 1;
        if (!over && !layer.land && !height && water !== 1) {     // a faint coast on layers that cover the sea
            const x = i % W;
            if (rasterWater[i - x + (x + 1) % W] === 1 || rasterWater[i + W] === 1 || rasterWater[i - W] === 1) k *= 0.45;
        }
        data[4 * i] = r * k; data[4 * i + 1] = g * k; data[4 * i + 2] = b * k; data[4 * i + 3] = 255;
    }
    picture ||= new OffscreenCanvas(W, H);
    picture.getContext('2d').putImageData(image, 0, 0);
    draw();
}

function clampView() {
    const canvas = $('map'), fit = Math.min(canvas.width / W, canvas.height / H);
    view.scale = Math.min(fit * 24, Math.max(fit, view.scale));
    const span = (offset, size, room) => size <= room ? (room - size) / 2 : Math.min(0, Math.max(room - size, offset));
    view.x = span(view.x, W * view.scale, canvas.width);
    view.y = span(view.y, H * view.scale, canvas.height);
}

function draw() {
    const canvas = $('map'), g = canvas.getContext('2d');
    g.clearRect(0, 0, canvas.width, canvas.height);
    if (!picture) return;
    clampView();
    g.imageSmoothingEnabled = view.scale < 1.5;
    g.drawImage(picture, view.x, view.y, W * view.scale, H * view.scale);
    const sx = lon => view.x + (lon + 180) / 360 * W * view.scale;
    const sy = lat => view.y + (90 - lat) / 180 * H * view.scale;
    const zoom = view.scale * W / canvas.width;
    if ($('rivers').checked && rivers) {
        const threshold = 800 / zoom ** 1.5;
        g.strokeStyle = '#4f9dff';
        for (const [low, high, width] of [[1, 5, 0.6], [5, 25, 1.1], [25, Infinity, 1.9]]) {
            g.beginPath();
            g.lineWidth = width;
            for (let r = 0; r + 1 < rivers.start.length; r++) {
                for (let i = rivers.start[r] + 1; i < rivers.start[r + 1]; i++) {
                    const q = rivers.flow[i] / threshold;
                    if (q < low || q >= high || Math.abs(rivers.lon[i] - rivers.lon[i - 1]) > 180) continue;
                    g.moveTo(sx(rivers.lon[i - 1]), sy(rivers.lat[i - 1]));
                    g.lineTo(sx(rivers.lon[i]), sy(rivers.lat[i]));
                }
            }
            g.stroke();
        }
    }
    if (current?.wind) drawWind(g, canvas, sx, sy);
    if ($('hotspots').checked) {
        g.strokeStyle = '#ffd24a'; g.lineWidth = 2;
        for (const spot of world.hotspots) { g.beginPath(); g.arc(sx(spot.lon), sy(spot.lat), 6, 0, 2 * Math.PI); g.stroke(); }
    }
    History.overlay(g, sx, sy, W * view.scale / 360);
    if (picked >= 0) {
        g.strokeStyle = '#fff'; g.lineWidth = 2;
        g.beginPath(); g.arc(sx(lons[picked]), sy(lats[picked]), 5, 0, 2 * Math.PI); g.stroke();
    }
}

function drawWind(g, canvas, sx, sy) {
    const n = world.cells, wind = current.wind, step = 28;
    g.strokeStyle = '#fffc'; g.lineWidth = 1;
    g.beginPath();
    for (let y = step / 2; y < canvas.height; y += step) {
        for (let x = step / 2; x < canvas.width; x += step) {
            const px = Math.floor((x - view.x) / view.scale), py = Math.floor((y - view.y) / view.scale);
            if (px < 0 || py < 0 || px >= W || py >= H) continue;
            const c = rasterCell[py * W + px], u = wind[c], v = wind[n + c], speed = Math.hypot(u, v);
            if (speed < 0.3) continue;
            const length = Math.min(step * 0.8, 3 + speed * 1.6), dx = u / speed * length, dy = -v / speed * length;
            const tx = x + dx / 2, ty = y + dy / 2, angle = Math.atan2(dy, dx);
            g.moveTo(x - dx / 2, y - dy / 2); g.lineTo(tx, ty);
            for (const turn of [2.6, -2.6]) { g.moveTo(tx, ty); g.lineTo(tx + 4 * Math.cos(angle + turn), ty + 4 * Math.sin(angle + turn)); }
        }
    }
    g.stroke();
}

function legend(layer, values) {
    const box = $('legend');
    box.replaceChildren();
    const add = (tag, parent, text, className) => {
        const e = document.createElement(tag);
        if (text !== undefined) e.textContent = text;
        if (className) e.className = className;
        parent.append(e);
        return e;
    };
    if (layer.kind === 'natural') {
        const grid = add('div', box, undefined, 'codes');
        for (const [name, rgb] of [['Rain forest', NATURE.Af], ['Savanna', NATURE.Aw], ['Broadleaf and mixed forest', NATURE.Cfb],
                                   ['Conifer forest (taiga)', NATURE.Dfc], ['Dry scrub', NATURE.Csa], ['Steppe', NATURE.BSk],
                                   ['Desert', NATURE.BWh], ['Tundra', NATURE.ET], ['Marsh', MARSH], ['Bare rock', ROCK], ['Ice and snow', NATURE.EF]]) {
            const row = add('div', grid);
            add('i', row).style.background = `rgb(${rgb})`;
            row.append(name);
        }
        add('p', box, 'From the climate, waterlogging and height. History maps are laid over these colours; set how strongly below.');
        return;
    }
    if (layer.kind === 'code') {
        const present = new Set(), low = layer.palette ? 0 : 1;
        for (const v of values) if (v >= low && (!layer.most || layer.most.has(v))) present.add(v);
        const grid = add('div', box, undefined, 'codes');
        for (const code of [...present].sort((a, b) => a - b)) {
            const row = add('div', grid);
            add('i', row).style.background = `rgb(${(layer.palette ? layer.palette[code] || BLANK : codeColour(code)).map(Math.round)})`;
            row.append(layer.legend[code] || String(code));
        }
        if (!present.size) add('p', box, layer.empty || 'Nothing of this kind on this world.');
        if (layer.most && present.size) add('p', box, layer.mostNote || 'The largest languages are listed.');
        if (layer.note) add('p', box, layer.note);
        return;
    }
    const stops = RAMPS[layer.ramp].map(([t, c]) => `rgb(${c}) ${100 * t}%`);
    add('div', box, undefined, 'bar').style.background = `linear-gradient(90deg, ${stops})`;
    const ends = add('div', box, undefined, 'ends');
    const tidy = v => (+v.toPrecision(3)).toLocaleString();
    add('span', ends, tidy(layer.min));
    add('span', ends, layer.unit + (layer.scale === 'log' ? ' (log scale)' : ''));
    add('span', ends, tidy(layer.max));
}

const technique = () => [...document.querySelectorAll('#techniques input')].reduce((m, box, i) => m | (box.checked << i), 0);

async function show() {
    let layer = world.layers.find(l => l.key === $('layer').value);
    const mine = ++request;
    $('monthRow').hidden = !layer.monthly;
    $('capacityRow').hidden = !layer.capacity;
    $('choiceRow').hidden = !layer.choices;
    if (layer.choices && $('choice').dataset.layer !== layer.key) {
        $('choice').replaceChildren(...layer.choices.map((name, i) => new Option(name, i)));
        $('choice').dataset.layer = layer.key;
    }
    const month = layer.monthly ? +$('month').value : -1;
    $('monthName').textContent = month < 0 ? 'Year (monthly mean)' : MONTHS[month];
    const query = new URLSearchParams({ key: layer.key, month });
    if (layer.capacity) { query.set('case', $('case').value); query.set('mask', technique()); }
    if (layer.choices) query.set('index', $('choice').value);
    $('status').textContent = 'Loading…';
    try {
        if (layer.kind === 'natural' || layer.history) { if (!natural) await buildNatural(); }
        if (layer.kind === 'natural') {
            if (mine !== request) return;
            current = { layer, values: new Float32Array(world.cells).fill(NaN), wind: null };
            legend(layer, null);
            paint();
            $('status').textContent = '';
            return;
        }
        let address = '/api/layer?' + query;
        if (layer.history) ({ address, layer } = await History.prepare(layer));    // a copy, with this year's legend
        const [values, wind, total] = await Promise.all([
            get(address, Float32Array),
            layer.arrows ? get('/api/wind?month=' + month, Float32Array) : null,
            layer.capacity ? get('/api/total?' + query) : null,
        ]);
        if (mine !== request) return;                    // a newer choice is on its way
        current = { layer, values, wind };
        if (total) $('total').textContent = `Whole planet: ${(total.people / 1e6).toLocaleString(undefined, { maximumFractionDigits: 0 })} million (potential, pre-industrial)`;
        legend(layer, values);
        paint();
        $('status').textContent = '';
    } catch (error) {
        $('status').textContent = 'Could not load the layer: ' + error.message;
    }
}

/** `at`: where on the map the click was ({lat, lon, reach} in degrees), to find a town or ruin marker near it. */
async function read(cell, at = null) {
    picked = cell;
    draw();
    const info = await get('/api/cell?id=' + cell);
    if (picked !== cell) return;
    const box = $('readout');
    box.replaceChildren();
    const list = document.createElement('dl');
    const rows = [
        ['Place', `${Math.abs(info.lat)}° ${info.lat < 0 ? 'S' : 'N'}, ${Math.abs(info.lon)}° ${info.lon < 0 ? 'W' : 'E'} (cell ${info.cell})`],
        ['Ground', `${info.terrain}, ${info.elevation_m} m, roughness ${info.relief_m} m`],
        ['Climate', info.koppen], ['Rock', info.rock], ['Boundary', info.boundary],
        ['Volcanic', info.volcano || 'none'], ['River', info.river_q ? `${info.river_q.toLocaleString()} m³/s` : 'none'],
    ];
    if (info.staple !== undefined) rows.push(['Soil', info.soil], ['Staple', info.staple], ['Way of life', info.lifestyle],
        ['Could feed', `${info.capacity_rain_only} per km² by rain, ${info.capacity_all_techniques} with every technique`]);
    const found = Object.entries(info.resources || {});
    if (found.length) rows.push(['Deposits', found.map(([n, v]) => `${n} ${v}`).join(', ')]);
    let ground = null;
    for (const [name, value] of rows) {
        const dt = document.createElement('dt'), dd = document.createElement('dd');
        dt.textContent = name; dd.textContent = value;
        if (name === 'Ground') ground = dd;
        list.append(dt, dd);
    }
    const table = document.createElement('table');
    for (let half = 0; half < 2; half++) {
        for (const [name, series] of [['', MONTHS.map(m => m.slice(0, 3))], ['°C', info.temp_c], ['mm', info.precip_mm]]) {
            const row = table.insertRow(), head = document.createElement('th');
            head.textContent = name; row.append(head);
            for (const v of series.slice(6 * half, 6 * half + 6)) row.insertCell().textContent = v;
        }
    }
    box.append(list, table);
    const past = await History.place(cell, at).catch(error => Object.assign(document.createElement('p'), { textContent: `No history for this place: ${error.message}` }));
    if (past && picked === cell) box.prepend(past);
    // the land as it stood in the year shown, where a sundering changed it (the rest is the world as built)
    if (past?.dataset?.ground && ground && picked === cell) ground.textContent = `${past.dataset.ground}; as built: ${ground.textContent}`;
}

function controls() {
    const select = $('layer');
    world.layers.unshift({ key: 'natural', group: 'Land', label: 'Natural colour', kind: 'natural', land: false });
    for (const group of [...new Set(world.layers.map(l => l.group))]) {
        const box = document.createElement('optgroup');
        box.label = group;
        box.append(...world.layers.filter(l => l.group === group).map(l => new Option(l.label, l.key)));
        select.append(box);
    }
    select.value = 'natural';
    world.techniques.forEach(name => {
        const label = document.createElement('label'), box = document.createElement('input');
        label.className = 'check'; box.type = 'checkbox'; box.checked = true;
        label.append(box, ` ${name}`);
        $('techniques').append(label);
        box.addEventListener('change', show);
    });
    $('case').replaceChildren(...world.climate_cases.map((c, i) =>
        new Option(i === world.base_case ? 'As exported' : `${c.dT > 0 ? '+' : ''}${c.dT} °C, rain × ${c.p_scale}`, i)));
    $('case').value = world.base_case;
    for (const id of ['layer', 'month', 'case', 'choice']) $(id).addEventListener(id === 'month' ? 'input' : 'change', show);
    $('shade').addEventListener('change', paint);
    $('tint').addEventListener('input', () => { $('tintValue').textContent = $('tint').value + ' %'; if (current?.layer.history) paint(); });
    $('rivers').addEventListener('change', draw);
    $('hotspots').addEventListener('change', draw);

    const g = world.generator;
    $('title').textContent = `World “${world.name}”`;
    $('subtitle').textContent = `${world.cells.toLocaleString()} cells, ${world.land_cells.toLocaleString()} land` +
        (g.seed !== undefined ? ` · seed ${g.seed}, ${g.time_myr} Myr` : '');
    const s = world.scenario;
    $('scenario').textContent = `${s.file}: ${s.species.join(', ')}; magic ${s.magic.enabled ? 'on' : 'off'}; ` +
        `languages ${s.languages.origin.replace('_', ' ')}; ${s.time.years} years.`;
    $('notes').replaceChildren(...world.notes.map(n => Object.assign(document.createElement('li'), { textContent: n })));
}

function interaction() {
    const canvas = $('map');
    const point = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height]; };
    let drag = null;
    canvas.addEventListener('pointerdown', e => { drag = { from: point(e), x: view.x, y: view.y, moved: false }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => {
        if (!drag) return;
        const [x, y] = point(e), dx = x - drag.from[0], dy = y - drag.from[1];
        if (!drag.moved && Math.hypot(dx, dy) < 4) return;
        drag.moved = true; canvas.classList.add('dragging');
        view.x = drag.x + dx; view.y = drag.y + dy;
        draw();
    });
    canvas.addEventListener('pointerup', e => {
        if (drag && !drag.moved) {
            const [x, y] = point(e), px = Math.floor((x - view.x) / view.scale), py = Math.floor((y - view.y) / view.scale);
            if (px >= 0 && py >= 0 && px < W && py < H) {
                const cell = rasterCell[py * W + px], perDegree = W * view.scale / 360;
                const at = { lon: (x - view.x) / perDegree - 180, lat: 90 - (y - view.y) / (H * view.scale / 180), reach: 9 / perDegree };
                if (!History.clicked(cell, x, y)) read(cell, at).catch(err => { $('status').textContent = err.message; });
            }
        }
        drag = null; canvas.classList.remove('dragging');
    });
    canvas.addEventListener('wheel', e => {
        e.preventDefault();
        const [x, y] = point(e), before = view.scale;
        view.scale *= Math.exp(-e.deltaY * 0.0015);
        const fit = Math.min(canvas.width / W, canvas.height / H);
        view.scale = Math.min(fit * 24, Math.max(fit, view.scale));
        view.x = x - (x - view.x) * view.scale / before;
        view.y = y - (y - view.y) * view.scale / before;
        draw();
    }, { passive: false });
    const whole = () => { view = { scale: 0, x: 0, y: 0 }; draw(); };
    $('reset').addEventListener('click', whole);
    new ResizeObserver(() => { canvas.width = canvas.clientWidth; canvas.height = canvas.clientHeight; draw(); }).observe(canvas);
}

async function start() {
    world = await get('/api/world');
    ({ width: W, height: H } = world.raster);
    let start, lat, lon, flow;
    [rasterCell, rasterElev, rasterWater, start, lat, lon, flow, lats, lons] = await Promise.all([
        get('/api/raster_cell', Int32Array), get('/api/raster_elevation_m', Int16Array), get('/api/raster_water', Uint8Array),
        get('/api/river_start', Int32Array), get('/api/river_lat', Float32Array), get('/api/river_lon', Float32Array),
        get('/api/river_flow', Float32Array), get('/api/lat', Float32Array), get('/api/lon', Float32Array),
    ]);
    rivers = { start, lat, lon, flow };
    buildShade();
    History.start();
    controls();
    interaction();
    await show();
    await History.refresh();
}

