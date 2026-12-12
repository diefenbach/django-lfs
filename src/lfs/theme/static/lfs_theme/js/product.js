// Product page: image gallery, variant selection, the price of configurable products, and adding them to the cart
// with the server's errors shown at their fields, and the back-in-stock form of a product that is not deliverable.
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

const nextVariantSignal = abortPrevious();

/**
 * Post the product form to ``url`` and replace the product with the variant the server returns; only the answer to the
 * last choice counts. If it fails, the variant fields show the variant on the page again.
 */
const loadVariant = async (url, formData) => {
    try {
        // The new content replaces the focused radio; put the focus back, so arrow keys keep moving through the list.
        const hadFocus = document.activeElement?.matches('#product-inline input.variant');
        const response = await fetch(url, {method: 'POST', body: formData, signal: nextVariantSignal()});
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        document.getElementById('product-inline').innerHTML = data.product;
        if (hadFocus) document.querySelector('#product-inline input.variant:checked')?.focus({preventScroll: true});
        showVariant(data.message);
        document.body.dispatchEvent(new CustomEvent('product-updated'));
    } catch (error) {
        if (error.name === 'AbortError') return;
        document.querySelectorAll('#product-inline input.variant').forEach((input) => { input.checked = input.defaultChecked; });
        document.querySelectorAll('#product-inline select.property option').forEach((option) => { option.selected = option.defaultSelected; });
        showRequestFailed(error);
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
        showRequestFailed(error);
    }
};

/** Show ``message`` in the back-in-stock answer, after a green check (success) or a red exclamation mark (error). */
const showBackInStockAnswer = (answer, message, ok) => {
    const icon = document.createElement('i');
    icon.className = `bi ${ok ? 'bi-check-circle-fill' : 'bi-exclamation-circle-fill'}`;
    icon.setAttribute('aria-hidden', 'true');
    const text = document.createElement('span');
    text.textContent = message;
    answer.replaceChildren(icon, text);
    answer.classList.toggle('is-error', !ok);
    answer.hidden = false;
};

/**
 * Send the back-in-stock form (lfs/catalog/back_in_stock/form.html) with fetch: only its own fields and the CSRF
 * token, not the product form around it. On success the server's answer replaces the whole form; on an error the
 * answer shows below the field and the form stays for a retry.
 */
const subscribeBackInStock = async (form, box) => {
    const input = box.querySelector('input[name="back_in_stock_email"]');
    const answer = box.querySelector('.back-in-stock-answer');
    const button = box.querySelector('.back-in-stock-submit');
    // Still sending: a second Enter (or click) sends nothing.
    if (button.disabled || !input.reportValidity()) return;
    const body = new FormData();
    body.append('csrfmiddlewaretoken', form.querySelector('[name="csrfmiddlewaretoken"]').value);
    box.querySelectorAll('input[name]').forEach((field) => body.append(field.name, field.value));
    button.disabled = true;
    try {
        const response = await fetch(box.dataset.url, {method: 'POST', body, headers: {Accept: 'application/json'}});
        const data = await response.json();
        showBackInStockAnswer(answer, data.message, data.ok);
        // Done: only the answer stays; label, field and privacy link are past.
        if (data.ok) box.replaceChildren(answer);
    } catch (error) {
        console.error('Subscribing to the back-in-stock notification failed:', error);
        showBackInStockAnswer(answer, box.dataset.errorMessage, false);
    } finally {
        button.disabled = false;
    }
};

/** Line the variant list up as a table when its columns fit into the box; otherwise its rows' values wrap. */
const fitVariantList = () => {
    const list = document.querySelector('#product-inline .variant-list');
    if (!list) return;
    list.classList.add('as-table');
    if (list.scrollWidth > list.clientWidth) list.classList.remove('as-table');
};

/**
 * The bar at the bottom of phones (#buy-bar): shown while the buy box's cart button is out of view, with the current
 * price; its button clicks the real one, so quantity, accessories and required fields count as in the box. CSS
 * hides the bar from 768 px up.
 */
const setUpBuyBar = (container) => {
    const bar = document.getElementById('buy-bar');
    if (!bar) return;
    let observer = null;

    const show = (visible) => {
        bar.hidden = !visible;
        document.body.classList.toggle('buy-bar-shown', visible);
        if (!visible) return;
        // Kept calm: the price, and below it the base price, which must stand next to every price.
        const text = (selector) => container.querySelector(selector)?.textContent.replace(/\s+/g, ' ').trim();
        const sale = text('.for-sale-price-value');
        const target = bar.querySelector('.buy-bar-price');
        const price = document.createElement('strong');
        price.textContent = sale ? `${sale}*` : text('.standard-price-value') ?? '';
        target.replaceChildren(price);
        const base = text('.product-price .base-price');
        if (base) {
            const small = document.createElement('small');
            small.textContent = base;
            target.append(small);
        }
        bar.querySelector('.buy-bar-bulk').hidden = !container.querySelector('.bulk-prices');
        document.body.style.setProperty('--buy-bar-height', `${bar.offsetHeight}px`);
    };

    const watch = () => {
        observer?.disconnect();
        const button = container.querySelector('.buy-row .button-cart');
        if (!button) {
            show(false);
            return;
        }
        observer = new IntersectionObserver(([entry]) => show(!entry.isIntersecting));
        observer.observe(button);
    };

    bar.querySelector('.buy-bar-button').addEventListener('click', () => {
        container.querySelector('.buy-row .button-cart')?.click();
        // A field the server or the browser rejects is up in the box: bring it into view.
        setTimeout(() => container.querySelector('.is-invalid, input:invalid, select:invalid, textarea:invalid')
            ?.scrollIntoView({behavior: 'smooth', block: 'center'}), 400);
    });
    // The tag icon opens the bulk prices in the buy box and scrolls there.
    bar.querySelector('.buy-bar-bulk').addEventListener('click', () => {
        const bulk = container.querySelector('.bulk-prices');
        const steps = bulk?.querySelector('.collapse');
        if (steps) bootstrap.Collapse.getOrCreateInstance(steps, {toggle: false}).show();
        bulk?.scrollIntoView({behavior: 'smooth', block: 'center'});
    });
    document.body.addEventListener('product-updated', watch);
    watch();
};

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('product-inline');
    if (!container) return;

    setUpBuyBar(container);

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
    // Enter in the back-in-stock address field subscribes. Without this the browser would press the form's first
    // submit button, which may be the free sample's.
    container.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' || !event.target.matches('.back-in-stock input[type="email"]')) return;
        event.preventDefault();
        subscribeBackInStock(event.target.form, event.target.closest('.back-in-stock'));
    });
    container.addEventListener('submit', (event) => {
        const form = event.target;
        const backInStock = event.submitter?.closest('.back-in-stock');
        if (backInStock) {
            event.preventDefault();
            subscribeBackInStock(form, backInStock);
            return;
        }
        const configurable = form.querySelector('.property-control');
        if (!configurable || event.submitter?.value !== 'add-to-cart' || 'native' in form.dataset) return;
        event.preventDefault();
        addToCart(form, event.submitter);
    });
});
