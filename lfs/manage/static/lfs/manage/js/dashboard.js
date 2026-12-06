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
