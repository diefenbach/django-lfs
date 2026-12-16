// The "select all" checkboxes of the variants table; they listen on the document, so once per page is enough.
new CheckboxSelectAllManager('.select-all-active', '.select-active');
new CheckboxSelectAllManager('.select-all-sku', '.select-sku');
new CheckboxSelectAllManager('.select-all-name', '.select-name');
new CheckboxSelectAllManager('.select-all-price', '.select-price');

function scrollActiveProductIntoView() {
    const active = document.getElementById('active-product');
    if (!active) return;

    let container = active.parentElement;
    while (container) {
        const overflowY = getComputedStyle(container).overflowY;
        if (overflowY === 'auto' || overflowY === 'scroll') break;
        container = container.parentElement;
    }
    if (!container) return;

    const containerRect = container.getBoundingClientRect();
    const activeRect = active.getBoundingClientRect();
    container.scrollTop += (activeRect.top - containerRect.top)
        - (container.clientHeight / 2) + (activeRect.height / 2);
}

document.addEventListener('DOMContentLoaded', scrollActiveProductIntoView);

// Products and variants the sidebar loads into its list while one scrolls or opens a product leave the list where
// it is; htmx fires this event on each product a page of the list brings.
document.addEventListener('htmx:afterSwap', (event) => {
    if (!event.target.parentElement?.closest('#products-list')) {
        scrollActiveProductIntoView();
    }
});
/**
 * Categories tab of a product: shows the checked categories as chips (with an × that unchecks them), counts the
 * checked categories below each branch, expands and collapses branches, and filters the tree by name. Everything is
 * derived from the checkboxes, which are what the form sends.
 */
function initializeProductCategories() {
    const form = document.getElementById('product-categories');
    if (!form || form.dataset.initialized) return;
    form.dataset.initialized = 'true';

    const chips = form.querySelector('[data-category-chips]');
    const none = form.querySelector('[data-category-none]');
    const chipTemplate = form.querySelector('[data-category-chip]');
    const filter = form.querySelector('[data-category-filter]');
    const checkboxes = () => form.querySelectorAll('input[name="categories"]');
    const childList = (node) => node.querySelector(':scope > ul');

    function setExpanded(node, expanded) {
        const toggle = node.querySelector(':scope > div > [data-category-toggle]');
        if (!toggle) return;
        childList(node).hidden = !expanded;
        toggle.setAttribute('aria-expanded', String(expanded));
        toggle.querySelector('i').className = expanded ? 'bi bi-chevron-down' : 'bi bi-chevron-right';
    }

    function refresh() {
        chips.replaceChildren();
        const checked = [...checkboxes()].filter((checkbox) => checkbox.checked);
        for (const checkbox of checked) {
            const chip = chipTemplate.content.firstElementChild.cloneNode(true);
            chip.querySelector('[data-chip-path]').textContent = checkbox.dataset.path;
            chip.querySelector('button').addEventListener('click', () => {
                checkbox.checked = false;
                checkbox.dispatchEvent(new Event('change', { bubbles: true }));
            });
            chips.append(chip);
        }
        none.hidden = checked.length > 0;

        for (const count of form.querySelectorAll('[data-category-count]')) {
            const node = count.closest('[data-category-node]');
            const below = childList(node).querySelectorAll('input[name="categories"]:checked').length;
            count.textContent = below;
            count.hidden = below === 0;
        }
    }

    function applyFilter() {
        const text = filter.value.trim().toLowerCase();
        const nodes = [...form.querySelectorAll('[data-category-node]')].reverse(); // children before parents
        for (const node of nodes) {
            if (!text) {
                node.hidden = false;
                continue;
            }
            const name = node.querySelector(':scope > div label').textContent.toLowerCase();
            const list = childList(node);
            const childMatches = list ? [...list.children].some((child) => !child.hidden) : false;
            node.hidden = !name.includes(text) && !childMatches;
            if (childMatches) setExpanded(node, true);
        }
    }

    // Only the checkboxes: the filter's change on blur would rebuild the chips under a click on a chip's ×.
    form.addEventListener('change', (event) => {
        if (event.target.name === 'categories') refresh();
    });
    form.addEventListener('click', (event) => {
        const toggle = event.target.closest('[data-category-toggle]');
        if (!toggle) return;
        setExpanded(toggle.closest('[data-category-node]'), toggle.getAttribute('aria-expanded') !== 'true');
    });
    filter.addEventListener('input', applyFilter);
    // Enter in the filter would submit the form.
    filter.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') event.preventDefault();
    });

    refresh();
}

