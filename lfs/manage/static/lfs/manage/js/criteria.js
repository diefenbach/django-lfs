/**
 * The criteria forms of the management (manage/criteria/criteria_table.html, rows from manage/criteria/base.html).
 *
 * - The rows of tbody.criteria are sorted by dragging their handle (SortableJS); with the keyboard, Alt+Arrow up/down
 *   on the focused handle moves its row one place. Each row sends its id in the hidden input "criterion", so the form
 *   sends the rows in the order shown, and that is the order the criteria are saved in.
 * - The trash button of a stored row marks it "Will be removed": its fields are disabled, so the form does not send
 *   the row and saving removes the criterion. Clicking again (Undo) takes the mark back. A row added on the page
 *   (data-new) is taken out at once.
 *
 * Nothing is stored before the form is saved. The save pill (shared.js) sees rows moved, added and taken out by
 * itself; a row marked or unmarked is told to it with a change event.
 */
(function () {
    const ROW = "tr.criterion";

    function initSortables(root) {
        root.querySelectorAll("tbody.criteria").forEach(function (tbody) {
            if (tbody.hasAttribute("data-sortable")) return;
            tbody.setAttribute("data-sortable", "");
            Sortable.create(tbody, {
                handle: "[data-criterion-handle]",
                draggable: ROW,
                animation: 150,
            });
        });
    }

    document.addEventListener("keydown", function (event) {
        const handle = event.target.closest && event.target.closest("[data-criterion-handle]");
        if (!handle || !event.altKey || (event.key !== "ArrowUp" && event.key !== "ArrowDown")) return;
        event.preventDefault();
        const row = handle.closest(ROW);
        if (event.key === "ArrowUp") {
            const previous = row.previousElementSibling;
            if (previous && previous.matches(ROW)) previous.before(row);
        } else {
            const next = row.nextElementSibling;
            if (next && next.matches(ROW)) next.after(row);
        }
        handle.focus();
    });

    document.addEventListener("click", function (event) {
        const button = event.target.closest("[data-remove-criterion]");
        if (!button) return;
        const row = button.closest(ROW);
        if (row.hasAttribute("data-new")) {
            row.remove();
            return;
        }
        const removing = !row.classList.contains("is-removed");
        row.classList.toggle("is-removed", removing);
        row.querySelectorAll("input, select, textarea").forEach(function (field) {
            field.disabled = removing;
        });
        row.querySelector("[data-removed-badge]").hidden = !removing;
        if (!button.dataset.labelRemove) button.dataset.labelRemove = button.getAttribute("aria-label");
        const label = removing ? button.dataset.labelUndo : button.dataset.labelRemove;
        button.setAttribute("aria-label", label);
        button.title = label;
        button.querySelector("i").className = removing ? "bi bi-arrow-counterclockwise" : "bi bi-trash";
        button.dispatchEvent(new Event("change", {bubbles: true}));
    });

    document.addEventListener("DOMContentLoaded", function () {
        initSortables(document);
    });
    document.addEventListener("htmx:afterSettle", function (event) {
        initSortables(event.detail.elt);
    });
})();
