// The customize mode of the dashboard: the tiles of each section can be dragged by their handle into a new order.
// The order of the switches in the form is the order in which the tiles are saved.
htmx.onLoad(function (content) {
    content.querySelectorAll(".dashboard-sortable").forEach(function (list) {
        Sortable.create(list, { animation: 150, handle: ".handle" });
    });
});
