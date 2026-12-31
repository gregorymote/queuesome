(() => {
    const state = document.querySelector('[data-live-state]');
    const manage = document.querySelector('#manage-code');
    const emoji = document.querySelector('#team-emoji');
    const invite = document.querySelector('#invite-team');

    function updateAccess(row) {
        const form = manage.querySelector('form');
        const access = form.querySelector('[data-access]');
        access.hidden = !row;
        const qr = form.querySelector('[data-host-invite]');
        qr.hidden = !row?.dataset.inviteUrl;
        qr.dataset.url = row?.dataset.inviteUrl || '';
        if (qr.hidden) invite.close();
        const help = form.querySelector('[data-help]');
        help.textContent = '';
        if (row) {
            const used = Number(row.dataset.size) > 0;
            const closed = row.hasAttribute('data-closed');
            access.value = used ? (closed ? 'open' : 'close') : 'remove';
            access.textContent = used ? (closed ? 'Reopen joining' : 'Close joining') : 'Remove unused code';
            help.textContent = used ? 'Current members and picks stay in the party.' : '';
        }
    }

    manage?.querySelector('[data-host-invite]').addEventListener('click', async event => {
        const button = event.currentTarget;
        const url = button.dataset.url;
        const error = manage.querySelector('[role=alert]');
        error.textContent = '';
        button.disabled = true;
        button.textContent = 'Loading QR code…';
        try {
            const response = await fetch(url, {redirect: 'error'});
            if (!response.ok) throw Error();
            const content = await response.text();
            if (!manage.open || button.dataset.url !== url) return;
            invite.querySelector('[data-invite-content]').innerHTML = content;
            button.disabled = false;
            button.focus();
            invite.showModal();
        } catch {
            if (manage.open && button.dataset.url === url) {
                error.textContent = 'Could not load the QR code. Check that joining is open and try again.';
            }
        } finally {
            button.disabled = false;
            button.textContent = 'Show team QR code';
        }
    });
    manage?.addEventListener('close', () => invite.close());

    function edit(row) {
        const form = manage.querySelector('form');
        form.setAttribute('action', row?.dataset.teamUrl || location.pathname);
        form.reset();
        form.elements.label.value = row?.dataset.label || '';
        manage.querySelector('h2').textContent = row ? 'Code ' + row.dataset.code : 'Add team';
        const save = form.querySelector('[value=label]');
        save.textContent = row ? 'Save label' : 'Create code';
        updateAccess(row);
        form.querySelector('[role=alert]').textContent = '';
        manage.showModal();
    }

    state?.addEventListener('click', event => {
        if (event.target.closest('[data-add-team]')) edit();
        if (event.target.closest('[data-manage]')) edit(event.target.closest('[data-team-url]'));
        if (event.target.closest('[data-invite]')) {
            // Joining may have reopened after this page was initially rendered.
            if (!invite) return location.reload();
            invite.querySelector('[data-copy]').textContent = 'Copy invite link';
            invite.showModal();
        }
        const icon = event.target.closest('[data-emoji]');
        if (icon) {
            for (const choice of emoji.querySelectorAll('[name=emoji]')) {
                choice.setAttribute('aria-pressed', choice.value === icon.textContent);
            }
            emoji.showModal();
        }
    });

    for (const button of document.querySelectorAll('[data-dismiss]')) {
        button.addEventListener('click', () => button.closest('dialog').close());
    }
    invite?.addEventListener('click', async event => {
        const link = event.target.closest('[data-copy]');
        if (!link) return;
        event.preventDefault();
        try {
            await navigator.clipboard.writeText(link.href);
            link.textContent = 'Copied!';
        } catch {
            window.prompt('Copy this invite link', link.href);
        }
    });
    for (const form of document.querySelectorAll('[data-team-action]')) {
        form.addEventListener('submit', async event => {
            event.preventDefault();
            if (form.hasAttribute('aria-busy')) return;
            const button = event.submitter;
            if (button.value === 'remove' && !confirm('Remove this unused code?')) return;
            const data = new FormData(form);
            data.set(button.name, button.value);
            form.setAttribute('aria-busy', 'true');
            try {
                const response = await fetch(form.getAttribute('action'), {method: 'POST', body: data});
                if (!response.ok) {
                    form.querySelector('[role=alert]').textContent = response.status === 409
                        ? 'Someone just joined. Close this window and manage the team again.'
                        : 'Could not save. Refresh and try again.';
                    return;
                }
                form.closest('dialog').close();
                window.dispatchEvent(new Event('live-team-update'));
            } catch {
                form.querySelector('[role=alert]').textContent = 'Check your connection and try again.';
            } finally {
                form.removeAttribute('aria-busy');
            }
        });
    }
    if (!state) return;
    function showCode() {
        const code = state.querySelector('[data-invite-code]');
        if (code && invite) code.textContent = invite.querySelector('strong').textContent;
    }
    showCode();
    new MutationObserver(() => {
        showCode();
        if (!manage && !state.querySelector('[data-invite]')) invite?.close();
        if (!state.querySelector('[data-emoji]')) emoji?.close();
        if (!state.querySelector('[data-add-team]')) manage?.close();
        if (manage?.open) {
            const url = manage.querySelector('form').getAttribute('action');
            if (url !== location.pathname) {
                const row = [...state.querySelectorAll('[data-team-url]')].find(item => item.dataset.teamUrl === url);
                if (row) updateAccess(row);
                else manage.close();
            }
        }
    }).observe(state, {childList: true});
})();
