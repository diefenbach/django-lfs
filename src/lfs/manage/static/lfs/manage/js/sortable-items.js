/**
 * The lists of a thing's files that are sorted by hand: a product's images (cards in a grid) and attachments, and the
 * files of a static block (manage/snippets/sortable_items.html has the parts).
 *
 * - The items of [data-sortable-items] ([data-item]) are sorted by dragging them (SortableJS); with the keyboard,
 *   Alt+Arrow on the focused handle ([data-item-handle]) moves its item one place. Each item sends its id in the
 *   hidden input "item", so the form sends the items in the order shown, and that is the order they are saved in.
 * - The trash button ([data-item-remove]) marks an item "Will be deleted": its fields are disabled and its hidden
 *   input "delete-<id>" is enabled instead, so saving deletes it. Clicking again (Undo) takes the mark back. The
 *   button is muted (btn-outline-secondary) at rest and filled red (btn-danger) while its item is marked.
 * - "Select all" ([data-items-select-all]) marks every item of its form that is not marked yet. While every item of
 *   its form is marked it reads "Deselect all" and unmarks them all; its label follows every mark, Undo and htmx swap.
 * - Saving while items are marked asks first ([data-remove-confirm], a modal); its button submits with "confirmed".
 *
 * Nothing is stored before the form is saved. The save pill (shared.js) sees items moved by itself (the order of
 * their fields changes); an item marked or unmarked is told to it with a change event.
 */
(function () {
    const ITEM = "[data-item]";
    // Fields are typed into, not used to drag the item.
    const FIELD = "input, textarea, select, button:not([data-item-handle])";

    function initSortables(root) {
        root.querySelectorAll("[data-sortable-items]").forEach(function (list) {
            if (list.hasAttribute("data-sortable")) return;
            list.setAttribute("data-sortable", "");
            Sortable.create(list, {
                draggable: ITEM,
                filter: FIELD,
                preventOnFilter: false,
                animation: 150,
                ghostClass: "lfs-item-ghost",
            });
        });
    }

    document.addEventListener("keydown", function (event) {
        const handle = event.target.closest && event.target.closest("[data-item-handle]");
        if (!handle || !event.altKey || !event.key.startsWith("Arrow")) return;
        event.preventDefault();
        const item = handle.closest(ITEM);
        if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
            const previous = item.previousElementSibling;
            if (previous && previous.matches(ITEM)) previous.before(item);
        } else {
            const next = item.nextElementSibling;
            if (next && next.matches(ITEM)) next.after(item);
        }
        handle.focus();
    });

    document.addEventListener("click", function (event) {
        const button = event.target.closest("[data-item-remove]");
        if (!button) return;
        const item = button.closest(ITEM);
        const removing = !item.classList.contains("is-removed");
        item.classList.toggle("is-removed", removing);
        item.querySelectorAll("input, textarea, select").forEach(function (field) {
            field.disabled = field.hasAttribute("data-item-delete") ? !removing : removing;
        });
        item.querySelector("[data-removed-badge]").hidden = !removing;
        if (!button.dataset.labelRemove) button.dataset.labelRemove = button.getAttribute("aria-label");
        const label = removing ? button.dataset.labelUndo : button.dataset.labelRemove;
        button.setAttribute("aria-label", label);
        button.title = label;
        button.querySelector("i").className = removing ? "bi bi-arrow-counterclockwise" : "bi bi-trash";
        button.classList.toggle("btn-danger", removing);
        button.classList.toggle("btn-outline-secondary", !removing);
        button.dispatchEvent(new Event("change", {bubbles: true}));
        if (button.form) updateSelectAll(button.form);
    });

    // Whether every item of the form is marked; a form without items has none to unmark.
    function allMarked(form) {
        const items = form.querySelectorAll(ITEM + " [data-item-remove]");
        return items.length > 0 && form.querySelectorAll(ITEM + ":not(.is-removed) [data-item-remove]").length === 0;
    }

    // Shows "Deselect all" on the form's "Select all" while every item is marked, "Select all" otherwise.
    function updateSelectAll(form) {
        form.querySelectorAll("[data-items-select-all]").forEach(function (button) {
            const deselect = allMarked(form);
            button.querySelector("span").textContent = deselect
                ? button.dataset.labelDeselect
                : button.dataset.labelSelect;
            button.querySelector("i").className = (deselect ? "bi bi-x-lg" : "bi bi-check2-all") + " me-1";
        });
    }

    document.addEventListener("click", function (event) {
        const button = event.target.closest("[data-items-select-all]");
        if (!button) return;
        const marked = allMarked(button.form) ? ".is-removed" : ":not(.is-removed)";
        button.form.querySelectorAll(ITEM + marked + " [data-item-remove]").forEach(function (remove) {
            remove.click();
        });
    });

    document.addEventListener("submit", function (event) {
        const form = event.target;
        const modal = form.querySelector("[data-remove-confirm]");
        if (!modal || (event.submitter && event.submitter.name === "confirmed")) return;
        const removed = form.querySelectorAll(ITEM + ".is-removed").length;
        if (!removed) return;
        event.preventDefault();
        modal.querySelector("[data-remove-count]").textContent = removed;
        bootstrap.Modal.getOrCreateInstance(modal).show();
    });

    document.addEventListener("DOMContentLoaded", function () {
        initSortables(document);
    });
    document.addEventListener("htmx:afterSettle", function (event) {
        initSortables(event.detail.elt);
        // Loaded or replaced items change whether all are marked, also when the button is outside the swap.
        document.querySelectorAll("[data-items-select-all]").forEach(function (button) {
            if (button.form) updateSelectAll(button.form);
        });
    });
})();
