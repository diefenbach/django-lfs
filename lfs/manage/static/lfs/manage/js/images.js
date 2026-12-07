/**
 * The image library: counts the checked images, enables the delete button while some are checked, and toggles all
 * of them. The images load on scroll and with the search, so the checkboxes are looked up when they are used.
 */
document.addEventListener('DOMContentLoaded', function() {
    const toggleAllBtn = document.querySelector('.toggle-all');
    const deleteBtn = document.querySelector('.delete-button');
    const selectedCountEl = document.getElementById('selected-count');

    function checkboxes() {
        return Array.from(document.querySelectorAll('.toggle-images'));
    }

    function updateSelectionCount() {
        if (!selectedCountEl || !deleteBtn) return;
        const selectedCount = checkboxes().filter(cb => cb.checked).length;
        selectedCountEl.textContent = selectedCount;
        deleteBtn.disabled = selectedCount === 0;
    }

    document.addEventListener('change', function(event) {
        if (event.target.classList.contains('toggle-images')) {
            updateSelectionCount();
        }
    });
    // Images that load or are searched for come unchecked.
    document.addEventListener('htmx:afterSettle', updateSelectionCount);

    if (toggleAllBtn) {
        toggleAllBtn.addEventListener('click', function() {
            const all = checkboxes();
            const allChecked = all.every(cb => cb.checked);
            all.forEach(cb => cb.checked = !allChecked);
            updateSelectionCount();
        });
    }

    // Preview functionality is handled by HTMX attributes

    updateSelectionCount();

    // Initialize Bootstrap popovers
    const popoverTriggerList = document.querySelectorAll('[data-bs-toggle="popover"]');
    const popoverList = [...popoverTriggerList].map(popoverTriggerEl => new bootstrap.Popover(popoverTriggerEl));
});
