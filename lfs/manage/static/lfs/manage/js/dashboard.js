// The customize mode of the dashboard: a tile is dragged by any place onto any cell of the grid, a free one or
// another tile (they swap). The drop is posted to the grid's data-move-url, whose answer replaces the grid.
let draggedCell = null;

document.addEventListener("dragstart", function (event) {
    const cell = event.target.closest && event.target.closest(".dashboard-editing .dashboard-cell[data-key]");
    if (!cell) {
        return;
    }
    draggedCell = cell;
    const box = cell.getBoundingClientRect();
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", cell.dataset.key);
    event.dataTransfer.setDragImage(cell, event.clientX - box.left, event.clientY - box.top);
    draggedCell.classList.add("dashboard-dragging");
});

function dropTarget(event) {
    const cell = event.target.closest && event.target.closest(".dashboard-editing .dashboard-cell");
    return draggedCell && cell && cell !== draggedCell ? cell : null;
}

// While a tile is dragged near the top or bottom of the window, the page scrolls, the faster the closer it is to the
// edge, so a tile can be dropped on a cell outside the window. Browsers fire dragover continuously during a drag.
const SCROLL_ZONE = 120;
const SCROLL_MIN = 10;
const SCROLL_MAX = 60;

function scrollWhileDragging(event) {
    const fromTop = event.clientY;
    const fromBottom = window.innerHeight - event.clientY;
    const distance = Math.min(fromTop, fromBottom);
    if (distance >= SCROLL_ZONE) {
        return;
    }
    const step = SCROLL_MIN + (SCROLL_MAX - SCROLL_MIN) * (1 - Math.max(distance, 0) / SCROLL_ZONE);
    window.scrollBy(0, fromTop < fromBottom ? -step : step);
}

document.addEventListener("dragover", function (event) {
    if (draggedCell) {
        scrollWhileDragging(event);
    }
    const cell = dropTarget(event);
    if (!cell) {
        return;
    }
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    document.querySelectorAll(".dashboard-drop-target").forEach(function (other) {
        if (other !== cell) {
            other.classList.remove("dashboard-drop-target");
        }
    });
    cell.classList.add("dashboard-drop-target");
});

document.addEventListener("drop", function (event) {
    const cell = dropTarget(event);
    if (!cell) {
        return;
    }
    event.preventDefault();
    const grid = cell.closest(".dashboard-editing");
    htmx.ajax("POST", grid.dataset.moveUrl, {
        target: "#dashboard-grid",
        swap: "outerHTML",
        values: { tile: draggedCell.dataset.key, row: cell.dataset.row, col: cell.dataset.col },
        headers: { "X-CSRFToken": grid.querySelector("[name=csrfmiddlewaretoken]").value },
    });
});

document.addEventListener("dragend", function () {
    if (draggedCell) {
        draggedCell.classList.remove("dashboard-dragging");
    }
    document.querySelectorAll(".dashboard-drop-target").forEach(function (cell) {
        cell.classList.remove("dashboard-drop-target");
    });
    draggedCell = null;
});

// The side edges reach only over the body of the card, below its header and above its footer.
function fitEdges(root) {
    root.querySelectorAll(".dashboard-cell[data-key]").forEach(function (cell) {
        const body = cell.querySelector(".card-body");
        if (body) {
            cell.style.setProperty("--edge-top", body.offsetTop + "px");
            cell.style.setProperty("--edge-height", body.offsetHeight + "px");
        }
    });
}

// A list in a tile shows as many of its entries as fit into the tile; the others are hidden, so the tile needs no
// scroll bar (its footer leads to the whole list). The entries are the rows of a table in the tile's body and the
// children of an element with the class dashboard-fit. It is fitted again whenever the tile changes its size (the
// window, the sidebar of the customize mode). On narrow windows, where every tile is as high as its content, all
// entries fit.
function fitList(body) {
    const rows = Array.from(
        body.querySelectorAll(
            ":scope > table > tbody > tr, :scope > .table-responsive > table > tbody > tr, .dashboard-fit > *"
        )
    );
    rows.forEach(function (row) {
        row.hidden = false;
    });
    for (let shown = rows.length; shown > 0 && body.scrollHeight > body.clientHeight; shown--) {
        rows[shown - 1].hidden = true;
    }
}

const listSizes = new ResizeObserver(function (entries) {
    entries.forEach(function (entry) {
        fitList(entry.target);
    });
});

htmx.onLoad(function (root) {
    fitEdges(root);
    root.querySelectorAll(".dashboard-cell[data-key] .card-body").forEach(function (body) {
        listSizes.observe(body);
    });
});
window.addEventListener("resize", function () {
    fitEdges(document);
});

