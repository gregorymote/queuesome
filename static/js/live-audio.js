// Original rehearsal loops. Schedule against the server's playback position.
(() => {
    const patterns = {
        coast: [48, 7, 4, 9], orbit: [45, 3, 10, 5], sun: [50, 5, 9, 7],
        neon: [42, 7, 3, 10], rain: [47, 3, 5, 10], park: [46, 5, 7, 2],
        miles: [43, 9, 5, 7], radio: [48, 5, 10, 7],
    };
    let audio, output, current, release;
    const resume = document.querySelector('[data-resume]');
    const frequency = note => 440 * 2 ** ((note - 69) / 12);

    function note(at, pitch, type, length, volume) {
        const oscillator = audio.createOscillator();
        const gain = audio.createGain();
        oscillator.type = type;
        oscillator.frequency.value = frequency(pitch);
        gain.gain.setValueAtTime(0, at);
        gain.gain.linearRampToValueAtTime(volume, at + .015);
        gain.gain.exponentialRampToValueAtTime(.0001, at + length);
        oscillator.connect(gain).connect(output);
        oscillator.start(at);
        oscillator.stop(at + length);
    }

    function silence() {
        if (output) output.disconnect();
        if (release) release();
        output = release = current = null;
        resume.dataset.audio = 'idle';
    }

    function begin(el, now) {
        const [root, ...chords] = patterns[el.dataset.track];
        output = audio.createGain();
        output.connect(audio.destination);
        const start = audio.currentTime - (now - Number(el.dataset.start));
        const end = start + Number(el.dataset.end) - Number(el.dataset.start);
        const step = 60 / (96 + root % 7 * 4) / 2;
        const melody = [0, 4, 7, 11, 7, 14, 12, 9, 7, 4, 2, 4, 9, 7, 4, 2];
        for (let i = Math.max(0, Math.ceil((audio.currentTime - start) / step));
             start + i * step < end; i++) {
            const at = start + i * step;
            const bass = root + [0, ...chords][Math.floor(i / 8) % 4];
            if (i % 2 === 0) note(at, bass - 12, 'sine', .48, .23);
            if (i % 4 === 0) {
                note(at, bass, 'triangle', 1.2, .08);
                note(at, bass + 7, 'triangle', 1.2, .06);
            }
            note(at, root + 12 + melody[(i + root) % melody.length], 'triangle', .38, .085);
        }
        output.gain.setValueAtTime(.75, Math.max(audio.currentTime, end - .25));
        output.gain.linearRampToValueAtTime(0, end);
        resume.dataset.audio = 'running';
    }

    function sync(el, now) {
        if (!el || now >= Number(el.dataset.end)) {
            silence();
            resume.hidden = true;
            return;
        }
        resume.hidden = audio?.state === 'running';
        if (!resume.hidden || current === el.dataset.playing) return;
        silence();
        current = el.dataset.playing;
        if (!navigator.locks) return begin(el, now);
        const id = current;
        navigator.locks.request('queuesome-' + location.pathname, {ifAvailable:true}, lock => {
            if (!lock || current !== id) {
                if (current === id) current = null;
                return;
            }
            begin(el, now);
            return new Promise(resolve => { release = resolve; });
        });
    }

    function enable() {
        audio ??= new AudioContext();
        return audio.resume();
    }
    resume.addEventListener('click', enable);
    window.liveAudio = {enable, sync};
})();
