/**
 * The confirm page of a back-in-stock notification (lfs/catalog/back_in_stock/confirm.html): with JavaScript the
 * page confirms by itself. It sends the confirm POST with fetch on load; the page already has the layout of the
 * confirmed page, so on success only the heading and the text change and the links below appear; on an error the
 * page says so and offers to try again. Opening the link alone (a GET, as mail scanners do) confirms nothing, as a
 * scanner does not run this script; without JavaScript the page shows the form with its button instead.
 */
document.addEventListener('DOMContentLoaded', () => {
    const page = document.querySelector('#back-in-stock-page.back-in-stock-auto');
    if (!page) return;
    const spinner = page.querySelector('[data-heading] .spinner-border');
    const heading = page.querySelector('[data-heading-text]');
    const text = page.querySelector('[data-text]');
    const retry = page.querySelector('[data-retry]');
    const done = page.querySelector('[data-done]');
    const icon = (name) => {
        const i = document.createElement('i');
        i.className = `bi ${name} me-2`;
        i.setAttribute('aria-hidden', 'true');
        return i;
    };

    const confirm = async () => {
        retry.hidden = true;
        spinner.hidden = false;
        page.querySelector('[data-heading] .bi')?.remove();
        const body = new FormData();
        body.append('csrfmiddlewaretoken', page.querySelector('[name="csrfmiddlewaretoken"]').value);
        try {
            const response = await fetch(page.dataset.url, {method: 'POST', body});
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            heading.before(icon('bi-check-circle-fill text-success'));
            heading.textContent = page.dataset.doneHeading;
            text.textContent = page.dataset.doneText;
            done.style.visibility = '';
            document.title = document.title.replace(/^[^|]*/, `${page.dataset.doneHeading} `);
        } catch (error) {
            console.error('Confirming the back-in-stock notification failed:', error);
            heading.before(icon('bi-exclamation-circle-fill text-danger'));
            heading.textContent = page.dataset.errorHeading;
            text.textContent = page.dataset.errorText;
            retry.hidden = false;
        } finally {
            spinner.hidden = true;
        }
    };

    retry.querySelector('button').addEventListener('click', confirm);
    confirm();
});
