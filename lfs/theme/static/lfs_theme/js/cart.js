// Cart page: change amounts or delete items without reloading.

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('cart-inline');
    if (!container) return;

    /** Replace the cart with the server's HTML and update the header badge. */
    const showCart = (html) => {
        container.innerHTML = html;
        const count = container.querySelector('#cart-items-count-value')?.dataset.cartItemsCountValue ?? 0;
        updateCartBadge(count);
        document.body.dispatchEvent(new CustomEvent('cart-updated'));
    };

    const refresh = async () => {
        const form = document.getElementById('cart-form');
        if (!form) return;
        try {
            const data = await postJson(form.action, new FormData(form));
            showCart(data.html);
        } catch (error) {
            console.error('Updating the cart failed:', error);
        }
    };

    container.addEventListener('change', (event) => {
        if (event.target.matches('.cart-amount')) {
            refresh();
        }
    });

    // Enter in an amount field updates the cart instead of submitting the form.
    container.addEventListener('submit', (event) => {
        event.preventDefault();
        refresh();
    });

    /** Dim the line and show the spinner instead of its delete icon while it is deleted, or undo that. */
    const showDeleting = (deleteLink, deleting) => {
        deleteLink.closest('.cart-item').classList.toggle('cart-item-deleting', deleting);
        deleteLink.querySelector('.bi-trash3-fill').hidden = deleting;
        deleteLink.querySelector('.spinner-border').hidden = !deleting;
    };

    container.addEventListener('click', async (event) => {
        const deleteLink = event.target.closest('.delete-cart-item');
        if (!deleteLink) return;
        event.preventDefault();
        // A second click (or Enter) while the line is being deleted does nothing.
        if (deleteLink.closest('.cart-item-deleting')) return;
        showDeleting(deleteLink, true);
        try {
            const response = await fetch(deleteLink.href, {method: 'POST', headers: {'X-CSRFToken': getCsrfToken()}});
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            showCart(await response.text());
        } catch (error) {
            showDeleting(deleteLink, false);
            console.error('Deleting the cart item failed:', error);
        }
    });
});
