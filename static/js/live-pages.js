// Keep the current task and page when polling replaces a list.
(() => {
    const main = document.querySelector('.participant, [data-host-dashboard]');
    const pages = new Map();
    let browsing = false;
    let round;
    function paginate(list, key) {
        const items = [...list.children].filter(item => !item.hasAttribute('data-filtered'));
        const compact = innerHeight < 700;
        const size = list.matches('.live-vibes') ? (compact ? 3 : 5)
            : list.matches('[data-roster]') ? (compact ? 4 : 6)
            : list.matches('[data-matches]') && innerHeight < 460 ? 1
            : list.closest('.scores') ? (compact ? 3 : 5)
            : compact ? 2 : 4;
        const count = Math.ceil(items.length / size);
        const selected = items.findIndex(item => item.querySelector('input:checked'));
        const page = selected >= 0 ? Math.floor(selected / size)
            : Math.min(pages.get(key) || 0, Math.max(0, count - 1));
        pages.set(key, page);
        const controls = list.nextElementSibling;
        if (controls?.matches('[data-pager]')) controls.remove();
        items.forEach((item, index) => { item.hidden = Math.floor(index / size) !== page; });
        if (count <= 1) return;
        const bar = document.createElement('div');
        bar.dataset.pager = '';
        bar.innerHTML = '<button type="button" class="btn button-white">Back</button>' +
            '<span aria-live="polite"></span><button type="button" class="btn button-white" data-next>Next</button>';
        bar.querySelector('span').textContent = (page + 1) + ' / ' + count;
        const [back, next] = bar.querySelectorAll('button');
        back.disabled = page === 0;
        next.disabled = page === count - 1;
        for (const button of [back, next]) {
            button.onclick = () => {
                if (list.matches('.live-vibes')) browsing = true;
                pages.set(key, page + (button === next ? 1 : -1));
                const checked = list.querySelector('input:checked');
                if (checked) checked.checked = false;
                paginate(list, key);
            };
        }
        list.after(bar);
    }

    let hostPanel = 'host-now';
    let hostPhase;

    function selectPanel(group, target) {
        for (const button of group.children) {
            const id = button.getAttribute('aria-controls');
            const active = id === target;
            document.getElementById(id).hidden = !active;
            button.setAttribute('aria-pressed', String(active));
            button.classList.toggle('button-black', active);
            button.classList.toggle('button-white', !active);
        }
    }

    function render() {
        const hostTabs = main.querySelector('[data-host-tabs]');
        if (hostTabs) {
            const phase = hostTabs.closest('[data-turn]').dataset.phase;
            if (phase === 'results' && phase !== hostPhase) hostPanel = 'host-now';
            hostPhase = phase;
            selectPanel(hostTabs, hostPanel);
        }
        const vibes = main.querySelector('[data-vibes]');
        if (vibes) {
            const id = vibes.querySelector('form').action;
            if (round !== id) {
                round = id;
                pages.clear();
                browsing = false;
            }
            const team = vibes.querySelector('[data-team-vibes]');
            const mine = vibes.querySelector('[data-my-vibes]');
            if (team && mine) {
                team.hidden = browsing;
                mine.hidden = !browsing;
            }
        }
        main.querySelectorAll('[data-pages]').forEach((list, i) => {
            const key = list.closest('form')?.dataset.choice || list.closest('[data-score-panel]')?.id || i;
            paginate(list, key);
        });
    }
    main.addEventListener('click', event => {
        const tabs = event.target.closest('[data-score-tabs], [data-host-tabs]');
        if (tabs && event.target.matches('button')) {
            const target = event.target.getAttribute('aria-controls');
            if (tabs.hasAttribute('data-host-tabs')) hostPanel = target;
            selectPanel(tabs, target);
        }
        if (event.target.closest('[data-change-vibe]')) {
            event.target.form.querySelector('input:checked').checked = false;
        }
        if (event.target.closest('[data-switch-vibes]')) {
            browsing = !browsing;
            render();
        }
    });
    main.addEventListener('change', event => {
        if (event.target.closest('[data-my-vibes]')) browsing = true;
    });
    main.addEventListener('filtered', () => {
        pages.delete('propose');
        render();
    });
    const observer = new MutationObserver(render);
    for (const part of main.querySelectorAll('[data-live-state], [data-results], [data-picker-team]')) {
        observer.observe(part, {childList: true});
    }
    window.addEventListener('resize', render);
    document.addEventListener('DOMContentLoaded', render);
})();
