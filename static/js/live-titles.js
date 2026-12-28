// Measure only when a title or its available space changes. The browser
// handles the motion, including a pause at each end of the text.
(() => {
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const running = new WeakMap();

    function update(box) {
        if (!box?.firstElementChild) return;
        const text = box.firstElementChild;
        const previous = running.get(box);
        const distance = text.offsetWidth - box.clientWidth;
        if (previous?.text === text && previous.distance === distance && !reduced.matches && box.clientWidth) return;
        previous?.animation.cancel();
        running.delete(box);
        if (reduced.matches || !box.clientWidth || distance < 2) return;

        const speed = parseFloat(getComputedStyle(box).fontSize) * 2;
        const travel = distance / speed;
        const duration = travel + 3;
        const animation = text.animate([
            {transform: 'translateX(0)'},
            {transform: 'translateX(0)', offset: 1.5 / duration},
            {transform: 'translateX(-' + distance + 'px)', offset: 1 - 1.5 / duration},
            {transform: 'translateX(-' + distance + 'px)'},
        ], {duration: duration * 1000, iterations: Infinity, direction: 'alternate', delay: 1500, easing: 'linear'});
        running.set(box, {text, distance, animation});
    }

    const sizes = new ResizeObserver(entries => {
        for (const {target} of entries) update(target.closest('[data-pan]'));
    });
    function observe(root, added) {
        if (root.nodeType !== Node.ELEMENT_NODE) return;
        const boxes = root.matches('[data-pan]') ? [root] : root.querySelectorAll('[data-pan]');
        for (const box of boxes) {
            for (const element of [box, box.firstElementChild]) {
                if (added) sizes.observe(element);
                else sizes.unobserve(element);
            }
            if (!added) {
                running.get(box)?.animation.cancel();
                running.delete(box);
            }
        }
    }
    observe(document.body, true);
    new MutationObserver(records => {
        for (const {addedNodes, removedNodes} of records) {
            removedNodes.forEach(node => observe(node, false));
            addedNodes.forEach(node => observe(node, true));
        }
    }).observe(document.body, {childList: true, subtree: true});
    reduced.addEventListener('change', () => document.querySelectorAll('[data-pan]').forEach(update));
})();
