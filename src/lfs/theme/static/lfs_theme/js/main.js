// Shared by all pages: CSRF token, cart badge, live search, navigation, footer links.

/** Return Django's CSRF token from its cookie, for POST requests sent with fetch. */
const getCsrfToken = () => {
    const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : null;
};

/**
 * POST ``body`` (FormData or URLSearchParams) to ``url`` with the CSRF token and return the parsed JSON. Throws on an
 * error answer of the server; ``signal`` (optional, see abortPrevious) aborts the request.
 */
const postJson = async (url, body, signal) => {
    const response = await fetch(url, {
        method: 'POST',
        headers: {'X-CSRFToken': getCsrfToken(), 'X-Requested-With': 'XMLHttpRequest'},
        body,
        signal,
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
};

/**
 * Return a function that aborts the request started with its previous signal and gives the signal for the next one,
 * so that a late answer to an earlier change cannot replace the answer to the last one. An aborted fetch throws an
 * AbortError, which is no failure.
 */
const abortPrevious = () => {
    let controller = null;
    return () => {
        controller?.abort();
        controller = new AbortController();
        return controller.signal;
    };
};

/** Return the theme's icon ``name`` with the extra CSS classes ``css``, as the template tag ``icon`` draws it. */
const createIcon = (name, css = '') => {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', `icon icon-${name} ${css}`.trim());
    svg.setAttribute('aria-hidden', 'true');
    svg.append(document.createElementNS('http://www.w3.org/2000/svg', 'use'));
    setIcon(svg, name);
    return svg;
};

/** Let ``svg`` show the theme's icon ``name``. */
const setIcon = (svg, name) => svg.querySelector('use').setAttribute('href', `${document.body.dataset.icons}#${name}`);

/** Show ``count`` in the cart badges of the header, or hide them when the cart is empty. */
const updateCartBadge = (count) => {
    document.querySelectorAll('.cart-items-count').forEach((badge) => {
        badge.textContent = count;
        badge.hidden = !(Number(count) > 0);
    });
};

/** How long a message stays, in milliseconds, before it fades out. */
const MESSAGE_DELAY = 5000;

/** Close ``message`` after MESSAGE_DELAY; the time starts again when the mouse or the keyboard focus leaves it. */
const closeMessageLater = (message) => {
    let timeout = null;
    const stop = () => clearTimeout(timeout);
    const start = () => {
        stop();
        if (message.matches(':hover, :focus-within')) return;
        timeout = setTimeout(() => bootstrap.Alert.getOrCreateInstance(message).close(), MESSAGE_DELAY);
    };
    message.addEventListener('mouseenter', stop);
    message.addEventListener('focusin', stop);
    message.addEventListener('mouseleave', start);
    // focusout fires before the focus moves on; wait until it has, so :focus-within is up to date.
    message.addEventListener('focusout', () => setTimeout(start));
    start();
};

/** The Django messages (see base.html) close by themselves. */
const initMessages = () => document.querySelectorAll('.shop-message').forEach(closeMessageLater);

/**
 * Tell the visitor that a request failed (an error answer of the server, or none at all), with the translated text of
 * data-request-error on <body> (see base.html), in the top right corner, where it is seen wherever the page is
 * scrolled to. Logs ``error``. A shop's own base.html without the attribute shows nothing, as before.
 */
const showRequestFailed = (error) => {
    console.error('Request failed:', error);
    const text = document.body.dataset.requestError;
    if (!text) return;
    const message = document.createElement('div');
    message.className = 'shop-message alert alert-danger fade show position-fixed top-0 end-0 m-3';
    message.style.zIndex = '1090';
    message.setAttribute('role', 'alert');
    message.textContent = text;
    document.body.append(message);
    closeMessageLater(message);
};

/** Live search: show matching products below the search field while typing. */
const initLiveSearch = () => {
    const input = document.getElementById('search-input');
    const result = document.getElementById('livesearch-result');
    if (!input || !result) return;

    const hide = () => { result.hidden = true; };
    let timeout = null;
    const nextSignal = abortPrevious();

    input.addEventListener('blur', () => window.setTimeout(hide, 200));
    input.addEventListener('keyup', (event) => {
        clearTimeout(timeout);
        if (event.key === 'Escape') {
            hide();
            return;
        }
        timeout = setTimeout(async () => {
            try {
                const response = await fetch(`${input.dataset.url}?q=${encodeURIComponent(input.value)}`, {signal: nextSignal()});
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const data = await response.json();
                if (data.state === 'success') {
                    result.innerHTML = data.products;
                    result.hidden = false;
                } else {
                    result.innerHTML = '';
                    hide();
                }
            } catch (error) {
                if (error.name === 'AbortError') return;
                hide();
                showRequestFailed(error);
            }
        }, 400);
    });
};

/** Desktop dropdowns (hover, or first tap on touch devices) and the sliding mobile menu. */
const initNavigation = () => {
    const dropdowns = document.querySelectorAll('.desktop-dropdown');
    const container = document.querySelector('.desktop-dropdown-container');
    const hideAll = () => dropdowns.forEach((menu) => menu.classList.remove('desktop-dropdown-active'));
    const show = (id) => {
        hideAll();
        document.getElementById(id)?.classList.add('desktop-dropdown-active');
    };
    const isTouch = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
    let hideTimeout = null;

    document.querySelectorAll('.desktop-nav-item[data-dropdown]').forEach((item) => {
        if (isTouch) {
            // First tap opens the dropdown, a second tap follows the link.
            item.addEventListener('click', (event) => {
                if (!item.classList.contains('is-open')) {
                    event.preventDefault();
                    document.querySelectorAll('.desktop-nav-item.is-open').forEach((open) => open.classList.remove('is-open'));
                    item.classList.add('is-open');
                    show(item.dataset.dropdown);
                }
            });
        } else {
            item.addEventListener('mouseenter', () => {
                clearTimeout(hideTimeout);
                show(item.dataset.dropdown);
            });
            item.addEventListener('mouseleave', () => {
                hideTimeout = setTimeout(() => {
                    if (!container?.matches(':hover')) hideAll();
                }, 100);
            });
        }
    });
    container?.addEventListener('mouseenter', () => clearTimeout(hideTimeout));
    container?.addEventListener('mouseleave', hideAll);
    document.addEventListener('click', (event) => {
        if (!event.target.closest('.desktop-nav, .desktop-dropdown-container')) hideAll();
    });

};

// Mobile category menu: a drawer from the left that shows one level at a time. It opens at the level of the
// current category, closes on the backdrop, the close buttons, and Escape, keeps the focus inside the level shown,
// and returns it to the menu button when closed.
const initMobileMenu = () => {
    const toggle = document.querySelector('.mobile-nav-toggle-btn');
    const drawer = document.getElementById('mobile-nav');
    const backdrop = document.querySelector('.mobile-nav-backdrop');
    if (!toggle || !drawer) return;

    // The levels come from data-src on first use (see top_nav in lfs_theme_tags.py).
    let loading = null;
    const load = () => {
        loading ??= fetch(drawer.dataset.src)
            .then((response) => {
                if (!response.ok) throw new Error(`Mobile menu: ${response.status} ${response.url}`);
                return response.text();
            })
            .then((html) => {
                drawer.innerHTML = html;
                markCurrent();
            })
            .catch((error) => {
                loading = null; // try again on the next tap
                throw error;
            });
        return loading;
    };
    // Mark the current category and its parents, so the menu opens at the visitor's level.
    const markCurrent = () => {
        const link = drawer.querySelector(`a[href="${CSS.escape(drawer.dataset.current || '')}"]`);
        if (!link) return;
        link.setAttribute('aria-current', 'page');
        for (let item = link.closest('li'); item; item = item.parentElement.closest('li')) {
            item.classList.add('is-current');
        }
    };

    const isOpen = () => document.body.classList.contains('mobile-nav-is-toggled');
    // The level shown: the deepest open sub menu, or the top level.
    const level = () => [...drawer.querySelectorAll('.mobile-nav-expand.open > .mobile-nav-sub-menu')].pop()
        || drawer.querySelector(':scope > .mobile-nav-items');
    const focusables = () => [...level().querySelectorAll(':scope > li > a, :scope > li > button')];
    const focusLevel = () => focusables()[0]?.focus({preventScroll: true});

    const open = async () => {
        await load();
        // Jump straight to the current category's level; only the drawer itself slides in.
        drawer.classList.add('no-transition');
        drawer.querySelectorAll('.mobile-nav-expand').forEach((item) => {
            item.classList.toggle('open', item.classList.contains('is-current'));
        });
        drawer.offsetWidth; // apply the levels' positions before transitions come back
        drawer.classList.remove('no-transition');
        document.body.classList.add('mobile-nav-is-toggled');
        toggle.setAttribute('aria-expanded', 'true');
        focusLevel();
    };
    const close = () => {
        document.body.classList.remove('mobile-nav-is-toggled');
        toggle.setAttribute('aria-expanded', 'false');
        toggle.focus({preventScroll: true});
    };

    // Start loading as soon as the visitor reaches for the button, so the menu is there when the tap ends.
    toggle.addEventListener('pointerdown', () => load().catch(() => {}), {once: true});
    toggle.addEventListener('click', () => {
        if (isOpen()) close();
        else open().catch((error) => console.error(error));
    });
    backdrop?.addEventListener('click', close);
    drawer.addEventListener('click', (event) => {
        const button = event.target.closest('button');
        if (!button) return;
        const item = button.closest('.mobile-nav-expand');
        if (button.classList.contains('mobile-nav-close')) {
            close();
        } else if (button.classList.contains('mobile-nav-sub-menu-link')) {
            item.classList.add('open');
            focusLevel();
        } else if (button.classList.contains('mobile-nav-back-link')) {
            item.classList.remove('open');
            item.querySelector(':scope > .mobile-nav-sub-menu-link').focus({preventScroll: true});
        }
    });

    document.addEventListener('keydown', (event) => {
        if (!isOpen()) return;
        if (event.key === 'Escape') {
            close();
        } else if (event.key === 'Tab') {
            const items = focusables();
            const first = items[0];
            const last = items[items.length - 1];
            if (!level().contains(document.activeElement)) {
                event.preventDefault();
                first?.focus({preventScroll: true});
            } else if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus({preventScroll: true});
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus({preventScroll: true});
            }
        }
    });
};

// The header bands of the product cards (name, stars) are as high as their content; the bands of one visual row
// get the height of the highest, so they line up without reserving room for a second line or for stars nobody has.
// Runs again when the width changes, the filter swaps the list, or more products are appended.
const alignCardHeaders = () => {
    const headers = [...document.querySelectorAll('.cpd .product-header')];
    headers.forEach((header) => { header.style.minHeight = ''; });
    const rows = new Map();
    headers.forEach((header) => {
        const top = Math.round(header.closest('.product').getBoundingClientRect().top + window.scrollY);
        if (!rows.has(top)) rows.set(top, []);
        rows.get(top).push(header);
    });
    rows.forEach((row) => {
        if (row.length < 2) return;
        const highest = Math.max(...row.map((header) => header.offsetHeight));
        row.forEach((header) => { header.style.minHeight = `${highest}px`; });
    });
};

const initCardHeaders = () => {
    let scheduled = false;
    const schedule = () => {
        if (scheduled) return;
        scheduled = true;
        requestAnimationFrame(() => {
            scheduled = false;
            alignCardHeaders();
        });
    };
    schedule();
    window.addEventListener('resize', schedule);
    window.addEventListener('load', schedule);
    document.fonts?.ready.then(schedule);
    // The filter swaps the list, "load more" appends products: both add .product elements.
    new MutationObserver((mutations) => {
        const addsCards = (node) => node.nodeType === 1 && (node.matches('.product') || node.querySelector('.product'));
        if (mutations.some((mutation) => [...mutation.addedNodes].some(addsCards))) schedule();
    }).observe(document.body, {childList: true, subtree: true});
};

// The price slider and the filter collapse live in portlets.js.

document.addEventListener('DOMContentLoaded', () => {
    initLiveSearch();
    initNavigation();
    initMobileMenu();
    initCardHeaders();

    initMessages();

    // External links in the footer open in a new tab.
    document.querySelectorAll('#footer a[href^="https://"]').forEach((link) => {
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
    });

    // The chat icon in the phone's header opens lfs-support-chat through its own button, hidden there.
    document.querySelector('.chat-link')?.addEventListener('click', () => {
        document.querySelector('#lfs-support-chat .lsc-toggle')?.click();
    });

    // "Cookie settings" link, shown when the shop asks for consent (lfs.cookie_consent).
    document.querySelector('.cookie-settings-link')?.addEventListener('click', (event) => {
        event.preventDefault();
        window.showCookieSettings?.();
    });

    // The stars in the product's buy box open the reviews tab and scroll to it; the plain #reviews link led to a
    // hidden tab pane. Delegated, as choosing a variant replaces the buy box.
    document.addEventListener('click', (event) => {
        const link = event.target.closest('.average-rating[href="#reviews"]');
        const tab = document.getElementById('reviews-tab');
        if (!link || !tab || !window.bootstrap) return;
        event.preventDefault();
        window.bootstrap.Tab.getOrCreateInstance(tab).show();
        tab.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    // Choosing a sorting reloads the list: a spinner in the field and the dimmed products show that it is working.
    document.addEventListener('change', (event) => {
        const select = event.target.closest('.sorting select');
        if (!select) return;
        const spinner = select.form.querySelector('.sorting-spinner');
        if (spinner) spinner.hidden = false;
        document.querySelector('[data-product-list]')?.classList.add('is-sorting');
        select.form.submit();
    });

    // Back from the sorted page the browser may show this page from its cache, still spinning.
    window.addEventListener('pageshow', () => {
        document.querySelectorAll('.sorting-spinner').forEach((spinner) => { spinner.hidden = true; });
        document.querySelector('[data-product-list].is-sorting')?.classList.remove('is-sorting');
    });

    // Below the desktop menu the header moves away while scrolling down and comes back when scrolling up (see
    // _header.scss). It stays while the menu is open or something in it has the focus (typing a search).
    const header = document.getElementById('header');
    const narrow = window.matchMedia('(max-width: 991.98px)');
    if (header) {
        let lastY = window.scrollY;
        let ticking = false;
        const setHeight = () => header.style.setProperty('--header-height', `${header.offsetHeight}px`);
        const update = () => {
            ticking = false;
            const y = window.scrollY;
            const busy = document.body.classList.contains('mobile-nav-is-toggled') || header.contains(document.activeElement);
            if (!narrow.matches || busy || y <= header.offsetHeight) {
                header.classList.remove('header-hidden');
            } else if (y > lastY + 4) {
                header.classList.add('header-hidden');
            } else if (y < lastY - 4) {
                header.classList.remove('header-hidden');
            }
            if (Math.abs(y - lastY) > 4) lastY = y;
        };
        setHeight();
        window.addEventListener('resize', setHeight);
        window.addEventListener('scroll', () => {
            if (!ticking) {
                ticking = true;
                window.requestAnimationFrame(update);
            }
        }, { passive: true });
    }

    // Breadcrumbs on phones: one line to swipe; fade out the edge on the side where the trail goes on.
    const trail = document.querySelector('#breadcrumbs ul.breadcrumbs');
    if (trail) {
        const markCut = () => {
            const max = trail.scrollWidth - trail.clientWidth;
            trail.classList.toggle('is-cut-start', trail.scrollLeft > 1);
            trail.classList.toggle('is-cut-end', max > 1 && trail.scrollLeft < max - 1);
        };
        markCut();
        trail.addEventListener('scroll', markCut, { passive: true });
        window.addEventListener('resize', markCut);
    }
});
