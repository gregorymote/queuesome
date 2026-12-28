(() => {
    const state = document.querySelector('[data-live-state]');
    const host = document.querySelector('[data-control]');
    const message = document.querySelector('[data-notice]');
    let offset = 0, busy = false, timer;
    const now = () => (Date.now() + offset) / 1000;

    function signature(element) {
        const copy = element.cloneNode(true);
        copy.querySelectorAll('[name="csrfmiddlewaretoken"]').forEach(input => input.remove());
        return copy.innerHTML.trim();
    }
    let previous = signature(state);

    function updateClock() {
        const clock = state.querySelector('[data-deadline]');
        if (clock) clock.textContent = Math.max(0, Math.ceil(clock.dataset.deadline - now())) + 's left';
        const item = state.querySelector('[data-playing]');
        if (item) {
            const {start, end} = item.dataset;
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
                (command || !['ready','results'].includes(turn.dataset.phase))) {
                const response = await fetch(host.dataset.control, {
                    method:'POST', redirect:'error',
                    headers:{'X-CSRFToken':host.querySelector('[name=csrfmiddlewaretoken]').value},
                    body:new URLSearchParams({turn:turn.dataset.turn, action:command || 'tick'}),
                });
                if (!response.ok) {
                    message.textContent = 'Check the Spotify device and connection, then retry.';
                    return;
                }
                message.textContent = '';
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
    if (host) {
        state.addEventListener('click', event => {
            const button = event.target.closest('[data-command]');
            if (!button || (button.hasAttribute('data-confirm') && !confirm('End this party now?'))) return;
            if (button.dataset.command === 'play') window.liveAudio?.enable();
            refresh(button.dataset.command);
        });
    }
    document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
    setInterval(updateClock, 250);
    refresh();
})();
