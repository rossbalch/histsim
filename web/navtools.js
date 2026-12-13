'use strict';
// Latitude and longitude for the maps: reading what a person types into a "go to" box and writing a point as text.
// (Shared by the world viewer and the realm map.)
const Nav = (() => {
    /** "12.5, -45", "12.5 N 45 W", "45°W 12°30'N" or "-33.9 151.2": { lat, lon } in degrees, or null. */
    function parse(text) {
        const parts = [...String(text).matchAll(/([+-]?\d+(?:\.\d+)?)\s*(?:°|º|d)?\s*(?:(\d+(?:\.\d+)?)\s*['′]\s*)?([NSEWnsew])?/g)];
        if (parts.length !== 2) return null;
        const value = ([, d, m, letter]) => {
            let v = Math.abs(+d) + (m ? +m / 60 : 0);
            if (+d < 0 || String(d).startsWith('-')) v = -v;
            const l = letter?.toUpperCase();
            if (l === 'S' || l === 'W') v = -Math.abs(v);
            return { v, l };
        };
        let [a, b] = parts.map(value);
        if (a.l === 'E' || a.l === 'W' || b.l === 'N' || b.l === 'S') [a, b] = [b, a];       // longitude first: "45 W, 12 N"
        if ((a.l === 'E' || a.l === 'W') || (b.l === 'N' || b.l === 'S')) return null;     // two latitudes, or two longitudes
        let lat = a.v, lon = b.v;
        if (!(Math.abs(lat) <= 90) || !(Math.abs(lon) <= 360)) return null;
        lon = ((lon + 540) % 360) - 180;                    // 190 east is 170 west
        return { lat, lon };
    }
    /** 12.34° N, 45.67° W */
    const format = (lat, lon, digits = 2) => `${Math.abs(lat).toFixed(digits)}° ${lat < 0 ? 'S' : 'N'}, ${Math.abs(lon).toFixed(digits)}° ${lon < 0 ? 'W' : 'E'}`;
    return { parse, format };
})();
