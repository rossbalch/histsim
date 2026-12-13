'use strict';
// One window for the whole world: the realm map and the chronicle open over the world viewer and are kept (not
// reloaded), so switching back and forth keeps each where it was. A page opened on its own still works as before.
(() => {
    const framed = window.parent !== window;
    if (framed) {
        // inside the viewer: links marked data-page switch pages instead of loading them
        document.addEventListener('click', event => {
            const link = event.target.closest?.('[data-page]');
            if (!link) return;
            event.preventDefault();
            window.parent.postMessage({ histsim: 'page', page: link.dataset.page, address: link.getAttribute('href') }, location.origin);
        });
        return;
    }
    const PAGES = { atlas: '/atlas', chronicle: '/chronicle', town: '/town' }, frames = {};
    const TITLES = { atlas: 'Realm map', chronicle: 'Chronicle', town: 'Town plan' };
    function show(page, address) {
        // a town plan is of one place in one year: asked for another, it is drawn afresh
        if (page === 'town' && frames.town && address?.startsWith('/town') && frames.town.getAttribute('src') !== address) frames.town.src = address;
        if (PAGES[page] && !frames[page]) {
            const frame = document.createElement('iframe');
            frame.className = 'page'; frame.src = address?.startsWith(PAGES[page]) ? address : PAGES[page]; frame.title = TITLES[page];
            document.body.append(frame);
            frames[page] = frame;
        }
        for (const [name, frame] of Object.entries(frames)) {
            frame.classList.toggle('on', name === page);
            if (name === page) { frame.contentWindow?.postMessage({ histsim: 'shown' }, location.origin); frame.focus(); }
        }
        if (page === 'world') window.dispatchEvent(new Event('histsim-shown'));
    }
    document.addEventListener('click', event => {
        const link = event.target.closest?.('[data-page]');
        if (!link) return;
        event.preventDefault();
        show(link.dataset.page, link.getAttribute('href'));
    });
    window.addEventListener('message', event => {
        if (event.origin === location.origin && event.data?.histsim === 'page') show(event.data.page, event.data.address);
    });
    // a world is opened on its realm map (the start page goes to /#atlas); the world viewer waits underneath
    if (location.hash === '#atlas') show('atlas', '/atlas');
})();
