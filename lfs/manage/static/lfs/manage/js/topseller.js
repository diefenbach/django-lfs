// "Select all" checkboxes of the topseller page; drag and drop lives in product-lists.js.
function initializeCheckboxes() {
    new CheckboxSelectAllManager('.select-all-topseller', '.select-topseller');
    new CheckboxSelectAllManager('.select-all-products', '.select-product');
}

document.addEventListener('DOMContentLoaded', initializeCheckboxes);
document.addEventListener('htmx:afterSwap', initializeCheckboxes);
