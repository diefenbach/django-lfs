(function(window, document) {
    window.LFS = window.LFS || {};

    const GERMAN = {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"};

    // Makes a slug the server accepts (Django's SlugField): German characters are spelled out as LFS's former
    // urlify.js did, then the rest as in Django's slugify. "Größe Äpfel" becomes "groesse-aepfel".
    window.LFS.slugify = function(str) {
        return str
          .toString()
          .normalize("NFC")
          .replace(/[äöüÄÖÜß]/g, function(c) { return GERMAN[c]; })
          .normalize("NFKD")
          .replace(/[^\x00-\x7f]/g, "")
          .toLowerCase()
          .replace(/[^\w\s-]/g, "")
          .replace(/[-\s]+/g, "-")
          .replace(/^[-_]+|[-_]+$/g, "");
    };

    // A slug input with data-slug-from="<field name>" is filled from that field of its form while the manager types,
    // until the manager edits the slug by hand. Delegated, so it works in dialogs loaded by htmx.
    document.addEventListener("input", function(event) {
        const input = event.target;
        if (!input.form) return;
        if (input.matches("[data-slug-from]")) {
            input.dataset.slugEdited = "true";
            return;
        }
        input.form.querySelectorAll("[data-slug-from]").forEach(function(slug) {
            if (slug.dataset.slugFrom !== input.name || slug.dataset.slugEdited) return;
            slug.value = window.LFS.slugify(input.value);
        });
    });
})(window, document);
