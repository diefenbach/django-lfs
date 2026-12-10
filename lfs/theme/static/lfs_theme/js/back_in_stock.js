/**
 * The confirm page of a back-in-stock notification (lfs/catalog/back_in_stock/confirm.html): with JavaScript the
 * page confirms by itself. Its form's POST is sent with fetch, and the confirmed page's content replaces the page's
 * content in place. The button stays only for browsers without JavaScript; opening the link alone (a GET, as mail
 * scanners do) still confirms nothing, as a scanner does not run this script.
 */
document.addEventListener('DOMContentLoaded', async () => {
    const page = document.getElementById('back-in-stock-page');
    const form = page?.querySelector('form[data-auto-confirm]');
    if (!form) return;
    form.hidden = true;
    try {
        const response = await fetch(form.action, {method: 'POST', body: new FormData(form)});
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const html = new DOMParser().parseFromString(await response.text(), 'text/html');
        const confirmed = html.getElementById('back-in-stock-page');
        if (!confirmed) throw new Error('The answer has no confirmed page');
        page.replaceWith(confirmed);
        const crumbs = html.getElementById('breadcrumbs');
        if (crumbs) document.getElementById('breadcrumbs')?.replaceWith(crumbs);
        document.title = html.title;
    } catch (error) {
        console.error('Confirming the back-in-stock notification failed:', error);
        form.hidden = false;  // the customer confirms with the button
    }
});
