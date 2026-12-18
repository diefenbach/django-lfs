// Shows the modal after content swap. This approach provides a better user experience than using Bootstrap attributes 
// directly in HTML (data-bs-toggle="modal" data-bs-target="#myModal"), as it ensures the modal is initialized with its 
// final dimensions, preventing any visible resizing after display.
document.addEventListener('htmx:afterSwap', evt => {
    const targetId = evt.detail.target?.id;
    let modalEl;
    
    // Target-based modal selection
    if (targetId === "modal-body-lg") {
        modalEl = document.getElementById('lfs-modal-lg');
    } else if (targetId === "modal-body-xl") {
        modalEl = document.getElementById('lfs-modal-xl');
    }
    
    if (modalEl) {
        let modalInstance = bootstrap.Modal.getInstance(modalEl);
        if (!modalInstance) {
            modalInstance = new bootstrap.Modal(modalEl);
        }
        if (!modalEl.classList.contains('show')) {
            modalInstance.show();
        }
    }
});


// Configure HTMX to include CSRF tokens automatically
document.addEventListener('htmx:configRequest', function(evt) {
    // Only add CSRF token for non-GET requests
    if (evt.detail.verb !== 'get') {
        // Try to get CSRF token from cookie first
        const csrfCookie = document.cookie
            .split('; ')
            .find(row => row.startsWith('csrftoken='));
        
        if (csrfCookie) {
            const csrfToken = csrfCookie.split('=')[1];
            evt.detail.headers['X-CSRFToken'] = csrfToken;
        } else {
            // Fallback to getting CSRF token from form input
            const csrfInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
            if (csrfInput) {
                evt.detail.headers['X-CSRFToken'] = csrfInput.value;
            }
        }
    }
});

// The language of the management as set by Django on <html lang>, e.g. "de" or "es-mx".
function managementLanguage() {
    return (document.documentElement.lang || 'en').toLowerCase();
}

// TinyMCE language files shipped in vendor/tinymce/langs (copied by `npm run vendor:tinymce-i18n`, see package.json),
// keyed by Django language code. Other languages keep TinyMCE's English.
const TINYMCE_LANGUAGES = {
    'cs': 'cs', 'de': 'de', 'es': 'es', 'es-mx': 'es-MX', 'fr': 'fr-FR',
    'it': 'it', 'nl': 'nl', 'pl': 'pl', 'ro': 'ro', 'ru': 'ru'
};

function tinymceLanguage() {
    const language = managementLanguage();
    return TINYMCE_LANGUAGES[language] || TINYMCE_LANGUAGES[language.split('-')[0]];
}

// The date picker's locale if its file is loaded (vendor/flatpickr/l10n), otherwise its English default.
function flatpickrLocale() {
    const language = managementLanguage().split('-')[0];
    return flatpickr.l10ns[language] ? language : 'default';
}

// Every text editor of the page, also those of add-ons, in the page's colour mode (set in base.html before this
// script runs); a switch of the mode takes effect on the next load.
if (document.documentElement.getAttribute('data-bs-theme') === 'dark') {
    tinymce.overrideDefaults({skin: 'oxide-dark', content_css: 'dark'});
}

document.addEventListener('DOMContentLoaded', function() {
    // The formats of the active language (base.html), in which Django renders the fields and reads them back.
    const formats = document.documentElement.dataset;
    flatpickr(".dateinput, input[type='date']", {
        dateFormat: formats.dateFormat,
        locale: flatpickrLocale(),
        allowInput: true
    });

    flatpickr(".datetimeinput", {
        enableTime: true,
        dateFormat: formats.datetimeFormat,
        time_24hr: true,
        locale: flatpickrLocale(),
        allowInput: true
    });

    tinymce.init({...textEditorOptions(), selector: TEXT_EDITOR_FIELDS});

    // After the date pickers, which rewrite the values of their inputs.
    trackSavePills(document);
});

