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

document.addEventListener("dragover", function (event) {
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
