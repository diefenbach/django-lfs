/**
 * Drag and drop for the management pages that pick products into an ordered list (topsellers, featured products).
 *
 * The page has the products on the left (tbody #products-table) and the picked products on the right
 * (tbody #sortable-table); rows carry their id in data-id. Rows are selected like in a file manager: a click selects
 * one row, Ctrl/Cmd+click adds or removes a row, Shift+click selects the range from the last clicked row. The
 * selected rows are dragged together (SortableJS with its MultiDrag plugin):
 *
 * - from the products into the list: they are added at the drop position,
 * - from the list to the products: they are removed from the list,
 * - within the list: the new order is stored.
 *
 * The change is saved at once; afterwards both lists are reloaded (#product-lists), so they show what is stored.
 * The URLs come from the element with data-product-lists: data-add-url, data-remove-url, data-sort-url (with
 * data-sort-key, the JSON key for the ids) and data-page-url.
 */
(function () {
    const SELECTED_CLASS = "table-primary";
    const ROW = "tr[data-id]";

    let sortables = [];
    const anchors = new WeakMap();
    // The selection when the pointer went down: MultiDrag changes it on its own on mouseup, before the click.
    const selections = new WeakMap();
    const LISTS = "#products-table, #sortable-table";

    function selectedRows(tbody) {
        return Array.from(tbody.querySelectorAll(ROW)).filter(function (row) {
            return row.classList.contains(SELECTED_CLASS);
        });
    }

    function onPointerDown(event) {
        const tbody = event.target.closest(LISTS);
        if (tbody) {
            selections.set(tbody, selectedRows(tbody));
        }
    }

    function config() {
        return document.querySelector("[data-product-lists]")?.dataset;
    }

    function csrfToken() {
        return document.querySelector("[name=csrfmiddlewaretoken]").value;
    }

    /** Reload both lists from the server, keeping the products filter stored in the session. */
    function reloadLists() {
        return htmx.ajax("GET", config().pageUrl + "?keep-filters=1", {
            target: "#product-lists",
            select: "#product-lists",
            swap: "outerHTML",
        });
    }

    /** Send a change and reload both lists, also when the change was refused, so they show what is stored. */
    function save(url, body, contentType) {
        return fetch(url, {
            method: "POST",
            headers: { "Content-Type": contentType, "X-CSRFToken": csrfToken() },
            body: body,
        })
            .then(function (response) {
                if (!response.ok) {
                    console.error("Saving the product list failed:", response.status, url);
                }
            })
            .catch(function (error) {
                console.error("Saving the product list failed:", error);
            })
            .finally(reloadLists);
    }

    function postForm(url, ids, extra) {
        const data = new URLSearchParams(extra);
        ids.forEach(function (id) {
            data.append("product-" + id, "on");
        });
        return save(url, data.toString(), "application/x-www-form-urlencoded");
    }

    function draggedRows(evt) {
        return evt.items && evt.items.length ? evt.items : [evt.item];
    }

    function ids(rows) {
        return Array.from(rows).map(function (row) {
            return row.dataset.id;
        });
    }

    /** Select rows on click like a file manager does. Clicks on checkboxes are left alone; a plain click on a link
     * still follows it, while Ctrl/Cmd or Shift on a link selects instead of opening it. */
    function onClick(event) {
        const tbody = event.target.closest(LISTS);
        const row = event.target.closest(ROW);
        if (!tbody || !row || event.target.closest("input")) {
            return;
        }
        const toggle = event.ctrlKey || event.metaKey;
        if (event.target.closest("a")) {
            if (!toggle && !event.shiftKey) {
                return;
            }
            event.preventDefault();
        }

        const rows = Array.from(tbody.querySelectorAll(ROW));
        let selected = selections.get(tbody) || selectedRows(tbody);
        const anchor = anchors.get(tbody);
        if (event.shiftKey && anchor && rows.includes(anchor)) {
            const [from, to] = [rows.indexOf(anchor), rows.indexOf(row)].sort(function (a, b) {
                return a - b;
            });
            const range = rows.slice(from, to + 1);
            selected = toggle ? Array.from(new Set(selected.concat(range))) : range;
        } else {
            if (toggle) {
                selected = selected.includes(row)
                    ? selected.filter(function (r) {
                          return r !== row;
                      })
                    : selected.concat([row]);
            } else {
                selected = [row];
            }
            anchors.set(tbody, row);
        }

        rows.forEach(function (r) {
            if (selected.includes(r)) {
                Sortable.utils.select(r);
            } else {
                Sortable.utils.deselect(r);
            }
        });
    }

    function create(tbody, options) {
        return Sortable.create(
            tbody,
            Object.assign(
                {
                    group: "product-lists",
                    draggable: ROW,
                    filter: "input",
                    preventOnFilter: false,
                    multiDrag: true,
                    selectedClass: SELECTED_CLASS,
                    animation: 150,
                    emptyInsertThreshold: 40,
                },
                options,
            ),
        );
    }

    function init() {
        sortables.forEach(function (sortable) {
            sortable.destroy();
        });
        sortables = [];

        const settings = config();
        const products = document.getElementById("products-table");
        const list = document.getElementById("sortable-table");
        if (!settings || !products || !list) {
            return;
        }

        sortables.push(
            create(products, {
                sort: false,
                onAdd: function (evt) {
                    postForm(settings.removeUrl, ids(draggedRows(evt)), { action: "remove" });
                },
            }),
        );

        sortables.push(
            create(list, {
                onAdd: function (evt) {
                    const added = draggedRows(evt);
                    // The position is the number of entries above the first dropped row.
                    const rows = Array.from(list.querySelectorAll(ROW));
                    const first = rows.findIndex(function (row) {
                        return added.includes(row);
                    });
                    const position = rows.slice(0, first).filter(function (row) {
                        return !added.includes(row);
                    }).length;
                    postForm(settings.addUrl, ids(added), { position: String(position) });
                },
                onUpdate: function () {
                    const body = {};
                    body[settings.sortKey] = ids(list.querySelectorAll(ROW));
                    save(settings.sortUrl, JSON.stringify(body), "application/json");
                },
            }),
        );
    }

    // Listen on the document, so that the lists swapped in by htmx need no listeners of their own. The pointerdown
    // listener captures, so it sees the selection before SortableJS does anything.
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("click", onClick);
    document.addEventListener("DOMContentLoaded", init);
    document.addEventListener("htmx:afterSwap", init);
})();
