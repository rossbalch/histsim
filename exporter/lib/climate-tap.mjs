// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see ../export-world.mjs.
//
// Stands in for Orogen's climate/climate.js when finish/finish.js imports it (export-world.mjs redirects that one
// import with a module hook): the same planetClimate, but it keeps each result it returns. The finish computes its
// climate on the surface before the rivers carve it, then finishes every cell's twelve months on the carved surface
// from that same grid climate (finish.js, 'final climate'); it hands back only the annual means. Keeping the grid
// climate lets the exporter run that last step again and get each cell's exact months. Nothing in Orogen is changed.

import * as real from '../../../orogen/v2/js/climate/climate.js';

export const climateStages = real.climateStages;

/** Every result planetClimate returned in this process, in order (the finish makes exactly one). */
export const taps = [];

export function planetClimate(input, options = {}) {
    const res = real.planetClimate(input, options);
    taps.push(res);
    return res;
}
