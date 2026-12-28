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
            options.body.set('result', event.submitter.value);
            notice.textContent = 'Saving…';
        }
        try {
            const response = await fetch(location.pathname, options);
            if (response.status === 409) return lobby();
            if (!response.ok) throw Error();
            const html = await response.text();
            if (request.signal.aborted) return;
            // Keep the search input, keyboard and result list intact during team updates.
            const signature = html.replace(/name="csrfmiddlewaretoken" value="[^"]*"/g, '');
            if (version !== signature) {
                team.innerHTML = html;
                version = signature;
            }
            if (team.querySelector('[data-picked]')) return lobby();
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
