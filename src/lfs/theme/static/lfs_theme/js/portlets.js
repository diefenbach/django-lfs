// Price slider in the filter portlet: two range inputs on one track for the lowest and highest price. They move in
// whole euros between the category's lowest and highest price, keep the text fields of the form in step (and the
// other way round), and leave the request to the form, which filters on "change", i.e. when a handle is released.
const initPriceSliders = (root) => {
    root.querySelectorAll('.price-slider:not([data-ready])').forEach((slider) => {
        slider.dataset.ready = '';
        const form = slider.closest('form');
        const low = slider.querySelector('.price-slider-min');
        const high = slider.querySelector('.price-slider-max');
        const range = slider.querySelector('.price-slider-range');
        const minField = form.querySelector('input[name="min"]');
        const maxField = form.querySelector('input[name="max"]');
        // The handles move in whole euros; the exact prices are the category's real bounds.
        const exactLower = parseFloat(slider.dataset.lower);
        const exactUpper = parseFloat(slider.dataset.upper);
        const lower = Math.floor(exactLower);
        const upper = Math.ceil(exactUpper);
        // Like the server writes the fields: two decimals in the page's language, no thousands separator.
        const amount = new Intl.NumberFormat(document.documentElement.lang || undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
            useGrouping: false,
        });
        // Read an amount in the page's language: "12.50" in English, "12,50" in German. Only the language's decimal
        // separator counts as one; the other one is taken for a thousands separator and dropped.
        const decimal = amount.formatToParts(1.1).find((part) => part.type === 'decimal').value;
        const parse = (text) => parseFloat(String(text).split(decimal)
            .map((part) => part.replace(/[^\d-]/g, ''))
            .join('.'));

        [low, high].forEach((input) => {
            input.min = lower;
            input.max = upper;
            input.step = 1;
        });
        // From the attributes: the inputs clipped their values to the default range 0–100 before min and max were set.
        low.value = Math.floor(parseFloat(low.getAttribute('value')));
        high.value = Math.ceil(parseFloat(high.getAttribute('value')));

        const paint = () => {
            const span = upper - lower;
            range.style.left = `${((low.value - lower) / span) * 100}%`;
            range.style.right = `${((upper - high.value) / span) * 100}%`;
        };

        // A handle cannot pass the other one.
        // A handle at its end stands for the real bound (276,94, not the rounded 277,00), so the full range is
        // not taken for a filter.
        low.addEventListener('input', () => {
            low.value = Math.min(low.value, high.value);
            minField.value = amount.format(Number(low.value) <= lower ? exactLower : low.value);
            paint();
        });
        high.addEventListener('input', () => {
            high.value = Math.max(high.value, low.value);
            maxField.value = amount.format(Number(high.value) >= upper ? exactUpper : high.value);
            paint();
        });
        // The whole range is no filter: instead of storing it, reset a price filter that is set (or do nothing).
        form.addEventListener('htmx:confirm', (event) => {
            if (parse(minField.value) > exactLower || parse(maxField.value) < exactUpper) return;
            event.preventDefault();
            if (form.closest('.price-filter')?.querySelector('.filter-title a')) {
                htmx.ajax('GET', form.dataset.resetUrl, {target: '.cpd', select: '.cpd', swap: 'outerHTML'});
            }
        });
        [minField, maxField].forEach((field) => field.addEventListener('change', () => {
            low.value = Math.floor(parse(minField.value));
            high.value = Math.ceil(parse(maxField.value));
            paint();
        }));
        paint();
    });
};

// htmx:load fires for the page and for every swapped-in part, but only after htmx's settle delay, so the new filter
// portlet would show its slider hidden for a moment; htmx:oobAfterSwap comes right after the portlet is swapped in.
document.addEventListener('htmx:load', (event) => initPriceSliders(event.target));
document.addEventListener('htmx:oobAfterSwap', (event) => initPriceSliders(event.target));
document.addEventListener('DOMContentLoaded', () => initPriceSliders(document));

// Below xl the filters are folded behind a button (Bootstrap collapse). Every filter request swaps the portlet in
// again, closed as the server renders it; open it again when the visitor had it open, without the slide animation.
// htmx sets the new classes of elements with an id only when it settles, so this waits for afterSettle.
let filterOpen = false;
document.addEventListener('shown.bs.collapse', (event) => {
    if (event.target.id === 'filter-body') filterOpen = true;
});
document.addEventListener('hidden.bs.collapse', (event) => {
    if (event.target.id === 'filter-body') filterOpen = false;
});
document.addEventListener('htmx:afterSettle', () => {
    const body = document.getElementById('filter-body');
    if (!filterOpen || !body) return;
    body.classList.add('show');
    document.querySelector('[data-bs-target="#filter-body"]').setAttribute('aria-expanded', 'true');
});


