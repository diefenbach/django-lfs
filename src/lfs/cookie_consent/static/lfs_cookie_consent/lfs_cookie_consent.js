// One instance per page, also when a shop's base.html loads this script next to the default theme's: a second
// instance would bind every button twice and fire lfs:consent-changed twice. The block keeps the class out of the
// global scope, where a second load would fail on declaring it again.
if (!window.showCookieSettings) {
    class DjangoCookieManager {
        #cookieName = 'cookie-consent';
        #consent = null;
        #toggleListenersAdded = false;
        // The element that had the focus when the dialog opened (banner button, footer link), to return it there.
        #opener = null;

        /**
         * Initialize the cookie manager: load consent, show banner or publish consent, and setup events.
         */
        init() {
            this.#loadConsent();
            if (!this.#consent) {
                this.#showBanner();
            } else {
                this.#publishConsent();
            }
            this.#setupEvents();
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

            if (this.#consent) {
                this.#setToggle(analyticsToggle, this.#consent.analytics);
                this.#setToggle(advertisingToggle, this.#consent.advertising);
            }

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
         * Accept every category the shop offers, save and notify listeners, hide banner. The offered categories come
         * from the list the banner's template tag renders (#lcc-categories), whatever the shop's banner and dialog
         * show; without it, from the switches of the dialog. A category nothing in the shop needs stays false.
         */
        #acceptAll() {
            const list = document.querySelector('#lcc-categories');
            const offered = list
                ? JSON.parse(list.textContent)
                : ['analytics', 'advertising'].filter((category) => document.querySelector(`#lcc-${category}-toggle`));
            this.#consent = {
                necessary: true,
                analytics: offered.includes('analytics'),
                advertising: offered.includes('advertising'),
                timestamp: Date.now()
            };
            this.#saveConsent();
            this.#publishConsent();
            this.#hideBanner();
        }

        /**
         * Decline all non-necessary cookies (analytics, advertising), save and notify listeners, hide banner.
         */
        #declineAll() {
            this.#consent = {
                necessary: true,
                analytics: false,
                advertising: false,
                timestamp: Date.now()
            };
            this.#saveConsent();
            this.#publishConsent();
            this.#hideBanner();
        }

        /**
         * Save the current settings from the modal, notify listeners, hide banner and modal.
         */
        #saveSettings() {
            const analyticsToggle = document.querySelector('#lcc-analytics-toggle');
            const advertisingToggle = document.querySelector('#lcc-advertising-toggle');
            const analyticsActive = analyticsToggle?.classList.contains('lcc-active') ?? false;
            const advertisingActive = advertisingToggle?.classList.contains('lcc-active') ?? false;

            this.#consent = {
                necessary: true,
                analytics: analyticsActive,
                advertising: advertisingActive,
                timestamp: Date.now()
            };

            this.#saveConsent();
            this.#publishConsent();

            this.#hideBanner();
            this.#hideModal();
        }

        /**
         * Notify integrations (e.g. lfs_gtm) via a DOM event. detail mirrors the stored consent object.
         */
        #publishConsent() {
            if (!this.#consent) return;
            document.dispatchEvent(new CustomEvent('lfs:consent-changed', {
                bubbles: true,
                detail: {
                    necessary: this.#consent.necessary,
                    analytics: this.#consent.analytics,
                    advertising: this.#consent.advertising,
                    timestamp: this.#consent.timestamp
                }
            }));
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
            } catch (error) {}
        }

        /**
         * Load the consent object from the cookie, if present.
         */
        #loadConsent() {
            try {
                const cookies = document.cookie.split(';');
                for (const cookie of cookies) {
                    const [name, value] = cookie.trim().split('=');
                    if (name === this.#cookieName && value) {
                        this.#consent = JSON.parse(value);
                        return;
                    }
                }
            } catch (error) {}
        }
    }

    const cookieManager = new DjangoCookieManager();

    // Initialize when DOM is ready
    document.addEventListener('DOMContentLoaded', () => cookieManager.init());

    // Global functions for external use
    window.showCookieSettings = () => cookieManager.showModal();
}
