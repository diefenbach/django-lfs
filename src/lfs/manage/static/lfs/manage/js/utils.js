(function(window, document) {
    window.LFS = window.LFS || {};

    // Makes a slug as Django's django.utils.text.slugify does, so that the server accepts it and would make the same:
    // "Größe Äpfel" becomes "groe-apfel" (marks are removed, other non-ASCII characters dropped).
    window.LFS.slugify = function(str) {
        return str
          .toString()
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
