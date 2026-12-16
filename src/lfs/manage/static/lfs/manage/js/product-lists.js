/**
 * Drag and drop for the management pages that pick products into a list (topsellers, featured products, a product's
 * accessories and related products, the products of a category, a manufacturer, a discount or a property group). The
 * Properties tab of a property group and the Property Groups tab of a property pick properties and groups the same
 * way: their rows are built like product rows (data-id, the hidden checkbox data-pick and the badges).
 *
 * The page has the products on the left (tbody #products-table) and the picked products on the right
 * (tbody #sortable-table); rows carry their id in data-id. A list marked data-unordered is a set, not sorted by hand:
 * the products always are, and so are related products. Rows are selected like in a file manager: a click selects
 * one row, Ctrl/Cmd+click adds or removes a row, Shift+click selects the range from the last clicked row. The
 * selected rows are dragged together (SortableJS with its MultiDrag plugin):
 *
 * - from the products into the list: they are added at the drop position (on top of an unordered list),
 * - from the list to the products: they are removed from the list and put on top of the products,
 * - within an ordered list: they are sorted.
 *
 * The dragged rows keep the order the list shows, whatever the order they were clicked in, and arrive where the
 * dragged row is dropped; below the last row (in the empty space of a list) means at the end. The drag image shows
 * all dragged rows. A click on a product's name selects its row, a double click opens the product.
 *
 * Nothing is saved before the save pill: both lists are in its form (data-product-lists), and each row has a hidden
 * checkbox "products" (manage/snippets/product_list_row.html), checked while the row is in the list, so the form
 * sends the list in its order; a row's other inputs (the quantity of an accessory) are sent only while it is in the
 * list. Rows that saving adds or removes are marked with their badges. The products load
 * their next rows when scrolled to the end; in the rows loaded or filtered in, the rows in the list are left out, and
 * rows taken out of the list stay.
 *
 * A list that is too long to load at once (the products of a category; form data-product-lists="changes") loads its
 * rows the same way and has a search. Its form sends only the changes: a row's checkbox is "add" or, for a stored row,
 * "remove", and checked only while the row is on the other side, so the rows not loaded stay as they are. In the rows
 * of the list loaded or searched in, the rows taken out of it are left out, and the rows added to it stay. A hint
 * marked data-empty-hint (a discount without products applies to the whole cart) shows while the list is or will be
 * empty after saving: the number of stored products (data-picked-total of the form) less the rows taken out plus
 * the rows added.
 */
