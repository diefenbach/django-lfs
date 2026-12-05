// Product page: image gallery, variant selection, the price of configurable products, and adding them to the cart
// with the server's errors shown at their fields.
// All handlers are delegated from #product-inline, because variant changes replace its content.

/** Show ``text`` as the error of a property field, or remove its error when ``text`` is null. */
const showError = (input, text) => {
    const error = input.closest('.property-control')?.querySelector('.property-error');
    input.classList.toggle('is-invalid', text !== null);
    if (error) {
        error.textContent = text ?? '';
        error.hidden = text === null;
    }
};

/**
 * Add a configurable product to the cart. The server checks the entered values: on errors (422) they are shown at
 * their fields and the customer stays on the page; otherwise it answers the URL of the added-to-cart page, which the
 * browser opens. It is no redirect, as fetch would follow it and use up the page's messages.
 */
const addToCart = async (form, submitter) => {
    try {
        // Not form.action: the submit button named "action" hides that property.
        const response = await fetch(form.getAttribute('action'), {
            method: 'POST',
            body: new FormData(form, submitter),
            headers: {Accept: 'application/json'},
        });
        if (response.status === 422) {
            const {errors} = await response.json();
            form.querySelectorAll('.property-control input').forEach((input) => {
                showError(input, errors[input.name] ?? null);
            });
            form.querySelector('.is-invalid')?.focus();
            return;
        }
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const {url} = await response.json();
        location.href = url;
    } catch (error) {
        // Send the form the normal way, so the customer sees what the server answers.
        console.error('Adding to the cart failed:', error);
        form.dataset.native = '';
        form.requestSubmit(submitter);
    }
};

/** Point the address bar at the chosen variant, highlight the price box, and show the server's ``message``. */
const showVariant = (message) => {
    const url = document.getElementById('product-form')?.dataset.productUrl;
    if (url && url !== location.pathname) history.replaceState(null, '', url);

    const box = document.querySelector('#product-inline .product-box');
    box?.classList.add('variant-changed');

    const notice = document.getElementById('variant-notice');
    if (notice && message) {
        notice.querySelector('.toast-body').textContent = message;
        bootstrap.Toast.getOrCreateInstance(notice).show();
    }
};

/** Post the product form to ``url`` and replace the product with the variant the server returns. */
const loadVariant = async (url, formData) => {
    try {
        const response = await fetch(url, {method: 'POST', body: formData});
        const data = await response.json();
        document.getElementById('product-inline').innerHTML = data.product;
        showVariant(data.message);
        document.body.dispatchEvent(new CustomEvent('product-updated'));
    } catch (error) {
        console.error('Loading the variant failed:', error);
    }
};

/** Post the product form to the price URL of a configurable product and show the price of the chosen options. */
const updateConfigurablePrice = async (container, form) => {
    const url = container.querySelector('#cp-url')?.getAttribute('data');
    if (!url) return;
    try {
        const response = await fetch(url, {method: 'POST', body: new FormData(form)});
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        const prices = {
            // The standard price carries its asterisk (product_inline.html), as the bulk prices add-on sends it too.
            '.standard-price-value': `${data['price']}*`,
            '.for-sale-price-value': data['for-sale-price'],
            '.for-sale-standard-price-value': data['for-sale-standard-price'],
        };
        Object.entries(prices).forEach(([selector, text]) => {
            container.querySelectorAll(selector).forEach((element) => { element.textContent = text; });
        });
        // The packing result is HTML rendered by the server.
        container.querySelectorAll('.packing-result').forEach((element) => { element.innerHTML = data['packing-result']; });
    } catch (error) {
        console.error('Calculating the price failed:', error);
    }
};

/** Line the variant list up as a table when its columns fit into the box; otherwise its rows' values wrap. */
const fitVariantList = () => {
    const list = document.querySelector('#product-inline .variant-list');
    if (!list) return;
    list.classList.add('as-table');
    if (list.scrollWidth > list.clientWidth) list.classList.remove('as-table');
};

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('product-inline');
    if (!container) return;

    fitVariantList();
    document.body.addEventListener('product-updated', fitVariantList);
    let resizing = null;
    window.addEventListener('resize', () => {
        cancelAnimationFrame(resizing);
        resizing = requestAnimationFrame(fitVariantList);
    });

    // Gallery: a click on a thumbnail shows it as the main image.
    container.addEventListener('click', (event) => {
        const link = event.target.closest('.sub-images a');
        if (!link) return;
        event.preventDefault();
        const thumbnail = link.querySelector('img');
        const main = container.querySelector('.main-image img');
        if (!main || !thumbnail) return;
        main.src = link.href;
        main.alt = thumbnail.alt;
        main.title = thumbnail.title;
    });

    // The star rating links to the reviews tab: show it.
    document.addEventListener('click', (event) => {
        if (!event.target.closest('a.average-rating')) return;
        const tab = document.querySelector('[data-bs-target="#reviews"]');
        if (tab) {
            event.preventDefault();
            bootstrap.Tab.getOrCreateInstance(tab).show();
            tab.scrollIntoView({behavior: 'smooth', block: 'start'});
        }
    });

    // Variants: radio list or select fields.
    container.addEventListener('change', (event) => {
        const form = document.getElementById('product-form');
        if (!form) return;
        if (event.target.matches('input.variant')) {
            const formData = new FormData(form);
            formData.set('variant_id', event.target.value);
            loadVariant(container.querySelector('.variants').dataset.url, formData);
        } else if (event.target.matches('select.property')) {
            loadVariant(form.dataset.url, new FormData(form));
        } else if (event.target.matches('select.cp-property')) {
            updateConfigurablePrice(container, form);
        }
    });

    // A changed field loses its error; the server checks it again when the product is added.
    container.addEventListener('input', (event) => {
        if (event.target.matches('.is-invalid')) showError(event.target, null);
    });
    container.addEventListener('submit', (event) => {
        const form = event.target;
        const configurable = form.querySelector('.property-control');
        if (!configurable || event.submitter?.value !== 'add-to-cart' || 'native' in form.dataset) return;
        event.preventDefault();
        addToCart(form, event.submitter);
    });
});
