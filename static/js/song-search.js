// A small local catalog needs no requests while typing. Keep GET search
// available as a fallback when JavaScript is disabled.
(() => {
    function filter(input) {
        const root = input.closest('[data-song-search]');
        const terms = input.value.trim().toLowerCase().split(/\s+/);
        let matches = 0;
        for (const row of root.querySelectorAll('[data-track]')) {
            const text = row.querySelector('[data-track-text]').textContent.toLowerCase();
            const show = terms.every(term => text.includes(term));
            row.toggleAttribute('data-filtered', !show);
            if (!show) row.querySelector('input[type=radio]').checked = false;
            if (show) matches++;
        }
        root.querySelector('[data-empty]').hidden = matches > 0;
        root.dispatchEvent(new Event("filtered", {bubbles:true}));
    }

    const selector = '[data-song-search] [name=search]';
    document.addEventListener('input', event => {
        if (event.target.matches(selector)) filter(event.target);
    });
    document.addEventListener('DOMContentLoaded', () => {
        for (const input of document.querySelectorAll(selector)) {
            input.form.addEventListener('submit', event => event.preventDefault());
            filter(input);
        }
    });
})();