document.addEventListener('DOMContentLoaded', initializeProductCategories);
document.addEventListener('htmx:afterSwap', initializeProductCategories);
/**
 * The Variants tab (manage/products/tabs/_variants.html), one form saved by the save pill.
 *
 * - Sorting: each [data-sortable-list="<kind>"] sorts its [data-sort-item="<kind>"] children by dragging their
 *   [data-sort-handle="<kind>"] (SortableJS); with the keyboard, Alt+Arrow up/down on the focused handle moves one
 *   place. The kinds keep the lists apart, so the handle of an option does not drag its property. Each item sends its
 *   id in a hidden checkbox, so the form sends them in the order shown; the save pill sees moved rows by itself.
 * - Removing: the trash button of a [data-removable] item marks it "Will be removed" (checks its [data-remove-mark],
 *   disables its other fields); clicking again (Undo) takes the mark back. An item added on the page (data-new) is
 *   taken out at once.
 * - Adding: "Add property" and "Add option" put new rows (from the templates #variants-new-property and
 *   #variants-new-option, keys "new-<n>") into the form; "Add variants" asks the server for the rows of the new
 *   variants (htmx, _variant_rows.html) and appends them to the table. All are created when the form is saved.
 * - Saving while items are marked asks first in the large modal, which lists them; its button submits the form with
 *   "confirmed".
 */
