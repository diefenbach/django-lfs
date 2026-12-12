// Product lists (category, manufacturer and search pages) that load their pages one after another instead of
// showing page numbers.
//
// The server renders a list ([data-product-list]) with its products ([data-list-page]) and at its end a link to the
// next page (load_more.html). The link is a real link, so crawlers and visitors without JavaScript page through it.
// Here a click on it fetches that page and appends its products; it also loads by itself, twice, when the end of the
// list comes near, after that only on a click, so the footer stays reachable.
//
// Lists with data-follow-address (categories, manufacturers) keep the address at the page whose products are in view
// (history.replaceState). Opened at such an address (?start=N), the server renders the pages up to N and the list
// scrolls to the first product of page N (data-scroll-to-page), so a reload or a shared link lands there. Back from a
// product scrolls to that product. The search keeps its address: a reload starts at the top.
(() => {
    const HEADER = 'X-LFS-Product-List';
    const STORE = 'lfs-product-list';
    const PARAM = 'start';
    const AUTO_LOADS = 2;
    const MARGIN = '0px 0px 400px 0px';

    let list = null;
    let observer = null;
    let autoLoads = 0;
    let shownPage = null;

    const followsAddress = () => list.hasAttribute('data-follow-address');

    // The URL of the current address with the page ``page`` (page 1 without the parameter).
    const pageUrl = (page) => {
        const url = new URL(window.location.href);
        if (page > 1) url.searchParams.set(PARAM, page);
        else url.searchParams.delete(PARAM);
        return url.href;
    };

    // The list the address shows, whatever its page; scrolling back to a product needs the same list.
    const listKey = () => {
        const url = new URL(window.location.href);
        url.searchParams.delete(PARAM);
        return url.pathname + url.search;
    };

    const showPage = (page) => {
        if (!followsAddress() || page === shownPage) return;
        shownPage = page;
        history.replaceState(history.state, '', pageUrl(page));
    };

    // Fetch the next page and append its products to the list.
    const loadMore = async () => {
        const link = list.querySelector('[data-load="next"]');
        if (!link || link.classList.contains('is-loading')) return;
        const current = list;
        link.classList.add('is-loading');
        link.setAttribute('aria-busy', 'true');
        try {
            const response = await fetch(link.href, {headers: {[HEADER]: '1'}});
            if (!response.ok) throw new Error(`${response.status} ${response.statusText} for ${link.href}`);
            const html = new DOMParser().parseFromString(await response.text(), 'text/html');
            const other = html.querySelector('[data-product-list]');
            // A filter changed the list meanwhile, or the answer is no list.
            if (current !== list || !other) return;
            const end = list.querySelector('[data-load-more]');
            end.before(...other.querySelectorAll('[data-list-page]'));
            end.replaceWith(other.querySelector('[data-load-more]') || '');
            observeEnd();
        } catch (error) {
            // The link still leads to the page.
            console.error('Loading the products failed:', error);
            link.classList.remove('is-loading');
            link.removeAttribute('aria-busy');
        }
    };

    // The first loads start by themselves when the end of the list comes near.
    const observeEnd = () => {
        observer?.disconnect();
        const link = list.querySelector('[data-load="next"]');
        if (!link || autoLoads >= AUTO_LOADS || !('IntersectionObserver' in window)) return;
        observer = new IntersectionObserver((entries) => {
            if (!entries.some((entry) => entry.isIntersecting)) return;
            observer.disconnect();
            autoLoads += 1;
            loadMore();
        }, {rootMargin: MARGIN});
        observer.observe(link);
    };

    // The page of the first product whose lower edge is below the middle of the window.
    const pageInView = () => {
        const line = window.innerHeight / 2;
        const cells = list.querySelectorAll('[data-list-page]');
        for (const cell of cells) {
            if (cell.getBoundingClientRect().bottom > line) return Number(cell.dataset.listPage);
        }
        return cells.length ? Number(cells[cells.length - 1].dataset.listPage) : null;
    };

    let ticking = false;
    window.addEventListener('scroll', () => {
        if (!list || ticking || !followsAddress()) return;
        ticking = true;
        requestAnimationFrame(() => {
            ticking = false;
            if (!list.isConnected) return;
            const page = pageInView();
            if (page) showPage(page);
        });
    }, {passive: true});

    document.addEventListener('click', (event) => {
        if (!list) return;
        const link = event.target.closest('a');
        if (!link || !list.contains(link)) return;
        if (link.dataset.load === 'next') {
            event.preventDefault();
            loadMore();
            return;
        }
        // A product: the address goes to its page and back from it scrolls to it, unless it opens in another tab.
        const cell = link.closest('[data-list-page]');
        if (!cell || !followsAddress() || event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
        showPage(Number(cell.dataset.listPage));
        try {
            sessionStorage.setItem(STORE, JSON.stringify({key: listKey(), product: cell.dataset.productId}));
        } catch (error) {
            console.error('Remembering the position in the list failed:', error);
        }
    });

    // The product the visitor comes back from, if they come back to its list.
    const productComingBackFrom = () => {
        let saved = null;
        try {
            saved = JSON.parse(sessionStorage.getItem(STORE));
            sessionStorage.removeItem(STORE);
        } catch (error) {
            console.error('Reading the position in the list failed:', error);
        }
        const navigation = performance.getEntriesByType('navigation')[0];
        if (!saved || saved.key !== listKey() || navigation?.type !== 'back_forward') return null;
        return list.querySelector(`[data-product-id="${CSS.escape(String(saved.product))}"]`);
    };

    const init = (element) => {
        list = element;
        autoLoads = 0;
        shownPage = Number(list.dataset.scrollToPage) || 1;
        observeEnd();
    };

    // The browser's own scroll restoration would put back a position in a list that has another length now.
    if (document.querySelector('[data-product-list]')) history.scrollRestoration = 'manual';

    document.addEventListener('DOMContentLoaded', () => {
        const element = document.querySelector('[data-product-list]');
        if (!element) return;
        init(element);
        const product = productComingBackFrom();
        if (product) {
            product.scrollIntoView({block: 'center'});
        } else if (shownPage > 1) {
            list.querySelector(`[data-list-page="${shownPage}"]`)?.scrollIntoView({block: 'start'});
        }
    });

    // A filter swaps in a new list (htmx): it starts at its first page.
    document.addEventListener('htmx:afterSwap', () => {
        const element = document.querySelector('[data-product-list]');
        if (!element || element === list) return;
        init(element);
        shownPage = null;
        showPage(1);
    });

    // Back to a page the browser kept in memory: everything is still there.
    window.addEventListener('pageshow', (event) => {
        if (!event.persisted) return;
        try {
            sessionStorage.removeItem(STORE);
        } catch (error) {
            console.error('Forgetting the position in the list failed:', error);
        }
    });
})();