// The rich-text fields of the management, by their ids: they are written in a text editor (TinyMCE). The portlet
// forms have the prefix "portlet" (the text portlet's text).
const TEXT_EDITOR_FIELDS = '#id_html,#id_description,#id_short_description,#id_body,#id_short_text,#id_portlet-text';

// The options of every text editor of the management.
function textEditorOptions() {
    return {
        license_key: 'gpl',
        language: tinymceLanguage(),
        menubar: false,
        toolbar: 'undo redo bold italic blocks alignleft aligncenter alignright link image code forecolor backcolor removeformat',
        plugins: 'link image code',
        file_picker_types: 'image',
        file_picker_callback: function(callback, value, meta) {
            if (meta.filetype === 'image') {
                // Store callback for modal to use
                window.tinymceImageCallback = callback;
                
                // Show Bootstrap modal
                const modal = new bootstrap.Modal(document.getElementById('imageBrowserModal'));
                modal.show();
            }
        },
        image_advtab: true,
        image_description: true,
        image_title: true,
        setup: function(editor) {
            editor.on('init', () => { editor.lfsLoadedContent = editor.getContent(); });
            editor.on('input change undo redo', () => updateSavePill(editor.formElement));
        }
    };
}

// The text editors of a form loaded into a modal (e.g. the text portlet's): set up when the form comes in, removed
// when it is replaced (Apply with errors) or the modal closes, so the next form gets editors of its own.
function isModalBody(element) {
    return element !== null && element.matches('#modal-body-lg, #modal-body-xl');
}

function removeTextEditors(root) {
    tinymce.get().filter((editor) => root.contains(editor.getElement())).forEach((editor) => editor.remove());
}

document.addEventListener('htmx:beforeSwap', (event) => {
    if (isModalBody(event.detail.target)) removeTextEditors(event.detail.target);
});
document.addEventListener('htmx:afterSwap', (event) => {
    const body = event.detail.target;
    if (!isModalBody(body)) return;
    for (const field of body.querySelectorAll(TEXT_EDITOR_FIELDS)) {
        tinymce.init({...textEditorOptions(), target: field});
    }
});
document.addEventListener('hidden.bs.modal', (event) => removeTextEditors(event.target));

// Bootstrap ignores hide() while a modal still fades in, so Cancel (or a submit that closes it) pressed right after
// it opened left the modal open for good. Such a close is done once the modal has opened.
const openingModals = new WeakSet();
document.addEventListener('show.bs.modal', (event) => openingModals.add(event.target));
document.addEventListener('shown.bs.modal', (event) => openingModals.delete(event.target));
document.addEventListener('click', (event) => {
    const modal = event.target.closest('[data-bs-dismiss="modal"]')?.closest('.modal');
    if (!modal || !openingModals.has(modal)) return;
    modal.addEventListener('shown.bs.modal', () => bootstrap.Modal.getInstance(modal)?.hide(), {once: true});
});

// The dialogs of a text editor (link, source code) lie outside a modal; its focus trap would take the focus back from
// their inputs. Registered before any modal opens, this listener comes first.
document.addEventListener('focusin', (event) => {
    if (event.target.closest('.tox-tinymce-aux, .tox-dialog')) event.stopImmediatePropagation();
});

// The save pill (manage/snippets/save_pill.html) shows only while its form differs from the values it was loaded
// with, or from the start when the page shows the form with errors; leaving the page then asks first, except by saving
// or by Cancel, which loads the page again. A text editor compares with the content it was set up with, because its
// textarea is only written on submit. Hidden fields are no input of the manager (the sidebar search keeps its text in
// one) and do not count.
const loadedFormStates = new WeakMap();
let leavingForm = null;

function formState(form) {
    const hidden = new Set([...form.querySelectorAll('input[type="hidden"]')].map((input) => input.name));
    return JSON.stringify([...new FormData(form)]
        .filter(([name]) => !hidden.has(name))
        .map(([name, value]) => [name, value instanceof File ? value.name : value]));
}