(function () {
    function initSortables(root) {
        root.querySelectorAll('[data-sortable-list]').forEach(function (list) {
            if (list.hasAttribute('data-sortable')) return;
            list.setAttribute('data-sortable', '');
            const kind = list.dataset.sortableList;
            Sortable.create(list, {
                handle: '[data-sort-handle="' + kind + '"]',
                draggable: '[data-sort-item="' + kind + '"]',
                animation: 150,
            });
        });
    }

    document.addEventListener('keydown', function (event) {
        const handle = event.target.closest && event.target.closest('[data-sort-handle]');
        if (!handle || !event.altKey || (event.key !== 'ArrowUp' && event.key !== 'ArrowDown')) return;
        event.preventDefault();
        const selector = '[data-sort-item="' + handle.dataset.sortHandle + '"]';
        const item = handle.closest(selector);
        const sibling = event.key === 'ArrowUp' ? item.previousElementSibling : item.nextElementSibling;
        if (!sibling || !sibling.matches(selector)) return;
        if (event.key === 'ArrowUp') sibling.before(item); else sibling.after(item);
        handle.focus();
    });

    let newCount = 0;

    function newRow(templateId, replacements) {
        let html = document.getElementById(templateId).innerHTML;
        for (const [placeholder, value] of Object.entries(replacements)) html = html.replaceAll(placeholder, value);
        const holder = document.createElement('template');
        holder.innerHTML = html.trim();
        return holder.content.firstElementChild;
    }

    function addProperty(tab) {
        const input = tab.querySelector('[data-new-property-name]');
        const key = 'new-' + (++newCount);
        const item = newRow('variants-new-property', {'__key__': key});
        item.querySelector('[name="new_property_name-' + key + '"]').value = input.value.trim();
        tab.querySelector('[data-sortable-list="local-property"]').append(item);
        initSortables(item);
        input.value = '';
        (item.querySelector('[data-new-option-names]')).focus();
    }

    function addOptions(property) {
        const input = property.querySelector('[data-new-option-names]');
        const list = property.querySelector('[data-sortable-list^="option-"]');
        // Several options are separated by semicolons, so a name may contain a comma, such as "1,2 m" (#140).
        input.value.split(';').map((name) => name.trim()).filter(Boolean).forEach(function (name) {
            const key = 'new-' + (++newCount);
            const row = newRow('variants-new-option', {'__key__': key, '__property__': property.dataset.propertyKey});
            row.querySelector('[name="new_option_name-' + key + '"]').value = name;
            row.querySelector('[data-removable-name]').textContent = name;
            list.append(row);
        });
        input.value = '';
        input.focus();
    }

    document.addEventListener('click', function (event) {
        const tab = event.target.closest('#variants-content');
        if (!tab) return;
        if (event.target.closest('[data-add-property]')) addProperty(tab);
        const addOption = event.target.closest('[data-add-option]');
        if (addOption) addOptions(addOption.closest('[data-property-key]'));
    });

    document.addEventListener('keydown', function (event) {
        if (event.key !== 'Enter') return;
        const tab = event.target.closest && event.target.closest('#variants-content');
        if (!tab) return;
        if (event.target.matches('[data-new-property-name]')) {
            event.preventDefault();
            addProperty(tab);
        } else if (event.target.matches('[data-new-option-names]')) {
            event.preventDefault();
            addOptions(event.target.closest('[data-property-key]'));
        }
    });

    document.addEventListener('click', function (event) {
        const button = event.target.closest('[data-remove-toggle]');
        if (!button) return;
        const item = button.closest('[data-removable]');
        if (item.hasAttribute('data-new')) {
            item.remove();
            return;
        }
        const removing = !item.classList.contains('is-removed');
        item.classList.toggle('is-removed', removing);
        const mark = item.querySelector('[data-remove-mark]');
        mark.checked = removing;
        // The fields of the item itself, not those of items nested in it (the options of a property).
        item.querySelectorAll('input:not([type="hidden"]):not([data-remove-mark]), select, textarea').forEach(function (field) {
            if (field.closest('[data-removable]') === item && field.form && field.form.id === 'variants-form' &&
                field.name !== 'variant' && field.name !== 'local_property' && field.name !== 'local_property_option') {
                field.disabled = removing;
            }
        });
        item.querySelectorAll('[data-removed-badge]').forEach(function (badge) {
            if (badge.closest('[data-removable]') === item) badge.hidden = !removing;
        });
        if (!button.dataset.labelRemove) button.dataset.labelRemove = button.getAttribute('aria-label');
        const label = removing ? button.dataset.labelUndo : button.dataset.labelRemove;
        button.setAttribute('aria-label', label);
        button.title = label;
        button.querySelector('i').className = removing ? 'bi bi-arrow-counterclockwise' : 'bi bi-trash';
        lfsMarkRemoveButton(button, removing);
        mark.dispatchEvent(new Event('change', {bubbles: true}));
    });

    document.addEventListener('submit', function (event) {
        const form = event.target;
        if (form.id !== 'variants-form') return;
        if (event.submitter && event.submitter.name === 'confirmed') return;
        const marked = [...form.querySelectorAll('[data-removable].is-removed')]
            // An option of a removed property goes with it.
            .filter((item) => !item.parentElement.closest('[data-removable].is-removed'));
        if (!marked.length) return;
        event.preventDefault();
        const body = document.getElementById('variants-remove-confirm').content.cloneNode(true);
        const list = body.querySelector('[data-remove-list]');
        marked.forEach(function (item) {
            const li = document.createElement('li');
            li.textContent = item.dataset.removeLabel;
            list.append(li);
        });
        document.getElementById('modal-title-lg').textContent =
            document.getElementById('variants-remove-confirm-title').textContent;
        document.getElementById('modal-body-lg').replaceChildren(body);
        bootstrap.Modal.getOrCreateInstance(document.getElementById('lfs-modal-lg')).show();
    }, true);

    // Only an active variant can be the default variant: a variant's radio in the column Default is enabled while
    // its Active checkbox is checked and the row is not marked for removal. Unchecking Active of the checked default
    // moves the choice to "Automatic", which the server would otherwise refuse to save.
    function syncDefaultRadio(row, moveChoice) {
        const active = row.querySelector('.select-active');
        const radio = row.querySelector('input[name="default_variant"]');
        if (!active || !radio) return;
        if (moveChoice && !active.checked && radio.checked) {
            document.getElementById('default-variant-none').checked = true;
        }
        radio.disabled = !active.checked || row.classList.contains('is-removed');
        const cell = radio.closest('[data-default-variant-cell]');
        if (active.checked) cell.removeAttribute('title');
        else cell.title = cell.dataset.inactiveTitle;
    }

    document.addEventListener('change', function (event) {
        const field = event.target;
        if (!field.form || field.form.id !== 'variants-form') return;
        if (field.matches('.select-all-active')) {
            field.form.querySelectorAll('#variants-rows [data-sort-item="variant"]').forEach((row) => syncDefaultRadio(row, true));
        } else if (field.matches('.select-active, [data-remove-mark]')) {
            syncDefaultRadio(field.closest('[data-sort-item="variant"]'), field.matches('.select-active'));
        }
    });

    document.addEventListener('DOMContentLoaded', function () {
        initSortables(document);
    });
    document.addEventListener('htmx:afterSettle', function (event) {
        initSortables(event.detail.elt);
        if (event.detail.elt.id === 'variants-rows') {
            event.detail.elt.querySelectorAll('[data-empty-row]').forEach((row) => row.remove());
        }
    });
})();
