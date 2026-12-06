// "Select all" checkboxes of the featured page; drag and drop lives in product-lists.js.
function initializeCheckboxes() {
    new CheckboxSelectAllManager('.select-all-featured', '.select-featured');
    new CheckboxSelectAllManager('.select-all-products', '.select-product');
}

document.addEventListener('DOMContentLoaded', initializeCheckboxes);
document.addEventListener('htmx:afterSwap', initializeCheckboxes);