(function () {
    const SELECTED_CLASS = "table-primary";
    const DROP_TARGET = "drop-target";
    const ROW = "tr[data-id]";
    // Inputs of a row (the quantity of an accessory) are typed into, not used to select or drag the row.
    const INPUT = "input, select, textarea, button";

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

    // The rows of the current drag in the order of their list, taken when a row is grabbed, before MultiDrag moves
    // them around. Taken on "choose", which SortableJS sends with and without the browser's drag and drop (on touch
    // screens it drags without, and never asks for the drag data).
    let dragged = [];
    let dragImage = null;
    // The list the rows were dropped in; null while they were not dropped in a list.
    let droppedIn = null;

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

    /** Keep the drop space below the rows: in an empty list SortableJS puts the dragged row after the last row there
     * is, which is the drop space, so the preview would stand at the bottom instead of where the row lands. */
    function onChange(evt) {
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

    /** Put the dropped rows in the order of their old list where the dragged row was dropped: MultiDrag puts them
     * around it in the order they were selected in. */
    function arrange(list, item) {
        const rows = Array.from(list.querySelectorAll(ROW)).filter(function (row) {
            return !dragged.includes(row);
        });
        rows.splice(dropPosition(list, item), 0, ...dragged);
        const space = list.querySelector("tr.drop-space");
        rows.forEach(function (row) {
            list.insertBefore(row, space);
        });
    }

    /** Whether a variant's row stands right under its parent's row, or under rows of other variants of it. */
    function followsParent(row) {
        const parent = row.dataset.parent;
        if (!parent) {
            return false;
        }
        let above = row.previousElementSibling;
        while (above && above.dataset.parent === parent) {
            above = above.previousElementSibling;
        }
        return above !== null && above.dataset.id === parent;
    }

    /** Whether the form sends only the products added and removed instead of the whole list. */
    function sendsChanges() {
        return document.querySelector("[data-product-lists]").dataset.productLists === "changes";
    }

    /** Send the rows of the list with the form (or only those that saving adds or removes), mark the rows that saving
     * adds or removes and indent the variants that follow their parent. */
    function mark() {
        const changes = sendsChanges();
        document.querySelectorAll("#products-table " + ROW + ", #sortable-table " + ROW).forEach(function (row) {
            const listed = row.parentNode.id === "sortable-table";
            const stored = row.hasAttribute("data-stored");
            row.querySelector("input[data-pick]").checked = changes ? listed !== stored : listed;
            row.querySelectorAll("td input:not([data-pick])").forEach(function (input) {
                input.disabled = !listed;
            });
            row.querySelector("[data-new-badge]").hidden = !listed || stored;
            row.querySelector("[data-removed-badge]").hidden = listed || !stored;
            row.classList.toggle("indented", followsParent(row));
        });
        showEmptyHint();
    }

    /** Show the hint about an empty list while the list is or will be empty after saving. */
    function showEmptyHint() {
        const hint = document.querySelector("[data-empty-hint]");
        if (!hint) {
            return;
        }
        const total = Number(document.querySelector("[data-product-lists]").dataset.pickedTotal);
        const removed = document.querySelectorAll("#products-table " + ROW + "[data-stored]").length;
        const added = document.querySelectorAll("#sortable-table " + ROW + ":not([data-stored])").length;
        hint.hidden = total - removed + added > 0;
    }

    function onDrop(evt) {
        droppedIn = evt.to;
    }

    function unordered(tbody) {
        return tbody.hasAttribute("data-unordered");
    }

    function unmarkDropTargets(except) {
        document.querySelectorAll(".card." + DROP_TARGET).forEach(function (card) {
            if (card !== except) {
                card.classList.remove(DROP_TARGET);
            }
        });
    }

    /** Mark an unordered list (the products, related products) as the place to drop rows dragged from the other
     * list: they go to its top (see onEnd), so the place among the rows the pointer is over does not matter and is
     * not shown. */
    function onMove(evt) {
        const card = evt.from !== evt.to && unordered(evt.to) ? evt.to.closest(".card") : null;
        unmarkDropTargets(card);
        if (card) {
            card.classList.add(DROP_TARGET);
        }
    }

    /** Put rows dropped in an unordered list on top of it, in the order of their old list, and show them there: the
     * list is not sorted by hand, and further down rows could get out of sight or among the rows loaded later. */
    function putOnTop(list) {
        list.prepend(...dragged);
        list.closest(".card-body").scrollTop = 0;
    }

    function onEnd(evt) {
        unmarkDropTargets(null);
        if (droppedIn) {
            if (unordered(droppedIn)) {
                putOnTop(droppedIn);
            } else {
                arrange(droppedIn, evt.item);
            }
            mark();
            droppedIn = null;
        }
        dragged = [];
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
            // No hover colour of .table-hover: the space is no row of its own.
            cell.style.boxShadow = "none";
            space.appendChild(cell);
            tbody.appendChild(space);
        }
        const scroller = tbody.closest(".card-body");
        const table = tbody.closest("table");
        const free = scroller.clientHeight - (table.offsetHeight - space.offsetHeight) - 40;
        space.firstChild.style.height = Math.max(40, free) + "px";
    }

    /** Select rows on click like a file manager does. A click on the product's link selects too instead of opening
     * the product (a double click opens it, see onDoubleClick). */
    function onClick(event) {
        const tbody = event.target.closest(LISTS);
        const row = event.target.closest(ROW);
        if (!tbody || !row || event.target.closest(INPUT)) {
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
        const link = row && event.target.closest(LISTS) && !event.target.closest(INPUT) && row.querySelector("a[href]");
        if (link) {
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
                    multiDrag: true,
                    selectedClass: SELECTED_CLASS,
                    animation: 150,
                    emptyInsertThreshold: 40,
                    filter: INPUT,
                    preventOnFilter: false,
                    onChoose: onChoose,
                    onChange: onChange,
                    onMove: onMove,
                    setData: setData,
                    onAdd: onDrop,
                    onUpdate: onDrop,
                    onEnd: onEnd,
                },
                options,
            ),
        );
    }

    // The rows taken out of the list, kept when the products are filtered or paged, and the rows added to the list,
    // kept when a long list is searched.
    let removed = [];
    let added = [];

    function keepMovedRows(event) {
        if (event.detail.target.id === "offered-products") {
            removed = Array.from(document.querySelectorAll("#products-table " + ROW + "[data-stored]"));
        } else if (event.detail.target.id === "sortable-table") {
            added = Array.from(document.querySelectorAll("#sortable-table " + ROW + ":not([data-stored])"));
        }
    }

    /** Leave the rows of the list out of the products loaded or swapped in, and put the rows taken out of the list on
     * top. */
    function updateProducts(products, list) {
        const listed = Array.from(list.querySelectorAll(ROW)).map(function (row) {
            return row.dataset.id;
        });
        // Rows taken out of the list stay: a long list may load them again (see updateList).
        products.querySelectorAll(ROW + ":not([data-stored])").forEach(function (row) {
            if (listed.includes(row.dataset.id)) {
                row.remove();
            }
        });
        if (removed.length) {
            products.querySelectorAll("tr.no-products").forEach(function (row) {
                row.remove();
            });
            products.prepend(...removed);
            removed = [];
        }
    }

    /** Leave the rows taken out of a long list out of its rows loaded or searched in, and put the rows added to it on
     * top. */
    function updateList(list, products) {
        const taken = Array.from(products.querySelectorAll(ROW + "[data-stored]")).map(function (row) {
            return row.dataset.id;
        });
        list.querySelectorAll(ROW + "[data-stored]").forEach(function (row) {
            if (taken.includes(row.dataset.id)) {
                row.remove();
            }
        });
        if (added.length) {
            list.prepend(...added);
            added = [];
        }
    }

    function init() {
        const products = document.getElementById("products-table");
        const list = document.getElementById("sortable-table");
        const lists = document.querySelector("[data-product-lists]") && products && list ? [products, list] : [];
        // The lists are set up anew only when they were swapped in. Every swap of htmx calls this, also one elsewhere
        // on the page (the image browser, which every page loads once it is shown); setting up the same lists anew
        // broke off a drag going on: the dropped rows stood in the list, but were neither marked nor saved.
        const same = lists.length && sortables.length === 2 && sortables.every(function (sortable, index) {
            return sortable.el === lists[index];
        });
        if (!same) {
            sortables.forEach(function (sortable) {
                sortable.destroy();
            });
            sortables = [];
        }
        if (!lists.length) {
            return;
        }
        updateProducts(products, list);
        updateList(list, products);
        mark();
        // The help of the picked products (a popover) is set up by no other script of these pages.
        document.querySelectorAll('#picked-products [data-bs-toggle="popover"]').forEach(function (help) {
            bootstrap.Popover.getOrCreateInstance(help);
        });
        if (same) {
            // Rows loaded into a list (on scrolling) change the room left below them.
            addDropSpace(products);
            addDropSpace(list);
            return;
        }
        sortables.push(create(products, { sort: false }));
        sortables.push(create(list, { sort: !unordered(list) }));
    }

    /** Let the categories of the products filter be searched by name (Tom Select). Tom Select passes a choice on to
     * the select as a change event, on which htmx loads the products. Each category shows the path to it (data-path),
     * so it tells where it belongs also among the results of a search. */
    function initCategoryFilter() {
        const select = document.getElementById("category-filter");
        if (!select || select.tomselect) {
            return;
        }
        new TomSelect(select, {
            maxOptions: null, // all categories, not only the first 50
            // Keeps the results in the order of the tree; naming $score stops it from coming first.
            sortField: [{ field: "$order" }, { field: "$score" }],
            render: {
                option: function (data, escape) {
                    const path = data.path ? '<span class="category-path">' + escape(data.path) + " › </span>" : "";
                    return "<div>" + path + escape(data.text) + "</div>";
                },
            },
        });
    }

    // Listen on the document, so that the lists swapped in by htmx need no listeners of their own. The pointerdown
    // listener captures, so it sees the selection before SortableJS does anything.
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("click", onClick);
    document.addEventListener("dblclick", onDoubleClick);
    document.addEventListener("DOMContentLoaded", init);
    document.addEventListener("DOMContentLoaded", initCategoryFilter);
    document.addEventListener("htmx:beforeSwap", keepMovedRows);
    document.addEventListener("htmx:afterSwap", init);
})();
