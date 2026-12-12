// One instance per page, also when a shop's base.html loads this script next to the default theme's: a second
// instance would bind every button twice and fire lfs:consent-changed twice. The block keeps the class out of the
// global scope, where a second load would fail on declaring it again.
if (!window.showCookieSettings) {
    class DjangoCookieManager {
        #cookieName = 'cookie-consent';
        #categories = ['analytics', 'advertising'];
        // The stored choice: necessary, a boolean for each category the visitor has decided on, and timestamp. A
        // category without a key was not offered when the visitor decided (cookies of LFS 1.18.3 and older name both).
        #consent = null;
        #toggleListenersAdded = false;
        // The element that had the focus when the dialog opened (banner button, footer link), to return it there.
        #opener = null;

        /**
         * Initialize the cookie manager: load consent, publish it, show the banner when the shop offers a category
         * the visitor has not decided on, and setup events.
         */
        init() {
            this.#loadConsent();
            this.#publishConsent();
            if (!this.#consent || this.#offeredCategories().some((category) => !(category in this.#consent))) {
                this.#showBanner();
            }
            this.#setupEvents();
        }

        /**
         * The categories the shop offers: from the list the banner's template tag renders (#lcc-categories), whatever
         * the shop's banner and dialog show; without it, from the switches of the dialog.
         * @returns {string[]}
         */
        #offeredCategories() {
            const list = document.querySelector('#lcc-categories');
            if (list) return JSON.parse(list.textContent);
            return this.#categories.filter((category) => document.querySelector(`#lcc-${category}-toggle`));
        }

        /**
         * Store a decision for each offered category, save it, notify listeners and hide the banner.
         * @param {function(string): boolean} allowed - Whether the visitor allows the given category.
         */
        #decide(allowed) {
            this.#consent = {necessary: true};
            for (const category of this.#offeredCategories()) {
                this.#consent[category] = allowed(category);
            }
            this.#consent.timestamp = Date.now();
            this.#saveConsent();
            this.#publishConsent();
            this.#hideBanner();
        }

        /**
         * Set up all event listeners for banner and modal buttons and toggles. While the modal is open, Escape closes
         * it like "Cancel" and Tab cycles through the modal's controls instead of leaving it.
         */
        #setupEvents() {
            document.querySelector('#lcc-accept-all')?.addEventListener('click', () => this.#acceptAll());
            document.querySelector('#lcc-decline-all')?.addEventListener('click', () => this.#declineAll());
            document.querySelector('#lcc-show-settings')?.addEventListener('click', () => this.showModal());
            document.querySelector('#lcc-save-settings')?.addEventListener('click', () => this.#saveSettings());
            document.querySelector('#lcc-close-modal')?.addEventListener('click', () => this.#hideModal());
            document.addEventListener('keydown', (e) => {
                const modal = document.querySelector('#lcc-cookie-modal');
                if (!modal?.classList.contains('lcc-show')) return;
                if (e.key === 'Escape') {
                    this.#hideModal();
                } else if (e.key === 'Tab') {
                    this.#keepFocusIn(modal, e);
                }
            });

            // Toggle switches will be set up when modal is shown
        }

        /**
         * The controls of the modal the keyboard can reach, in tab order.
         * @param {HTMLElement} modal - The settings modal.
         * @returns {HTMLElement[]}
         */
        #focusables(modal) {
            const selector = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), ' +
                'textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
            return [...modal.querySelectorAll(selector)];
        }

        /**
         * Move the focus from the modal's last control to its first on Tab, and from the first to the last on
         * Shift+Tab, so the focus never reaches the page behind the modal.
         * @param {HTMLElement} modal - The settings modal.
         * @param {KeyboardEvent} e - The Tab keydown.
         */
        #keepFocusIn(modal, e) {
            const focusables = this.#focusables(modal);
            if (!focusables.length) return;
            const first = focusables[0];
            const last = focusables[focusables.length - 1];
            const inside = modal.contains(document.activeElement);
            if (e.shiftKey && (!inside || document.activeElement === first)) {
                e.preventDefault();
                last.focus();
            } else if (!e.shiftKey && (!inside || document.activeElement === last)) {
                e.preventDefault();
                first.focus();
            }
        }

        /**
         * Show the cookie banner.
         */
        #showBanner() {
            document.querySelector('#lcc-cookie-banner')?.classList.add('lcc-show');
        }

        /**
         * Hide the cookie banner.
         */
        #hideBanner() {
            document.querySelector('#lcc-cookie-banner')?.classList.remove('lcc-show');
        }

        /**
         * Show the cookie settings modal and update toggles based on current consent.
         */
        showModal() {
            const analyticsToggle = document.querySelector('#lcc-analytics-toggle');
            const advertisingToggle = document.querySelector('#lcc-advertising-toggle');

            // From the stored choice, so switches clicked before a "Cancel" are discarded; undecided ones are off.
            this.#setToggle(analyticsToggle, this.#consent?.analytics === true);
            this.#setToggle(advertisingToggle, this.#consent?.advertising === true);

            // Set up toggle event listeners only once
            if (!this.#toggleListenersAdded) {
                // Use event delegation on the modal container
                const modal = document.querySelector('#lcc-cookie-modal');
                modal?.addEventListener('click', (e) => {
                    if (e.target.id === 'lcc-analytics-toggle' || e.target.closest('#lcc-analytics-toggle')) {
                        const toggle = e.target.id === 'lcc-analytics-toggle' ? e.target : e.target.closest('#lcc-analytics-toggle');
                        this.#toggleSwitch(toggle);
                    } else if (e.target.id === 'lcc-advertising-toggle' || e.target.closest('#lcc-advertising-toggle')) {
                        const toggle = e.target.id === 'lcc-advertising-toggle' ? e.target : e.target.closest('#lcc-advertising-toggle');
                        this.#toggleSwitch(toggle);
                    }
                });

                this.#toggleListenersAdded = true;
            }

            const modal = document.querySelector('#lcc-cookie-modal');
            if (!modal) return;
            this.#opener = document.activeElement;
            modal.classList.add('lcc-show');
            this.#focusables(modal)[0]?.focus();
        }

        /**
         * Hide the cookie settings modal and return the focus to the element that opened it, if it can still take it.
         */
        #hideModal() {
            const modal = document.querySelector('#lcc-cookie-modal');
            if (!modal?.classList.contains('lcc-show')) return;
            modal.classList.remove('lcc-show');
            this.#opener?.focus?.();
            this.#opener = null;
        }

        /**
         * Toggle the active state of a switch (unless disabled).
         * @param {HTMLElement} toggle - The toggle element to switch.
         */
        #toggleSwitch(toggle) {
            if (!toggle || toggle.classList.contains('lcc-disabled')) return;
            this.#setToggle(toggle, !toggle.classList.contains('lcc-active'));
        }

        /**
         * Set the toggle to active or inactive: the class lcc-active for the look, aria-checked for screen readers.
         * @param {HTMLElement} toggle - The toggle element.
         * @param {boolean} active - Whether the toggle should be active.
         */
        #setToggle(toggle, active) {
            if (!toggle) return;

            toggle.classList.toggle('lcc-active', Boolean(active));
            toggle.setAttribute('aria-checked', String(Boolean(active)));
        }

        /**
         * Accept every category the shop offers. A category nothing in the shop needs gets no decision.
         */
        #acceptAll() {
            this.#decide(() => true);
        }

        /**
         * Decline every category the shop offers.
         */
        #declineAll() {
            this.#decide(() => false);
        }

        /**
         * Save the switches of the modal for the offered categories, and hide the modal.
         */
        #saveSettings() {
            this.#decide((category) =>
                document.querySelector(`#lcc-${category}-toggle`)?.classList.contains('lcc-active') ?? false);
            this.#hideModal();
        }

        /**
         * Publish the stored choice to integrations (e.g. lfs_gtm): as window.lfsConsent, for scripts that start
         * after the event, then as the DOM event lfs:consent-changed. A category without a decision reads as false.
         * window.lfsConsent stays null while the visitor has not decided.
         */
        #publishConsent() {
            if (!this.#consent) {
                window.lfsConsent = null;
                return;
            }
            const detail = {
                necessary: true,
                analytics: this.#consent.analytics === true,
                advertising: this.#consent.advertising === true,
                timestamp: this.#consent.timestamp
            };
            window.lfsConsent = Object.freeze({...detail});
            document.dispatchEvent(new CustomEvent('lfs:consent-changed', {bubbles: true, detail}));
        }

        /**
         * Save the consent object as a cookie.
         */
        #saveConsent() {
            try {
                const expires = new Date();
                expires.setTime(expires.getTime() + (365 * 24 * 60 * 60 * 1000));
                const cookieString = `${this.#cookieName}=${JSON.stringify(this.#consent)}; expires=${expires.toUTCString()}; path=/; SameSite=Lax`;
                document.cookie = cookieString;
            } catch (error) {
                console.error(`lfs_cookie_consent: could not save the cookie ${this.#cookieName}`, error);
            }
        }

        /**
         * Load the consent object from the cookie, if present. A cookie that is no such object (not JSON, or a
         * category that is not a boolean) is reported on the console and counts as no choice, so the banner asks.
         */
        #loadConsent() {
            const cookie = document.cookie.split(';').map((c) => c.trim())
                .find((c) => c.startsWith(`${this.#cookieName}=`));
            const value = cookie?.slice(this.#cookieName.length + 1);
            if (!value) return;
            try {
                const consent = JSON.parse(value);
                const valid = consent !== null && typeof consent === 'object' && !Array.isArray(consent) &&
                    this.#categories.every((category) => !(category in consent) || typeof consent[category] === 'boolean');
                if (!valid) throw new TypeError(`not a stored choice: ${value}`);
                this.#consent = consent;
            } catch (error) {
                console.error(`lfs_cookie_consent: ignoring the unreadable cookie ${this.#cookieName}`, error);
            }
        }
    }

    const cookieManager = new DjangoCookieManager();

    // Initialize when DOM is ready
    document.addEventListener('DOMContentLoaded', () => cookieManager.init());

    // Global functions for external use
    window.showCookieSettings = () => cookieManager.showModal();
}
