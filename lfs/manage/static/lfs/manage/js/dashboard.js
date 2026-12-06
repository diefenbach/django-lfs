// The customize mode of the dashboard: a tile is dragged by its handle onto any cell of the grid, a free one or
// another tile (they swap). The drop is posted to the grid's data-move-url, whose answer replaces the grid.
let draggedCell = null;

document.addEventListener("dragstart", function (event) {
    const handle = event.target.closest && event.target.closest(".dashboard-editing .handle");
    if (!handle) {
        return;
    }
    draggedCell = handle.closest(".dashboard-cell");
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", draggedCell.dataset.key);
    event.dataTransfer.setDragImage(draggedCell, 24, 24);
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
    if (!sidebar || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        leave();
        return;
    }
    sidebar.classList.remove("dashboard-sidebar-opening");
    sidebar.addEventListener("animationend", leave, { once: true });
    sidebar.classList.add("dashboard-sidebar-closing");
});
