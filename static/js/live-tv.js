(() => {
    const state = document.querySelector('[data-live-state]');
    const button = document.querySelector('[data-fullscreen]');
    const notice = document.querySelector('[data-notice]');
    let interval;

    async function fullscreen() {
        try {
            if (document.fullscreenElement) await document.exitFullscreen();
            else await document.documentElement.requestFullscreen();
        } catch {
            notice.textContent = 'Use your browser’s fullscreen command.';
        }
    }
    button.hidden = !document.fullscreenEnabled;
    button.addEventListener('click', fullscreen);
    document.addEventListener('keydown', event => {
        if (event.key === 'f' && !event.ctrlKey && !event.metaKey && !event.altKey) fullscreen();
    });

    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    function fit(element) {
        element.style.fontSize = '';
        if (element.hasAttribute('data-pan') && !reduced.matches) return;
        let size = parseFloat(getComputedStyle(element).fontSize);
        while (size > 12 && element.scrollHeight > element.clientHeight + (element.hasAttribute('data-pan') ? 1 : size * .28)) {
            size *= .92;
            element.style.fontSize = size + 'px';
        }
    }

    function artwork() {
        const image = state.querySelector('[data-cover]');
        if (!image) return;
        const link = image.closest('.cover');
        const failed = () => {
            if (image.hasAttribute('crossorigin')) {
                // A CDN may allow display but not palette sampling.
                image.removeAttribute('crossorigin');
                image.src = image.src;
            } else {
                link.hidden = true;
            }
        };
        const loaded = () => {
            if (!image.hasAttribute('crossorigin')) return;
            // Sample three colors only. The visible image is never filtered.
            const canvas = document.createElement('canvas');
            canvas.width = canvas.height = 2;
            const ctx = canvas.getContext('2d');
            if (!ctx) return;
            ctx.drawImage(image, 0, 0, 2, 2);
            const pixels = ctx.getImageData(0, 0, 2, 2).data;
            for (let i = 0; i < 3; i++) {
                const rgb = pixels.slice(i * 4, i * 4 + 3).join(' ');
                link.style.setProperty('--tone' + i, 'rgb(' + rgb + ')');
            }
        };
        image.onerror = failed;
        image.onload = loaded;
        if (image.complete) image.naturalWidth ? loaded() : failed();
    }

    function prepare() {
        artwork();
        clearInterval(interval);
        const pages = state.querySelector('[data-pages]');
        if (!pages) return;
        const slides = [];
        for (const panel of pages.querySelectorAll('.panel')) {
            const rows = [...panel.querySelectorAll('[data-paginate] > div')];
            const count = rows[0]?.classList.contains('pick') ? 3 : 5;
            for (let i = 0; i < Math.max(1, rows.length); i += count) {
                slides.push({panel, rows, start: i, count});
            }
        }
        if (!slides.length) return;
        const indicators = document.createElement('div');
        indicators.className = 'pages';
        indicators.setAttribute('aria-hidden', 'true');
        if (slides.length > 1) {
            for (const slide of slides) indicators.append(document.createElement('i'));
            pages.append(indicators);
        }
        let index = 0;
        function show() {
            const {panel, rows, start, count} = slides[index];
            for (const slide of slides) slide.panel.hidden = slide.panel !== panel;
            rows.forEach((row, n) => { row.hidden = n < start || n >= start + count; });
            [...indicators.children].forEach((dot, n) => dot.classList.toggle('selected', n === index));
            state.querySelectorAll('[data-fit]').forEach(el => { if (el.offsetHeight) fit(el); });
            index = (index + 1) % slides.length;
        }
        show();
        if (slides.length > 1) interval = setInterval(show, 12000);
    }

    function time(seconds) {
        const whole = Math.max(0, Math.floor(seconds));
        return Math.floor(whole / 60) + ':' + String(whole % 60).padStart(2, '0');
    }
    function progress() {
        const track = state.querySelector('[data-playing]');
        if (!track) return;
        const length = track.dataset.end - track.dataset.start;
        track.querySelector('[data-duration]').textContent = time(Math.round(length));
        track.querySelector('[data-elapsed]').textContent = time(track.querySelector('progress').value * length);
    }
    new MutationObserver(prepare).observe(state, {childList:true});
    prepare();
    progress();
    setInterval(progress, 500);
    const refit = () => state.querySelectorAll('[data-fit]').forEach(el => { if (el.offsetHeight) fit(el); });
    window.addEventListener('resize', refit);
    reduced.addEventListener('change', refit);
    document.fonts.ready.then(refit);
})();