function hasUnsavedChanges(form) {
    return formState(form) !== loadedFormStates.get(form) || tinymce.get().some((editor) =>
        editor.formElement === form && editor.initialized && editor.getContent() !== editor.lfsLoadedContent);
}

function trackSavePills(root) {
    for (const pill of root.querySelectorAll('.lfs-action-bar')) {
        const form = pill.closest('form');
        if (loadedFormStates.has(form)) continue;
        // A form shown with errors holds the values of a rejected save: unsaved from the start.
        const rejected = form.querySelector('.is-invalid, .invalid-feedback, .alert-danger') !== null;
        loadedFormStates.set(form, rejected ? null : formState(form));
        pill.hidden = !rejected;
        // Going back to a page that is loaded again, the browser would put the values typed before leaving back into
        // the inputs, after the page and its widgets are set up and unseen by the pill. Unsaved values were given up
        // on leaving; going back shows the stored ones.
        form.autocomplete = 'off';
        // Rows added to or removed from the form (the criteria tabs) change it without an input event.
        new MutationObserver(() => updateSavePill(form)).observe(form, {childList: true, subtree: true});
    }
}

function updateSavePill(form) {
    if (!loadedFormStates.has(form)) return;
    form.querySelector('.lfs-action-bar').hidden = !hasUnsavedChanges(form);
}

document.addEventListener('htmx:afterSettle', (event) => trackSavePills(event.detail.elt));
document.addEventListener('input', (event) => updateSavePill(event.target.form));
document.addEventListener('change', (event) => updateSavePill(event.target.form));
document.addEventListener('submit', (event) => {
    if (!event.defaultPrevented) leavingForm = event.target;
});
document.addEventListener('click', (event) => {
    const cancel = event.target.closest('[data-save-pill-cancel]');
    // A click with a modifier key opens the page elsewhere and stays here.
    if (cancel && !event.ctrlKey && !event.metaKey && !event.shiftKey) leavingForm = cancel.closest('form');
});
window.addEventListener('beforeunload', (event) => {
    const unsaved = [...document.querySelectorAll('.lfs-action-bar:not([hidden])')]
        .some((pill) => pill.closest('form') !== leavingForm);
    if (unsaved) event.preventDefault();
});

/**
 * Keeps a "select all" checkbox and its item checkboxes in step: checking it checks all items, and it shows checked,
 * unchecked or indeterminate as the items are. It listens on the document, so it also serves checkboxes that htmx
 * swaps in or that rows loaded on scroll (lfs.manage.load_on_scroll) bring: create one per pair of selectors, once
 * per page.
 */
class CheckboxSelectAllManager {
    /**
     * @param {string} selectAllSelector - CSS selector for the "select all" checkbox
     * @param {string} itemCheckboxSelector - CSS selector for the individual checkboxes
     */
    constructor(selectAllSelector, itemCheckboxSelector) {
        this.selectAllSelector = selectAllSelector;
        this.itemCheckboxSelector = itemCheckboxSelector;

        document.addEventListener('change', (event) => {
            if (event.target.matches(selectAllSelector)) {
                document.querySelectorAll(itemCheckboxSelector).forEach((checkbox) => {
                    checkbox.checked = event.target.checked;
                });
            } else if (event.target.matches(itemCheckboxSelector)) {
                this.updateSelectAllState();
            }
        });
        document.addEventListener('htmx:afterSwap', () => this.updateSelectAllState());
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.updateSelectAllState());
        } else {
            this.updateSelectAllState();
        }
    }

    updateSelectAllState() {
        const selectAll = document.querySelector(this.selectAllSelector);
        const totalCount = document.querySelectorAll(this.itemCheckboxSelector).length;
        if (!selectAll || totalCount === 0) return;
        const checkedCount = document.querySelectorAll(this.itemCheckboxSelector + ':checked').length;
        selectAll.checked = checkedCount === totalCount;
        selectAll.indeterminate = checkedCount > 0 && checkedCount < totalCount;
    }
}
// A detail page's sidebar starts at the page of the open item (lfs.manage.load_on_scroll), which it shows.
document.addEventListener('DOMContentLoaded', () => {
    document.querySelector('#navigation [aria-current="page"]')?.scrollIntoView({ block: 'center' });
});

