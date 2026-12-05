// The static block selects, which the widget marks with data-static-block-select: they get a search by block name
// (Tom Select), the pencil beside each one follows the chosen block before it is saved, and the "Also used in" text
// below, which names the users of the saved block, shows only while the saved block is chosen.

function initStaticBlockSelects() {
    document.querySelectorAll('select[data-static-block-select]').forEach(select => {
        if (select.tomselect) return;
        const pencil = select.closest('.input-group').querySelector('a[data-edit-url]');
        const usage = document.getElementById(select.id + '_helptext');

        // Tom Select passes a choice on to the select as a change event.
        const followChoice = () => {
            const id = select.value;
            pencil.hidden = !id;
            if (id) {
                pencil.href = pencil.dataset.editUrl.replace('{id}', encodeURIComponent(id));
            } else {
                pencil.removeAttribute('href');
            }
            if (usage) usage.hidden = id !== select.dataset.savedValue;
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
