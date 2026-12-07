function initializeCheckboxSelectAllManagers() {
    new CheckboxSelectAllManager('.select-all-images', '.select-image');
    new CheckboxSelectAllManager('.select-all-attachments', '.select-attachment');
    new CheckboxSelectAllManager('.select-all-variants', '.select-variant');
    new CheckboxSelectAllManager('.select-all-active', '.select-active');
    new CheckboxSelectAllManager('.select-all-sku', '.select-sku');
    new CheckboxSelectAllManager('.select-all-name', '.select-name');
    new CheckboxSelectAllManager('.select-all-price', '.select-price');
    new CheckboxSelectAllManager('.select-all-available-accessories', '.select-available-accessory');
    new CheckboxSelectAllManager('.select-all-assigned-accessories', '.select-assigned-accessory');
    new CheckboxSelectAllManager('.select-all-available-related', '.select-available-related');
    new CheckboxSelectAllManager('.select-all-assigned-related', '.select-assigned-related');
}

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

document.addEventListener('DOMContentLoaded', () => {
    initializeCheckboxSelectAllManagers();
    scrollActiveProductIntoView();
});

// Products and variants the sidebar loads into its list while one scrolls or opens a product leave the list where
// it is; htmx fires this event on each product a page of the list brings.
document.addEventListener('htmx:afterSwap', (event) => {
    initializeCheckboxSelectAllManagers();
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