// The messages of a page (manage/snippets/messages.html) fade out after two seconds and are then removed.
function dismissMessagesLater(root) {
    root.querySelectorAll('.alert[data-auto-dismiss]').forEach((alert) => {
        alert.removeAttribute('data-auto-dismiss');
        setTimeout(() => alert.classList.remove('show'), 2000);
        setTimeout(() => alert.remove(), 2500);
    });
}

// Shows the messages of an answer to a script's request, rendered with manage/snippets/messages.html.
function showMessages(html) {
    const answer = document.createElement('div');
    answer.innerHTML = html;
    document.body.append(...answer.children);
    dismissMessagesLater(document);
}

// Shows an error message the way the server renders one, for a failed request whose answer brings no message.
function showErrorMessage(text) {
    const alert = document.createElement('div');
    alert.className = 'alert alert-danger lfs-message fade show';
    // Announced by screen readers, as it appears without a page load.
    alert.setAttribute('role', 'alert');
    alert.dataset.autoDismiss = '';
    alert.textContent = text;
    document.body.append(alert);
    dismissMessagesLater(document);
}

document.addEventListener('DOMContentLoaded', () => dismissMessagesLater(document));

// An htmx request that fails, with an error answer (htmx swaps none) or with none at all, would otherwise do nothing
// visible: say so with the translated text of base.html. A script whose page now shows something that is not stored
// (action.js) also listens and loads the stored state again.
function showRequestFailed(event) {
    console.error('Request failed', event.detail);
    showErrorMessage(document.body.dataset.requestError);
}
document.addEventListener('htmx:responseError', showRequestFailed);
document.addEventListener('htmx:sendError', showRequestFailed);
// Messages that come with an htmx answer (see lfs.manage.utils.render_with_messages) fade out the same way.
document.addEventListener('htmx:afterSwap', () => dismissMessagesLater(document));

// The colour mode, chosen in the user menu (base.html): light, dark, or the system's, stored per browser. The inline
// script in base.html applies it before the page paints; this keeps it in step with the menu and the system.
const THEME_KEY = 'lfs-manage-theme';

function storedThemeMode() {
    try {
        const mode = localStorage.getItem(THEME_KEY);
        return mode === 'light' || mode === 'dark' ? mode : 'system';
    } catch (e) {
        return 'system';
    }
}

function applyThemeMode(mode) {
    const dark = mode === 'dark' || (mode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.setAttribute('data-bs-theme', dark ? 'dark' : 'light');
    document.querySelectorAll('[data-lfs-theme]').forEach((button) => {
        const active = button.dataset.lfsTheme === mode;
        button.classList.toggle('active', active);
        button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
}

document.addEventListener('DOMContentLoaded', () => {
    applyThemeMode(storedThemeMode());
    document.querySelectorAll('[data-lfs-theme]').forEach((button) => {
        button.addEventListener('click', () => {
            const mode = button.dataset.lfsTheme;
            try {
                if (mode === 'system') {
                    localStorage.removeItem(THEME_KEY);
                } else {
                    localStorage.setItem(THEME_KEY, mode);
                }
            } catch (e) {
                // Without storage the choice holds for this page only.
            }
            applyThemeMode(mode);
        });
    });
});

window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    if (storedThemeMode() === 'system') {
        applyThemeMode('system');
    }
});


/**
 * Shows whether the trash button of a row or item (class lfs-item-remove) marks it for deletion: filled red
 * (btn-danger) while marked, muted (btn-outline-secondary) otherwise. Every list that marks rows for deletion calls
 * it, so their buttons look the same.
 */
window.lfsMarkRemoveButton = function (button, marked) {
    button.classList.toggle('btn-danger', marked);
    button.classList.toggle('btn-outline-secondary', !marked);
};
