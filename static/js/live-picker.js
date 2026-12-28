(() => {
    const clock = document.querySelector('[data-picker-deadline]');
    const end = performance.now() + 1000 * (clock.dataset.pickerDeadline - clock.dataset.now);
    function tick() {
        const seconds = Math.ceil((end - performance.now()) / 1000);
        if (seconds <= 0) {
            location.replace(clock.dataset.lobby);
            return;
        }
        clock.textContent = seconds + 's left to propose';
        setTimeout(tick, 250);
    }
    tick();
})();
