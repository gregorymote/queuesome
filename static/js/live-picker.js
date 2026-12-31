(() => {
    const clock = document.querySelector('[data-picker-deadline]');
    const team = document.querySelector('[data-picker-team]');
    const notice = document.querySelector('[data-picker-message]');
    const search = document.querySelector('[data-song-search]');
    const results = search.querySelector('[data-results]');
    const input = search.querySelector('[name=search]');
    const end = performance.now() + 1000 * (clock.dataset.pickerDeadline - clock.dataset.now);
    const lobby = () => location.replace(clock.dataset.lobby);
    let saving = false, version, poll, pending, debounce;

    function tick() {
        const seconds = Math.ceil((end - performance.now()) / 1000);
        if (seconds <= 0) {
            if (!saving) lobby();
            return;
        }
        clock.textContent = Math.floor(seconds / 60) + ':' +
            String(seconds % 60).padStart(2, '0') + ' left to submit';
        setTimeout(tick, 250);
    }

    async function updateTeam(event) {
        event?.preventDefault();
        if (saving) return;
        clearTimeout(poll);
        pending?.abort();
        const request = pending = new AbortController();
        const options = {headers: {'X-Live-Picker': 'team'}, signal: request.signal};
        if (event) {
            saving = true;
            options.method = 'POST';
            options.body = new FormData(event.target);
            notice.textContent = 'Saving…';
        }
        try {
            const response = await fetch(location.pathname, options);
            if (response.status === 409) return lobby();
            if (response.status === 400) {
                notice.textContent = (await response.json()).error;
                return;
            }
            if (!response.ok) throw Error();
            const html = await response.text();
            if (request.signal.aborted) return;
            // Keep the search input, keyboard and result list intact during team updates.
            const signature = html.replace(/name="csrfmiddlewaretoken" value="[^"]*"/g, '');
            if (version !== signature) {
                const checked = team.querySelector('input:checked')?.value;
                team.innerHTML = html;
                for (const radio of team.querySelectorAll('input[type=radio]')) {
                    if (radio.value === checked) radio.checked = true;
                }
                version = signature;
            }
            if (team.querySelector('[data-picked]')) return lobby();
            if (team.querySelector('[data-own-song]')) {
                team.hidden = false;
                search.hidden = true;
                document.querySelector('[data-search-help]').hidden = true;
            }
            if (event) {
                notice.textContent = 'Proposed to your team.';
                team.scrollIntoView({block: 'nearest'});
            }
        } catch {
            if (event) notice.textContent = 'Couldn’t save. Try again or refresh your search.';
        } finally {
            if (event) saving = false;
            if (performance.now() >= end && !saving) lobby();
            else if (request === pending) poll = setTimeout(updateTeam, 2500);
        }
    }

    results.addEventListener('change', event => {
        const row = event.target.closest('[data-track]');
        if (!row) return;
        input.blur();
        const preview = results.querySelector('[data-track-preview]');
        const art = row.querySelector('img').cloneNode();
        art.className = 'artwork-square rounded mb-2';
        preview.firstElementChild.replaceChildren(art, row.querySelector('[data-track-text]').cloneNode(true));
        preview.hidden = false;
        results.querySelector('[data-matches]').hidden = true;
        input.form.hidden = true;
    });
    results.addEventListener('click', event => {
        if (!event.target.closest('[data-change-song]')) return;
        results.querySelector('[data-track-preview]').hidden = true;
        results.querySelector('[data-matches]').hidden = false;
        results.querySelector('input:checked').checked = false;
        input.form.hidden = false;
        input.focus();
    });

    if (search.hasAttribute('data-remote')) {
        let active;
        const runSearch = async () => {
            clearTimeout(debounce);
            active?.abort();
            const query = input.value.trim();
            results.replaceChildren();
            if (!query) return;
            const request = active = new AbortController();
            results.textContent = 'Searching Spotify…';
            try {
                const response = await fetch('?' + new URLSearchParams({search: query}), {
                    headers: {'X-Live-Picker': 'results'}, signal: request.signal,
                });
                if (response.status === 409) return lobby();
                if (!response.ok) throw Error();
                const html = await response.text();
                if (!request.signal.aborted) results.innerHTML = html;
            } catch {
                if (!request.signal.aborted) results.textContent = 'Search failed. Press Enter to retry.';
            }
        };
        input.autocomplete = 'off';
        input.addEventListener('input', () => {
            active?.abort();
            clearTimeout(debounce);
            results.replaceChildren();
            debounce = setTimeout(runSearch, 350);
        });
        input.form.addEventListener('submit', event => {
            event.preventDefault();
            runSearch();
        });
    }
    team.addEventListener('submit', updateTeam);
    results.addEventListener('submit', updateTeam);
    poll = setTimeout(updateTeam, 2500);
    tick();
})();
