// The customize mode of the dashboard: the tiles can be dragged by their handle into any order, which is saved at
// once. The keys of all shown tiles (the ids of their cards) are posted in their new order.
htmx.onLoad(function (content) {
    content.querySelectorAll(".dashboard-editing .dashboard-tiles").forEach(function (row) {
        Sortable.create(row, {
            animation: 150,
            handle: ".handle",
            onEnd: function () {
                const grid = row.closest(".dashboard-editing");
                const body = new FormData();
                row.querySelectorAll(":scope > * > section.card[id]").forEach(function (card) {
                    body.append("tiles", card.id);
                });
                fetch(grid.dataset.sortUrl, {
                    method: "POST",
                    headers: { "X-CSRFToken": grid.querySelector("[name=csrfmiddlewaretoken]").value },
                    body: body,
                }).then(function (response) {
                    if (!response.ok) {
                        console.error("Saving the order of the dashboard tiles failed: " + response.status);
                    }
                });
            },
        });
    });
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
