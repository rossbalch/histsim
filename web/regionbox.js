// The region map's selection box (atlas.js): a frame in the ISO A-series ratio laid over the atlas, moved by its title bar, sized by
// its corner, turned between landscape and portrait; "Draw" asks the server for a painted map of what lies inside it
// (/api/history/regionmap) and shows the picture to look at, save as SVG or print. The map under the frame still pans and zooms.

'use strict';

(() => {
    const RATIO = Math.SQRT2;                   // long side to short side
    const KM = 111.195;                         // km to a degree of a great circle
    const box = { on: false, x: 120, y: 120, w: 520, portrait: false };
    let frame = null, last = null;

    const height = () => box.portrait ? box.w * RATIO : box.w / RATIO;
    const rad = d => d * Math.PI / 180;
    const apart = (a, b) => {                    // great-circle km between two [lat, lon]
        const h = Math.sin(rad(b[0] - a[0]) / 2) ** 2 + Math.cos(rad(a[0])) * Math.cos(rad(b[0])) * Math.sin(rad(b[1] - a[1]) / 2) ** 2;
        return 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(h)));
    };
    const latlon = hit => [90 - hit[1] / H * 180, hit[0] / W * 360 - 180];

    /** The window the frame holds: its centre and how many km it is across, or null where the map does not reach. */
    function window_() {
        const canvas = $('map'), r = canvas.getBoundingClientRect();
        const k = canvas.width / r.width;                       // screen pixels to canvas pixels
        const cx = (box.x + box.w / 2 - r.left) * k, cy = (box.y + height() / 2 - r.top) * k;
        const mid = toRaster(cx, cy), left = toRaster(cx - 40, cy), right = toRaster(cx + 40, cy);
        if (!mid || !left || !right || mid[1] < 0 || mid[1] >= H) return null;
        const perPx = apart(latlon(left), latlon(right)) / 80;
        const [lat, lon] = latlon(mid);
        return { lat, lon, width_km: perPx * box.w * k };
    }

    function build() {
        frame = document.createElement('div');
        frame.id = 'regionBox';
        frame.innerHTML = '<div class="rbTitle"><b>Region map</b> <span class="rbSize"></span></div><div class="rbBody"></div>' +
            '<div class="rbBar"><button type="button" class="rbTurn" title="Landscape or portrait">⟲ Turn</button> ' +
            '<button type="button" class="rbDraw">Draw map</button> <button type="button" class="rbClose">Close</button></div><div class="rbGrip" title="Drag to resize"></div>';
        document.body.append(frame);
        const title = frame.querySelector('.rbTitle'), grip = frame.querySelector('.rbGrip');
        let drag = null;
        title.addEventListener('pointerdown', e => { drag = { kind: 'move', x: e.clientX, y: e.clientY, bx: box.x, by: box.y }; title.setPointerCapture(e.pointerId); });
        grip.addEventListener('pointerdown', e => { drag = { kind: 'size', x: e.clientX, y: e.clientY, w: box.w }; grip.setPointerCapture(e.pointerId); e.stopPropagation(); });
        for (const el of [title, grip]) {
            el.addEventListener('pointermove', e => {
                if (!drag) return;
                const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
                if (drag.kind === 'move') { box.x = drag.bx + dx; box.y = drag.by + dy; }
                else {
                    // the corner moves along the diagonal: the width follows whichever way was dragged further, the ratio is kept
                    const along = box.portrait ? Math.max(dx, dy / RATIO) : Math.max(dx, dy * RATIO);
                    box.w = Math.max(160, Math.min(innerWidth - 40, drag.w + along));
                }
                place();
            });
            el.addEventListener('pointerup', () => { drag = null; });
        }
        frame.querySelector('.rbTurn').addEventListener('click', () => { box.portrait = !box.portrait; place(); });
        frame.querySelector('.rbClose').addEventListener('click', () => toggle(false));
        frame.querySelector('.rbDraw').addEventListener('click', draw);
        new ResizeObserver(place).observe($('map'));
    }

    function place() {
        if (!frame) return;
        const h = height();
        box.x = Math.max(0, Math.min(innerWidth - box.w, box.x));
        box.y = Math.max(0, Math.min(innerHeight - h, box.y));
        Object.assign(frame.style, { left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${h}px` });
        const w = window_();
        frame.querySelector('.rbSize').textContent = w ? `${Math.round(w.width_km).toLocaleString()} km across` : '(off the map)';
        frame.querySelector('.rbDraw').disabled = !w || w.width_km < 20 || w.width_km > 12000;
        frame.classList.toggle('portrait', box.portrait);
    }

    function toggle(on = !box.on) {
        box.on = on;
        if (!frame) build();
        frame.hidden = !on;
        $('regionOpen').classList.toggle('on', on);
        if (on && !box.placed) {            // (first time: below the bar, a third of the screen wide)
            box.placed = true;
            box.y = $('bar').getBoundingClientRect().bottom + 40;
            box.w = Math.min(innerWidth * 0.4, (innerHeight - box.y - 60) * RATIO);
            box.x = innerWidth * 0.3;
        }
        if (on) place();
    }

    // the layers of the picture, as the server names them; a switch shows only for a layer the picture has
    const LAYERS = [['l-borders', 'Borders'], ['l-realms', 'Realm names'], ['l-symbols', 'Symbols'], ['l-rivers', 'Rivers'], ['l-lakes', 'Lakes'], ['l-lakenames', 'Lake names'], ['l-roads', 'Roads'],
        ['l-ruins', 'Ruins'], ['l-mines', 'Mines'], ['l-volcanoes', 'Volcanoes'], ['l-places', 'Places'], ['l-banners', 'Banners'], ['l-names', 'Place names'],
        ['l-legend', 'Legend'], ['l-title', 'Title'], ['l-scale', 'Scale'], ['l-compass', 'Compass']];
    const off = new Set();
    // long side in pixels of the PNG, by paper (at 300 dpi) or screen
    const SIZES = [['Screen (1,600 px)', 1600], ['A4 (3,508 px)', 3508], ['A3 (4,961 px)', 4961], ['A2 (7,016 px)', 7016]];

    function dialog() {
        let d = $('regionDialog');
        if (d) return d;
        d = document.createElement('dialog');
        d.id = 'regionDialog';
        d.innerHTML = '<div class="rdBar"><b>Region map</b> <span id="regionNote"></span> <button type="button" id="regionSave">Save as SVG</button> ' +
            '<select id="regionSize" title="Size of the PNG">' + SIZES.map(([name, px], k) => `<option value="${px}"${k === 1 ? ' selected' : ''}>${name}</option>`).join('') + '</select>' +
            '<button type="button" id="regionPng">Save as PNG</button> <button type="button" id="regionShut">Close</button></div>' +
            '<div id="regionLayers" class="rdLayers"></div><div id="regionPic"></div>';
        document.body.append(d);
        $('regionShut').addEventListener('click', () => d.close());
        $('regionPng').addEventListener('click', savePng);
        $('regionSave').addEventListener('click', saveSvg);
        return d;
    }

    /** The picture in the page itself, so that its layers can be switched. */
    function show(svg) {
        const doc = new DOMParser().parseFromString(svg, 'image/svg+xml');
        const el = document.importNode(doc.documentElement, true);
        const [, , vw, vh] = el.getAttribute('viewBox').split(' ').map(Number);
        const ratio = vw / vh;
        const width = Math.max(300, Math.min(innerWidth * 0.96 - 30, (innerHeight * 0.96 - 110) * ratio));
        el.style.cssText = `display:block;width:${width}px;height:${width / ratio}px`;
        $('regionPic').replaceChildren(el);
        const row = $('regionLayers');
        row.replaceChildren();
        for (const [cls, name] of LAYERS) {
            if (!el.querySelector('.' + cls)) continue;
            const label = document.createElement('label');
            const box = document.createElement('input');
            box.type = 'checkbox'; box.checked = !off.has(cls);
            box.addEventListener('change', () => { box.checked ? off.delete(cls) : off.add(cls); apply(); });
            label.append(box, ' ' + name);
            row.append(label);
        }
        apply();
    }

    function apply() {
        const el = $('regionPic').querySelector('svg');
        if (!el) return;
        for (const [cls] of LAYERS) for (const g of el.querySelectorAll('.' + cls)) g.style.display = off.has(cls) ? 'none' : '';
    }

    /** The picture as text without the layers that are switched off. */
    function current() {
        const copy = $('regionPic').querySelector('svg').cloneNode(true);
        for (const [cls] of LAYERS) if (off.has(cls)) for (const g of copy.querySelectorAll('.' + cls)) g.remove();
        for (const g of copy.querySelectorAll('[style]')) g.removeAttribute('style');
        copy.removeAttribute('style');
        return new XMLSerializer().serializeToString(copy);
    }

    function download(blob, name) {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob); a.download = name;
        a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    }

    function saveSvg() {
        if (last) download(new Blob([current()], { type: 'image/svg+xml' }), 'region-map.svg');
    }

    async function draw() {
        const w = window_();
        if (!w) return;
        const year = yearShown();
        const url = `/api/history/regionmap?lat=${w.lat.toFixed(3)}&lon=${w.lon.toFixed(3)}&width_km=${w.width_km.toFixed(1)}&portrait=${box.portrait ? 1 : 0}` + (year === null ? '' : `&year=${year}`);
        const btn = frame.querySelector('.rbDraw');
        btn.disabled = true; btn.textContent = 'Drawing…';
        try {
            const response = await fetch(url);
            if (!response.ok) throw new Error((await response.text()) || response.status);
            const svg = await response.text();
            last = { svg, portrait: box.portrait };
            const d = dialog();
            show(svg);
            $('regionNote').textContent = `${Math.round(w.width_km).toLocaleString()} km across · ${(svg.length / 1e6).toFixed(1)} MB`;
            d.showModal();
        } catch (error) {
            alert(`The region map could not be drawn: ${error.message}`);
        } finally {
            btn.disabled = false; btn.textContent = 'Draw map'; place();
        }
    }

    /** The picture as a PNG of the chosen size, with the layers as switched. */
    async function savePng() {
        if (!last) return;
        const long = Number($('regionSize').value) || 3508;
        const [w, h] = last.portrait ? [Math.round(long / RATIO), long] : [long, Math.round(long / RATIO)];
        const canvas = document.createElement('canvas');
        canvas.width = w; canvas.height = h;
        const copy = new Image();
        copy.src = URL.createObjectURL(new Blob([current()], { type: 'image/svg+xml' }));
        try {
            await copy.decode();
            canvas.getContext('2d').drawImage(copy, 0, 0, w, h);
            canvas.toBlob(blob => blob ? download(blob, 'region-map.png') : alert('That size is more than this browser can make: choose a smaller one.'));
        } catch (error) {
            alert(`The PNG could not be made: ${error.message}`);
        } finally {
            URL.revokeObjectURL(copy.src);
        }
    }

    $('regionOpen').addEventListener('click', () => toggle());
    addEventListener('resize', place);
    // the frame follows the map as it pans and zooms: its size in km is read again then
    $('map').addEventListener('pointerup', () => setTimeout(place, 0));
    $('map').addEventListener('wheel', () => setTimeout(place, 60), { passive: true });
})();
