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
 * The dragged rows keep the order the list shows, whatever the order they were clicked in, and arrive where the
 * dragged row is dropped; below the last row (in the empty space of a list) means at the end. The drag image shows
 * all dragged rows. A click on a product's name selects its row, a double click opens the product.
 *
 * The change is saved at once. Adding and removing answer with the page, from which both lists (#product-lists) are
 * swapped in; sorting needs no reload. When a change is refused, both lists are reloaded to show what is stored.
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

    /** Add or remove products and swap in both lists from the page the server answers with. */
    function postForm(url, ids, extra) {
        const values = Object.assign({}, extra);
        ids.forEach(function (id) {
            values["product-" + id] = "on";
        });
        const lists = document.getElementById("product-lists");
        // When the lists were not swapped, the change was refused: show what is stored.
        function reloadUnlessSwapped() {
            if (lists.isConnected) {
                console.error("Saving the product list failed:", url);
                return reloadLists();
            }
        }
        return htmx
            .ajax("POST", url, {
                target: "#product-lists",
                select: "#product-lists",
                swap: "outerHTML",
                values: values,
                headers: { "X-CSRFToken": csrfToken() },
            })
            .then(reloadUnlessSwapped, reloadUnlessSwapped);
    }

    /** Store the order of the list; the page already shows it, so it is only reloaded when saving fails. */
    function postOrder(url, body) {
        return fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
            body: JSON.stringify(body),
        })
            .then(function (response) {
                if (!response.ok) {
                    throw new Error(response.status + " " + url);
                }
            })
            .catch(function (error) {
                console.error("Saving the product list failed:", error);
                return reloadLists();
            });
    }

    // The rows of the current drag in the order of their list, taken when a row is grabbed, before MultiDrag moves
    // them around. Taken on "choose", which SortableJS sends with and without the browser's drag and drop (on touch
    // screens it drags without, and never asks for the drag data).
    let dragged = [];
    let dragImage = null;

    function rowsToDrag(item) {
        return item.classList.contains(SELECTED_CLASS) ? selectedRows(item.parentNode) : [item];
    }

    /** The number of rows of the list, not counting the dragged ones, above the row that was dropped. */
    function dropPosition(list, item) {
        const rows = Array.from(list.querySelectorAll(ROW));
        return rows.slice(0, rows.indexOf(item)).filter(function (row) {
            return !dragged.includes(row);
        }).length;
    }

    /** An image of all dragged rows, with the columns as wide as in the list. It must be in the document while the
     * browser takes it, so it is placed out of sight and removed when the drag ends. */
    function createDragImage(rows, item) {
        const widths = Array.from(item.children).map(function (cell) {
            return cell.getBoundingClientRect().width;
        });
        const table = document.createElement("table");
        table.className = "table table-sm product-drag-image";
        table.style.cssText =
            "position: fixed; top: -10000px; left: 0; table-layout: fixed; width: " + item.offsetWidth + "px;";
        const body = document.createElement("tbody");
        rows.forEach(function (row) {
            const clone = row.cloneNode(true);
            Array.from(clone.children).forEach(function (cell, index) {
                cell.style.width = widths[index] + "px";
            });
            body.appendChild(clone);
        });
        table.appendChild(body);
        document.body.appendChild(table);
        return table;
    }

    // Copies of the other dragged rows that move along with the held one, so the list shows all of them where they
    // will land: MultiDrag takes them out of the list while dragging and only puts them back on the drop.
    let companions = [];

    function companionOf(row) {
        const clone = row.cloneNode(true);
        clone.removeAttribute("data-id");
        clone.classList.add("drag-companion");
        clone.setAttribute("aria-hidden", "true");
        clone.style.pointerEvents = "none";
        clone.querySelectorAll("[name]").forEach(function (field) {
            field.removeAttribute("name");
        });
        return clone;
    }

    /** Put the companions right above and below the held row, in the order of the dragged rows. */
    function placeCompanions(item) {
        const held = dragged.indexOf(item);
        let previous = item;
        companions.forEach(function (companion, index) {
            if (index < held) {
                item.parentNode.insertBefore(companion, item);
            } else {
                previous.after(companion);
                previous = companion;
            }
        });
    }

    function onStart(evt) {
        companions = dragged
            .filter(function (row) {
                return row !== evt.item;
            })
            .map(companionOf);
        placeCompanions(evt.item);
    }

    /** Move the companions along, and keep the drop space below the rows: in an empty list SortableJS puts the dragged
     * row after the last row there is, which is the drop space, so the preview would stand at the bottom instead of
     * where the row lands. */
    function onChange(evt) {
        placeCompanions(evt.item);
        const space = evt.to.querySelector("tr.drop-space");
        if (space && space.nextElementSibling) {
            evt.to.appendChild(space);
        }
    }

    function onChoose(evt) {
        dragged = rowsToDrag(evt.item);
    }

    function setData(dataTransfer, item) {
        dataTransfer.setData(
            "Text",
            dragged
                .map(function (row) {
                    return row.textContent.trim().replace(/\s+/g, " ");
                })
                .join("\n"),
        );
        dragImage = createDragImage(dragged, item);
        const above = dragged.slice(0, dragged.indexOf(item)).reduce(function (height, row) {
            return height + row.offsetHeight;
        }, 0);
        dataTransfer.setDragImage(dragImage, 20, above + item.offsetHeight / 2);
    }

    function onEnd() {
        dragged = [];
        companions.forEach(function (companion) {
            companion.remove();
        });
        companions = [];
        if (dragImage) {
            dragImage.remove();
            dragImage = null;
        }
    }

    /** A row after the last one that fills the empty space below it, so that rows can be dropped there. SortableJS
     * puts a row dropped on it after the last row, as it is no draggable row itself. */
    function addDropSpace(tbody) {
        let space = tbody.querySelector("tr.drop-space");
        if (!space) {
            space = document.createElement("tr");
            space.className = "drop-space";
            space.setAttribute("aria-hidden", "true");
            const cell = document.createElement("td");
            cell.colSpan = tbody.closest("table").querySelectorAll("thead th").length;
            cell.style.border = "0";
            space.appendChild(cell);
            tbody.appendChild(space);
        }
        const scroller = tbody.closest(".card-body");
        const table = tbody.closest("table");
        const free = scroller.clientHeight - (table.offsetHeight - space.offsetHeight) - 40;
        space.firstChild.style.height = Math.max(40, free) + "px";
    }

    function ids(rows) {
        return Array.from(rows).map(function (row) {
            return row.dataset.id;
        });
    }

    /** Select rows on click like a file manager does. Clicks on checkboxes are left alone; a click on the product's
     * link selects too instead of opening the product (a double click opens it, see onDoubleClick). */
    function onClick(event) {
        const tbody = event.target.closest(LISTS);
        const row = event.target.closest(ROW);
        if (!tbody || !row || event.target.closest("input")) {
            return;
        }
        const toggle = event.ctrlKey || event.metaKey;
        if (event.target.closest("a")) {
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

    /** Open the product of a double-clicked row. */
    function onDoubleClick(event) {
        const row = event.target.closest(ROW);
        const link = row && event.target.closest(LISTS) && row.querySelector("a[href]");
        if (link && !event.target.closest("input")) {
            window.location.href = link.href;
        }
    }

    function create(tbody, options) {
        addDropSpace(tbody);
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
                    onChoose: onChoose,
                    onStart: onStart,
                    onChange: onChange,
                    setData: setData,
                    onEnd: onEnd,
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
                onAdd: function () {
                    postForm(settings.removeUrl, ids(dragged), { action: "remove" });
                },
            }),
        );

        sortables.push(
            create(list, {
                onAdd: function (evt) {
                    postForm(settings.addUrl, ids(dragged), { position: String(dropPosition(list, evt.item)) });
                },
                onUpdate: function (evt) {
                    const rest = Array.from(list.querySelectorAll(ROW)).filter(function (row) {
                        return !dragged.includes(row);
                    });
                    rest.splice(dropPosition(list, evt.item), 0, ...dragged);
                    const body = {};
                    body[settings.sortKey] = ids(rest);
                    postOrder(settings.sortUrl, body);
                },
            }),
        );
    }

    // Listen on the document, so that the lists swapped in by htmx need no listeners of their own. The pointerdown
    // listener captures, so it sees the selection before SortableJS does anything.
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("click", onClick);
    document.addEventListener("dblclick", onDoubleClick);
    document.addEventListener("DOMContentLoaded", init);
    document.addEventListener("htmx:afterSwap", init);
})();