// Options of a filter. LFS lists them in the order of the property's option positions, those without products last
// (lfs.catalog.utils.get_product_filters), so heights read 0,8 · 1,0 · 1,25 · 1,5 · 0,6 · 2,5. When every option of
// a filter is a number (with an optional unit, "3,00 m"), sort them by number, those without products still last.
// Then show the first five and fold the rest behind a button; checked options stay visible. Which filters the
// visitor unfolded is kept here, as every filter request swaps the portlet in again.
const VISIBLE_OPTIONS = 5;
const unfoldedFilters = new Set();
const NUMBER_OPTION = /^\s*(\d+(?:[.,]\d+)?)\s*[^\d\s]*\s*$/;

const sortNumericOptions = (item) => {
    const options = [...item.querySelectorAll(':scope > .filter-option')];
    const numbers = options.map((option) => NUMBER_OPTION.exec(option.dataset.name || ''));
    if (options.length < 2 || numbers.some((match) => !match)) return;
    const value = (index) => parseFloat(numbers[index][1].replace(',', '.'));
    const empty = (option) => option.querySelector('input:disabled') ? 1 : 0;
    options
        .map((option, index) => ({option, index}))
        .sort((a, b) => empty(a.option) - empty(b.option) || value(a.index) - value(b.index))
        .forEach(({option}) => item.appendChild(option));
};

const foldOptions = (item, body) => {
    const key = item.dataset.filterOptions;
    const extra = [...item.querySelectorAll(':scope > .filter-option')]
        .slice(VISIBLE_OPTIONS)
        .filter((option) => !option.querySelector('input:checked'));
    // Folding a single option would save no room: the button takes its line.
    if (extra.length < 2) return;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'filter-more';
    const paint = () => {
        const unfolded = unfoldedFilters.has(key);
        extra.forEach((option) => { option.hidden = !unfolded; });
        button.textContent = unfolded ? body.dataset.lessLabel : body.dataset.moreLabel.replace('{n}', extra.length);
        button.setAttribute('aria-expanded', String(unfolded));
    };
    button.addEventListener('click', () => {
        if (unfoldedFilters.has(key)) unfoldedFilters.delete(key); else unfoldedFilters.add(key);
        paint();
    });
    item.appendChild(button);
    paint();
};

// The button at the bottom of the folded-open filter and the count beside the description (or the heading) name the
// number of products the list holds now; the count hides while the list is empty.
const paintShowProducts = () => {
    const list = document.querySelector('.cpd[data-total-text]');
    const total = list?.dataset.totalText;
    const button = document.querySelector('#filter-body .filter-show-products button');
    if (button && total) button.textContent = button.dataset.label.replace('{total}', total);
    const count = document.querySelector('.lfs-list-total');
    if (count && total) {
        count.textContent = total;
        count.hidden = !list.querySelector('[data-product-id]');
    }
};

// Marked per filter, not on #filter-body: htmx gives a swapped element with an id the old one's attributes until it
// settles, so a mark there would survive the swap.
const initFilterOptions = (root) => {
    root.querySelectorAll('[data-filter-options]:not([data-ready])').forEach((item) => {
        item.dataset.ready = '';
        sortNumericOptions(item);
        foldOptions(item, item.closest('#filter-body'));
    });
    paintShowProducts();
};

document.addEventListener('DOMContentLoaded', () => initFilterOptions(document));
document.addEventListener('htmx:oobAfterSwap', (event) => initFilterOptions(event.target));
document.addEventListener('htmx:afterSettle', paintShowProducts);

// "Show N products": fold the filter, then go to the list once the fold has ended, so the products do not move up
// under the scroll.
document.addEventListener('click', (event) => {
    if (!event.target.closest('#filter-body .filter-show-products button')) return;
    const body = document.getElementById('filter-body');
    body.addEventListener('hidden.bs.collapse', () => {
        document.querySelector('.cpd')?.scrollIntoView({behavior: 'smooth', block: 'start'});
    }, {once: true});
    bootstrap.Collapse.getOrCreateInstance(body, {toggle: false}).hide();
});
