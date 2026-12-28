// Cart page: change amounts or delete items without reloading.

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('cart-inline');
    if (!container) return;

    /**
     * Replace the cart with the server's HTML and update the header badge. The HTML is the whole cart_inline.html,
     * #cart-inline included: only its content goes in, so the container and its listeners stay.
     */
    const showCart = (html) => {
        const answer = document.createElement('template');
        answer.innerHTML = html;
        container.replaceChildren(...(answer.content.querySelector('#cart-inline') ?? answer.content).childNodes);
        const count = container.querySelector('#cart-items-count-value')?.dataset.cartItemsCountValue ?? 0;
        updateCartBadge(count);
        document.body.dispatchEvent(new CustomEvent('cart-updated'));
    };

    const nextSignal = abortPrevious();
    const refresh = async () => {
        const form = document.getElementById('cart-form');
        if (!form) return;
        try {
            const data = await postJson(form.action, new FormData(form), nextSignal());
            showCart(data.html);
        } catch (error) {
            if (error.name !== 'AbortError') showRequestFailed(error);
        }
    };

    container.addEventListener('change', (event) => {
        if (event.target.matches('.cart-amount')) {
            refresh();
        }
    });

    // Enter in an amount field updates the cart instead of submitting the form. Browsers fire change on Enter before
    // submit, which already sends the update; leaving the field fires it where a browser does not, and only when the
    // amount changed. Refreshing here as well would send the update twice.
    container.addEventListener('submit', (event) => {
        event.preventDefault();
        event.target.querySelector('.cart-amount:focus')?.blur();
    });

    /** Dim the line and show the spinner instead of its delete icon while it is deleted, or undo that. */
    const showDeleting = (deleteButton, deleting) => {
        deleteButton.closest('.cart-item').classList.toggle('cart-item-deleting', deleting);
        deleteButton.querySelector('.icon-trash').toggleAttribute('hidden', deleting); // an SVG has no property ``hidden``
        deleteButton.querySelector('.spinner-border').hidden = !deleting;
    };

    container.addEventListener('click', async (event) => {
        // The delete button posts its data-url: the view refuses GET, so the line cannot be deleted by a link.
        const deleteButton = event.target.closest('.delete-cart-item');
        if (!deleteButton) return;
        // A second click (or Enter) while the line is being deleted does nothing.
        if (deleteButton.closest('.cart-item-deleting')) return;
        showDeleting(deleteButton, true);
        try {
            const response = await fetch(deleteButton.dataset.url, {method: 'POST', headers: {'X-CSRFToken': getCsrfToken()}});
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            showCart(await response.text());
        } catch (error) {
            showDeleting(deleteButton, false);
            showRequestFailed(error);
        }
    });
});
