(() => {
    const state = document.querySelector('[data-live-state]');
    const host = document.querySelector('[data-control]');
    const message = document.querySelector('[data-notice]');
    let offset = 0, busy = false, timer, retryAt = 0;
    const now = () => (Date.now() + offset) / 1000;

    function signature(element) {
        const copy = element.cloneNode(true);
        copy.querySelectorAll('[name="csrfmiddlewaretoken"]').forEach(input => input.remove());
        return copy.innerHTML.trim();
    }
    let previous = signature(state);

    function remaining(end) {
        const seconds = Math.max(0, Math.ceil(end - now()));
        return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
    }

    function updateClock() {
        const clock = state.querySelector('[data-deadline]');
        if (clock) clock.textContent = remaining(clock.dataset.deadline) + ' left';
        const item = state.querySelector('[data-playing]');
        if (item) {
            const {start, end} = item.dataset;
            const time = item.querySelector('[data-track-time]');
            if (time) time.textContent = remaining(end);
            item.querySelector('progress').value = (now() - start) / (end - start);
        }
        window.liveAudio?.sync(item, now());
    }

    async function refresh(command) {
        if (busy) {
            if (command) setTimeout(() => refresh(command), 250);
            return;
        }
        busy = true;
        clearTimeout(timer);
        try {
            const turn = state.querySelector('[data-turn]');
            if (host && turn && turn.dataset.phase !== 'ended' &&
                (command || (!turn.hasAttribute('data-worker') && (turn.dataset.phase !== 'results' || turn.hasAttribute('data-gap')) && Date.now() >= retryAt))) {
                const response = await fetch(host.dataset.control, {
                    method:'POST', redirect:'error',
                    headers:{'X-CSRFToken':host.querySelector('[name=csrfmiddlewaretoken]').value},
                    body:new URLSearchParams({turn:turn.dataset.turn, action:command || 'tick'}),
                });
                if (!response.ok) {
                    const error = await response.json().catch(() => ({}));
                    retryAt = Date.now() + 1000 * (error.retry_after || 10);
                    window.dispatchEvent(new Event('live-playback-error'));
                    message.textContent = error.error || 'Playback unavailable. Retrying automatically…';
                } else {
                    retryAt = 0;
                    message.textContent = '';
                }
            }
            const response = await fetch(location.href, {
                headers:{'X-Live-State':'1'}, redirect:'error',
            });
            if (response.status === 404) {
                state.textContent = 'This party is no longer available.';
                return;
            }
            if (!response.ok) throw Error();
            if (!host && message) message.textContent = "";
            offset = Number(response.headers.get('X-Live-Time')) - Date.now();
            const template = document.createElement('div');
            template.innerHTML = await response.text();
            const next = signature(template);
            if (next !== previous) {
                // A new proposal or roster update must not reset a pending choice.
                for (const radio of state.querySelectorAll('[data-choice] input:checked')) {
                    const form = radio.form;
                    for (const candidate of template.querySelectorAll('[data-choice] input[type=radio]')) {
                        if (candidate.form.getAttribute('action') === form.getAttribute('action') && candidate.value === radio.value &&
                            candidate.form.dataset.choice === form.dataset.choice) candidate.checked = true;
                    }
                }
                const open = state.querySelector('[data-upcoming][open]');
                const upcoming = template.querySelector('[data-upcoming]');
                if (open && upcoming?.dataset.upcoming === open.dataset.upcoming) upcoming.open = true;
                state.replaceChildren(...template.childNodes);
                previous = next;
            }
            updateClock();
            if (host) host.hidden = !!state.querySelector('[data-phase="ended"]');
        } catch {
            if (message) message.textContent = 'Reconnecting…';
        } finally {
            busy = false;
            timer = setTimeout(() => refresh(), state.querySelector('[data-playing]') ? 750 : 1600);
        }
    }
    state.addEventListener('submit', async event => {
        const form = event.target;
        if (!form.matches('[data-like]')) return;
        event.preventDefault();
        const button = form.querySelector('button');
        if (button.disabled) return;
        button.disabled = true;
        try {
            const response = await fetch(form.action, {
                method: 'POST', body: new FormData(form), headers: {'X-Live-Like': '1'},
            });
            if (!response.ok) throw Error();
            const {liked} = await response.json();
            form.elements.liked.value = liked ? '0' : '1';
            button.setAttribute('aria-pressed', String(liked));
            const icon = button.querySelector('.fa-thumbs-up');
            icon.classList.toggle('fa-solid', liked);
            icon.classList.toggle('fa-regular', !liked);
            button.querySelector('span').textContent = liked ? 'Liked' : 'Like';
        } catch {
            message.textContent = 'Like not saved. Check whether this song is still playing.';
        } finally {
            button.disabled = false;
        }
    });
    if (host) {
        // Unlock sample audio on the start gesture without navigating away.
        state.addEventListener('submit', async event => {
            if (!window.liveAudio || !event.target.matches('[data-start-party]')) return;
            event.preventDefault();
            window.liveAudio.enable();
            try {
                const response = await fetch(event.target.action, {method: 'POST', body: new FormData(event.target)});
                if (!response.ok) throw Error();
                refresh();
            } catch {
                message.textContent = 'Could not start the party. Try again.';
            }
        });
        state.addEventListener('click', event => {
            const button = event.target.closest('[data-command]');
            if (!button || (button.hasAttribute('data-confirm') && !confirm('End this party now?'))) return;
            refresh(button.dataset.command);
        });
    }
    window.addEventListener('live-team-update', () => refresh());
    document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
    setInterval(updateClock, 250);
    refresh();
})();
