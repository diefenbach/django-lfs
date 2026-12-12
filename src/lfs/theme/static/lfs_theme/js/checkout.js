// Checkout steps: show the shipping address, refresh shipping and payment, and add or remove vouchers.

/** Replace the checkout sections the server returned (cart, shipping, payment). */
const showCheckoutSections = (data) => {
    const sections = {'#cart-inline': data.cart, '#shipping-inline': data.shipping, '#payment-inline': data.payment};
    Object.entries(sections).forEach(([selector, html]) => {
        const element = document.querySelector(selector);
        if (element && html) element.innerHTML = html;
    });
};

const nextCheckoutSignal = abortPrevious();

/** Post the checkout form to its data-url and show the updated sections; only the answer to the last change counts. */
const refreshCheckout = async () => {
    const form = document.querySelector('.checkout-form');
    if (!form?.dataset.url) return;
    try {
        showCheckoutSections(await postJson(form.dataset.url, new FormData(form), nextCheckoutSignal()));
    } catch (error) {
        if (error.name !== 'AbortError') showRequestFailed(error);
    }
};

/** Post to ``url`` to add the voucher of the voucher field or remove the voucher; show cart and message. */
const changeVoucher = async (url, body) => {
    try {
        const data = await postJson(url, body);
        document.querySelector('.cart-inline').innerHTML = data.cart;
        document.querySelector('.voucher-inline').innerHTML = data.voucher_inline;
        const message = document.querySelector('.voucher-message');
        if (message && data.message !== undefined) {
            message.textContent = data.message;
            message.classList.toggle('valid', Boolean(data.is_valid_voucher));
            message.classList.toggle('invalid', !data.is_valid_voucher);
        }
    } catch (error) {
        showRequestFailed(error);
    }
};

/**
 * Show or hide the spinner in the buy button. While it spins, the button is locked, so the order goes out once.
 * Uses style.display like the payment add-ons (lfs-stripe), which toggle the same elements.
 */
const showPaySpinner = (busy) => {
    const button = document.getElementById('pay-button');
    const icon = document.getElementById('cart-icon');
    const spinner = document.getElementById('loading-spinner');
    if (!button || !icon || !spinner) return;
    button.disabled = busy;
    icon.style.display = busy ? 'none' : '';
    spinner.style.display = busy ? 'inline-block' : 'none';
};

document.addEventListener('DOMContentLoaded', () => {
    // Sending the order: a payment add-on that sends it itself (lfs-stripe) prevents the default and runs its own spinner.
    document.addEventListener('submit', (event) => {
        if (!event.defaultPrevented && event.target.querySelector('#pay-button')) showPaySpinner(true);
    });
    // Coming back with the browser's back button (e.g. from PayPal) restores the page as it was: unlock the button.
    window.addEventListener('pageshow', (event) => {
        if (event.persisted) showPaySpinner(false);
    });

    document.addEventListener('change', (event) => {
        if (event.target.matches('#id_no_shipping')) {
            const shippingAddress = document.querySelector('.shipping-address');
            if (shippingAddress) shippingAddress.hidden = !event.target.checked;
            refreshCheckout();
        } else if (event.target.matches('.update-checkout')) {
            refreshCheckout();
        }
    });

    const checkAndPay = document.querySelector('.checkout-check-and-pay');
    if (!checkAndPay) return;

    checkAndPay.addEventListener('click', (event) => {
        // Both buttons post their data-url with the CSRF token: the views refuse GET.
        const deleteButton = event.target.closest('.delete-voucher');
        const addButton = event.target.closest('.add-voucher');
        if (deleteButton) {
            event.preventDefault();
            changeVoucher(deleteButton.dataset.url);
        } else if (addButton) {
            event.preventDefault();
            const voucher = document.querySelector('input[name="voucher"]').value;
            changeVoucher(addButton.dataset.url, new URLSearchParams({voucher}));
        }
    });
    checkAndPay.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && event.target.matches('input[name="voucher"]')) {
            event.preventDefault();
            document.querySelector('.add-voucher')?.click();
        }
    });
});
