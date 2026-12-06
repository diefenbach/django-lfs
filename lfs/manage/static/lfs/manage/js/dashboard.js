// The customize mode of the dashboard: the tiles of each section can be dragged by their handle into a new order,
// which is saved at once. The keys of all shown tiles (the ids of their cards) are posted in their new order.
htmx.onLoad(function (content) {
    content.querySelectorAll(".dashboard-editing .row[data-section]").forEach(function (row) {
        Sortable.create(row, {
            animation: 150,
            handle: ".handle",
            onEnd: function () {
                const sections = row.closest(".dashboard-editing");
                const body = new FormData();
                sections.querySelectorAll(".row[data-section] > * > section.card[id]").forEach(function (card) {
                    body.append("tiles", card.id);
                });
                fetch(sections.dataset.sortUrl, {
                    method: "POST",
                    headers: { "X-CSRFToken": sections.querySelector("[name=csrfmiddlewaretoken]").value },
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