// A tile is resized by dragging one of its edges: while dragging, that edge reaches the column or row the pointer is
// in (the opposite edge stays, and the tile keeps at least one column and one row and at most the grid's
// data-max-height rows), and the tile lies above the others. A tile it grows into gives up the cells it loses (as the
// server will do it): it gets narrower when the tile grows sideways, lower when it grows up or down, or else the
// other way; one that would lose all its cells or fall apart shrinks to show that it will make way. On release the
// new place and size are posted to the grid's data-resize-url, whose answer replaces the grid, and the tiles glide to
// their new places. The tile is not draggable meanwhile, so the drag does not move it.
function box(cell) {
    const style = getComputedStyle(cell);
    return {
        row: parseInt(cell.dataset.row, 10),
        col: parseInt(cell.dataset.col, 10),
        width: parseInt(style.getPropertyValue("--span"), 10),
        height: parseInt(style.getPropertyValue("--rowspan"), 10),
    };
}

function place(cell, b) {
    cell.style.setProperty("--row", b.row + 1);
    cell.style.setProperty("--col", b.col + 1);
    cell.style.setProperty("--span", b.width);
    cell.style.setProperty("--rowspan", b.height);
}

// The part of the run from..to (end excluded) outside cut.from..cut.to, when it is one run and not empty.
function outside(from, to, cut) {
    if (cut.from <= from && cut.to >= to) {
        return null;
    }
    if (cut.from > from && cut.to < to) {
        return null; // the cut lies inside: the rest would fall apart
    }
    return cut.from <= from ? { from: Math.max(from, cut.to), to: to } : { from: from, to: Math.min(to, cut.from) };
}

// ``b`` without the cells of ``r`` (see above); null when it has to make way.
function trimmed(b, r, down) {
    const overlaps = b.col < r.col + r.width && r.col < b.col + b.width && b.row < r.row + r.height && r.row < b.row + b.height;
    if (!overlaps) {
        return b;
    }
    const cols = outside(b.col, b.col + b.width, { from: r.col, to: r.col + r.width });
    const rows = outside(b.row, b.row + b.height, { from: r.row, to: r.row + r.height });
    const narrower = cols && { ...b, col: cols.from, width: cols.to - cols.from };
    const lower = rows && { ...b, row: rows.from, height: rows.to - rows.from };
    return down ? lower || narrower : narrower || lower;
}

document.addEventListener("pointerdown", function (event) {
    const edge = event.target.closest && event.target.closest(".dashboard-editing .dashboard-resize-edge");
    if (!edge || event.button !== 0) {
        return;
    }
    event.preventDefault();
    const cell = edge.closest(".dashboard-cell");
    const grid = cell.closest(".dashboard-editing");
    const gridStyle = getComputedStyle(grid);
    const columnGap = parseFloat(gridStyle.columnGap) || 0;
    const rowGap = parseFloat(gridStyle.rowGap) || 0;
    const columns = gridStyle.gridTemplateColumns.split(" ").length;
    const column = (grid.getBoundingClientRect().width - (columns - 1) * columnGap) / columns;
    const rowHeight = parseFloat(gridStyle.gridAutoRows);
    const maxHeight = parseInt(grid.dataset.maxHeight, 10);
    const gridLeft = grid.getBoundingClientRect().left;
    const start = box(cell);
    const neighbours = Array.from(grid.querySelectorAll(".dashboard-cell[data-key]"))
        .filter(function (other) {
            return other !== cell;
        })
        .map(function (other) {
            return { cell: other, box: box(other) };
        });
    let now = start;
    cell.draggable = false;
    cell.classList.add("dashboard-resizing");
    edge.setPointerCapture(event.pointerId);

    function resize(move) {
        if (edge.dataset.edge === "top") {
            const reached = Math.floor((move.clientY - grid.getBoundingClientRect().top) / (rowHeight + rowGap));
            const bottom = start.row + start.height;
            const row = Math.min(Math.max(reached, 0, bottom - maxHeight), bottom - 1);
            now = { ...start, row: row, height: bottom - row };
        } else if (edge.dataset.edge === "bottom") {
            const top = cell.getBoundingClientRect().top;
            const reached = Math.floor((move.clientY - top) / (rowHeight + rowGap)) + 1;
            now = { ...start, height: Math.min(Math.max(reached, 1), maxHeight) };
        } else {
            const reached = Math.min(Math.max(Math.floor((move.clientX - gridLeft) / (column + columnGap)), 0), columns - 1);
            if (edge.dataset.edge === "start") {
                const col = Math.min(reached, start.col + start.width - 1);
                now = { ...start, col: col, width: start.col + start.width - col };
            } else {
                now = { ...start, width: Math.max(reached + 1 - start.col, 1) };
            }
        }
        place(cell, now);
        const down = now.height !== start.height;
        neighbours.forEach(function (other) {
            const kept = trimmed(other.box, now, down);
            place(other.cell, kept || other.box);
            other.cell.classList.toggle("dashboard-making-way", !kept);
        });
    }

    function release() {
        edge.removeEventListener("pointermove", resize);
        cell.draggable = true;
        if (now.row === start.row && now.col === start.col && now.width === start.width && now.height === start.height) {
            cell.classList.remove("dashboard-resizing");
            return;
        }
        htmx.ajax("POST", grid.dataset.resizeUrl, {
            target: "#dashboard-grid",
            swap: "outerHTML",
            values: { tile: cell.dataset.key, row: now.row, col: now.col, width: now.width, height: now.height },
            headers: { "X-CSRFToken": grid.querySelector("[name=csrfmiddlewaretoken]").value },
        });
    }

    edge.addEventListener("pointermove", resize);
    edge.addEventListener("pointerup", release, { once: true });
    edge.addEventListener("pointercancel", release, { once: true });
});

