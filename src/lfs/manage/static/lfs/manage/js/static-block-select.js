// The static block selects, which the widget marks with data-static-block-select: they get a search by block name
// (Tom Select). The preview button beside each one shows the chosen block in a modal, without leaving the page. The
// pencil opens the saved block; while another block is chosen but not saved it is
// disabled, as following it would leave the page and lose that choice. The "Also used in" text below, which names
// the users of the saved block, shows only while the saved block is chosen.

function initStaticBlockSelects() {
    document.querySelectorAll('select[data-static-block-select]').forEach(select => {
        if (select.tomselect) return;
        const pencil = select.closest('.input-group').querySelector('a.btn');
        const eye = select.closest('.input-group').querySelector('button[data-preview-url]');
        // shared.js opens the modal once the preview is swapped into its body.
        eye.addEventListener('click', () => {
            const url = eye.dataset.previewUrl.replace('{id}', encodeURIComponent(select.value));
            htmx.ajax('GET', url, {target: '#modal-body-xl', swap: 'innerHTML'});
        });
        const usage = document.getElementById(select.id + '_helptext');
        const saved = select.dataset.savedValue;
        const href = pencil.getAttribute('href');
        const title = pencil.title;

        // Tom Select passes a choice on to the select as a change event.
        const followChoice = () => {
            const unsaved = select.value !== saved;
            eye.hidden = !select.value;
            pencil.hidden = !saved && !select.value;
            pencil.classList.toggle('opacity-50', unsaved);
            pencil.title = unsaved ? pencil.dataset.unsavedTitle : title;
            if (unsaved) {
                pencil.removeAttribute('href');
                pencil.setAttribute('aria-disabled', 'true');
            } else {
                if (href) pencil.setAttribute('href', href);
                pencil.removeAttribute('aria-disabled');
            }
            if (usage) usage.hidden = unsaved;
        };
        select.addEventListener('change', followChoice);
        // After a rejected save the select shows the posted block, which may not be the saved one.
        followChoice();

        new TomSelect(select, {
            allowEmptyOption: true,  // keeps "No static block" selectable
            maxOptions: null,        // shows all blocks, not only the first 50
            // Keeps the results in the order of the list, by name; naming $score stops it from coming first.
            sortField: [{field: '$order'}, {field: '$score'}],
        });
    });
}

document.addEventListener('DOMContentLoaded', initStaticBlockSelects);
document.addEventListener('htmx:afterSwap', initStaticBlockSelects);
