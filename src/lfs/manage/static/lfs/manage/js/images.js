/**
 * The image library (manage/images/_list.html). Marking images and "Select all" are handled by sortable-items.js; the
 * save pill opens the delete dialog. Confirming it leaves the page with the marks unsaved on purpose, so the save
 * pill no longer counts as unsaved changes then (shared.js asks before leaving a page with a visible pill).
 */
document.addEventListener('submit', (event) => {
    if (event.target.id !== 'delete-dialog-form') return;
    const pill = document.querySelector('#images-form .lfs-action-bar');
    if (pill) pill.hidden = true;
});

document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.images-list [data-bs-toggle="popover"]').forEach((element) => new bootstrap.Popover(element));
});