// In the sidebar of the customize mode, the switch under the pointer or with the keyboard focus marks its tile in the
// grid, when the tile is switched on; also right after it is switched on, when the new grid is shown.
let hoveredSwitch = null;
let focusedSwitch = null;

function highlightTile() {
    document.querySelectorAll(".dashboard-highlight").forEach(function (cell) {
        cell.classList.remove("dashboard-highlight");
    });
    const row = hoveredSwitch || focusedSwitch;
    const input = row && row.querySelector("input");
    if (input && input.checked && row.isConnected) {
        const tile = document.querySelector(`.dashboard-cell[data-key="${CSS.escape(input.value)}"]`);
        if (tile) {
            tile.classList.add("dashboard-highlight");
        }
    }
}

function switchRow(event) {
    return event.target.closest && event.target.closest("#dashboard-switches .form-check");
}

document.addEventListener("pointerover", function (event) {
    hoveredSwitch = switchRow(event);
    highlightTile();
});
document.addEventListener("focusin", function (event) {
    focusedSwitch = switchRow(event);
    highlightTile();
});
document.addEventListener("focusout", function () {
    focusedSwitch = null;
    highlightTile();
});
document.addEventListener("htmx:afterSwap", highlightTile);

// Done: the sidebar slides out, then the dashboard without the customize mode replaces it. Without animation (the
// viewer asked for reduced motion) it is replaced at once.
document.addEventListener("click", function (event) {
    const done = event.target.closest("[data-dashboard-done]");
    if (!done) {
        return;
    }
    event.preventDefault();
    const leave = function () {
        htmx.ajax("GET", done.href, { target: "#dashboard", select: "#dashboard", swap: "outerHTML" });
    };
    const sidebar = document.getElementById("dashboard-sidebar");
    if (!sidebar || reducedMotion()) {
        leave();
        return;
    }
    sidebar.classList.remove("dashboard-sidebar-opening");
    sidebar.addEventListener("animationend", leave, { once: true });
    sidebar.classList.add("dashboard-sidebar-closing");
});

// Escape leaves the customize mode like Done, unless it closes an open dialog (such as the one of Default) or a field
// one types into has the focus.
document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || event.defaultPrevented || document.querySelector(".modal.show")) {
        return;
    }
    if (event.target.closest("textarea, select, input:not([type=checkbox]):not([type=radio])")) {
        return;
    }
    const done = document.querySelector("[data-dashboard-done]");
    if (done) {
        done.click();
    }
});

// When the dashboard changes (the customize mode opens or closes, a tile is switched or moved), every tile glides
// from where it stood to its new place and size instead of jumping there: its old box is measured before the swap,
// and after it the tile starts from that box and animates to its new one.
let tileBoxes = null;

function reducedMotion() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

document.addEventListener("htmx:beforeSwap", function () {
    if (reducedMotion()) {
        return;
    }
    tileBoxes = new Map();
    document.querySelectorAll(".dashboard-cell[data-key]").forEach(function (cell) {
        tileBoxes.set(cell.dataset.key, cell.getBoundingClientRect());
    });
});

document.addEventListener("htmx:afterSwap", function () {
    if (!tileBoxes) {
        return;
    }
    const before = tileBoxes;
    tileBoxes = null;
    document.querySelectorAll(".dashboard-cell[data-key]").forEach(function (cell) {
        const old = before.get(cell.dataset.key);
        const now = cell.getBoundingClientRect();
        if (!old || !now.width || !now.height) {
            return;
        }
        const dx = old.left - now.left;
        const dy = old.top - now.top;
        const sx = old.width / now.width;
        const sy = old.height / now.height;
        if (Math.abs(dx) < 1 && Math.abs(dy) < 1 && Math.abs(sx - 1) < 0.01 && Math.abs(sy - 1) < 0.01) {
            return;
        }
        cell.animate(
            [
                { transformOrigin: "top left", transform: `translate(${dx}px, ${dy}px) scale(${sx}, ${sy})` },
                { transformOrigin: "top left", transform: "none" },
            ],
            { duration: 300, easing: "ease-out" }
        );
    });
});

// The sticky title bar of the dashboard stands right below the navbar, whose height depends on the window width.
function measureNavbar() {
    const navbar = document.querySelector("nav.navbar.sticky-top");
    if (navbar) {
        document.documentElement.style.setProperty("--manage-navbar-height", navbar.offsetHeight + "px");
    }
}

document.addEventListener("DOMContentLoaded", measureNavbar);
window.addEventListener("resize", measureNavbar);
