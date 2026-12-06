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

// The edges reach only over the body of the card, below its header and above its footer.
function fitEdges(root) {
    root.querySelectorAll(".dashboard-cell[data-key]").forEach(function (cell) {
        const body = cell.querySelector(".card-body");
        if (body) {
            cell.style.setProperty("--edge-top", body.offsetTop + "px");
            cell.style.setProperty("--edge-height", body.offsetHeight + "px");
        }
    });
}

htmx.onLoad(fitEdges);
window.addEventListener("resize", function () {
    fitEdges(document);
});

// A tile is resized by dragging its left or right edge: while dragging, that edge reaches the column the pointer is
// in (the other edge stays, and the tile keeps at least one column), and the tile lies above the others. A tile it
// grows into gets narrower by the cells it loses (as the server will make it); one that loses all its cells shrinks
// to show that it will make way. On release the new cells are posted to the grid's data-resize-url, whose answer
// replaces the grid, and the tiles glide to their new places. The tile is not draggable meanwhile, so the drag does
// not move it.
function span(cell) {
    const from = parseInt(cell.dataset.col, 10);
    return { from: from, to: from + parseInt(getComputedStyle(cell).getPropertyValue("--span"), 10) };
}

function place(cell, from, to) {
    cell.style.setProperty("--col", from + 1);
    cell.style.setProperty("--span", to - from);
}

document.addEventListener("pointerdown", function (event) {
    const edge = event.target.closest && event.target.closest(".dashboard-editing .dashboard-resize-edge");
    if (!edge || event.button !== 0) {
        return;
    }
    event.preventDefault();
    const cell = edge.closest(".dashboard-cell");
    const grid = cell.closest(".dashboard-editing");
    const gap = parseFloat(getComputedStyle(grid).columnGap) || 0;
    const columns = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
    const column = (grid.getBoundingClientRect().width - (columns - 1) * gap) / columns;
    const gridLeft = grid.getBoundingClientRect().left;
    const start = span(cell);
    const neighbours = Array.from(grid.querySelectorAll(".dashboard-cell[data-key]"))
        .filter(function (other) {
            return other !== cell && other.dataset.row === cell.dataset.row;
        })
        .map(function (other) {
            return { cell: other, ...span(other) };
        });
    let from = start.from;
    let to = start.to;
    cell.draggable = false;
    cell.classList.add("dashboard-resizing");
    edge.setPointerCapture(event.pointerId);

    function resize(move) {
        const reached = Math.min(Math.max(Math.floor((move.clientX - gridLeft) / (column + gap)), 0), columns - 1);
        if (edge.dataset.edge === "start") {
            from = Math.min(reached, start.to - 1);
        } else {
            to = Math.max(reached + 1, start.from + 1);
        }
        place(cell, from, to);
        neighbours.forEach(function (other) {
            const keptFrom = other.from >= start.from ? Math.max(other.from, to) : other.from;
            const keptTo = other.from >= start.from ? other.to : Math.min(other.to, from);
            const covered = keptFrom >= keptTo;
            place(other.cell, covered ? other.from : keptFrom, covered ? other.to : keptTo);
            other.cell.classList.toggle("dashboard-making-way", covered);
        });
    }

    function release() {
        edge.removeEventListener("pointermove", resize);
        cell.draggable = true;
        if (from === start.from && to === start.to) {
            cell.classList.remove("dashboard-resizing");
            return;
        }
        htmx.ajax("POST", grid.dataset.resizeUrl, {
            target: "#dashboard-grid",
            swap: "outerHTML",
            values: { tile: cell.dataset.key, col: from, width: to - from },
            headers: { "X-CSRFToken": grid.querySelector("[name=csrfmiddlewaretoken]").value },
        });
    }

    edge.addEventListener("pointermove", resize);
    edge.addEventListener("pointerup", release, { once: true });
    edge.addEventListener("pointercancel", release, { once: true });
});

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
