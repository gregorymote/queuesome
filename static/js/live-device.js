(() => {
    const card = document.querySelector('[data-device-card]');
    const state = document.querySelector('[data-live-state]');
    const form = card.querySelector('form');
    const icon = card.querySelector('[data-icon]');
    const title = card.querySelector('[data-title]');
    const detail = card.querySelector('[data-detail]');
    let timer, checking = false, retryAt = 0;

    function syncControls() {
        card.hidden = !!state.querySelector('[data-phase="ended"]');
        state.querySelectorAll('[data-needs-device]').forEach(button => {
            button.disabled = card.dataset.status !== 'ready';
        });
        if (card.hidden) clearTimeout(timer);
    }

    function render({status, name, type}) {
        const ready = status === 'ready';
        const reconnect = status === 'reconnect';
        const speaker = state.querySelector('[data-turn]') && card.dataset.speaker;
        const messages = {
            ready: [name, 'Active Spotify device'],
            blocked: ['Playback interrupted', 'Checking the selected device…'],
            inactive: ['No active device', 'Open Spotify and play a song on ' + (speaker || 'your preferred device') + '. We’ll detect it automatically.'],
            retry: ['Can’t reach Spotify', 'We’ll try again automatically.'],
            reconnect: ['Spotify disconnected', 'Reconnect to continue hosting.'],
        };
        const [heading, help] = messages[status];
        if (card.dataset.status === status && title.textContent === heading && detail.textContent === help) return;
        card.dataset.status = status;
        card.classList.remove("border-secondary", "border-success", "border-danger");
        card.classList.add(ready ? "border-success" : status === "retry" ? "border-secondary" : "border-danger");
        if (ready) card.dataset.speaker = name;
        const {glyph, sub} = getIconClass(ready ? type : null);
        icon.className = 'device-set ' + glyph + ' ' + sub;
        icon.style.color = ready ? '#1ed760' : status === 'retry' ? 'gray' : 'red';
        title.textContent = heading;
        detail.textContent = help;
        form.hidden = !reconnect;
        if (reconnect) form.querySelector('button').textContent = 'Reconnect Spotify';
        syncControls();
    }

    async function check() {
        if (!card.dataset.check || checking || document.hidden || card.hidden ||
            card.dataset.status === 'reconnect') return;
        clearTimeout(timer);
        if (Date.now() < retryAt) {
            timer = setTimeout(check, retryAt - Date.now());
            return;
        }
        checking = true;
        let delay = 15000;
        try {
            const response = await fetch(card.dataset.check, {
                method: 'POST', redirect: 'error',
                headers: {'X-CSRFToken': form.elements.csrfmiddlewaretoken.value},
                signal: AbortSignal.timeout(12000),
            });
            if (!response.ok) throw Error();
            const data = await response.json();
            render(data);
            if (data.status === 'inactive') delay = 4000;
            if (data.retry_after) retryAt = Date.now() + data.retry_after * 1000;
        } catch {
            render({status: 'retry'});
        } finally {
            checking = false;
            if (!card.hidden && card.dataset.status !== 'reconnect') timer = setTimeout(check, delay);
        }
    }

    new MutationObserver(syncControls).observe(state, {childList: true});
    window.addEventListener('live-playback-error', () => {
        if (card.dataset.status === 'ready') {
            render({status: 'blocked'});
        }
    });
    document.addEventListener('visibilitychange', check);
    check();
})();
