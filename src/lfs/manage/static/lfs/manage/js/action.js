function getCSRFToken() {
    const tokenInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return tokenInput ? tokenInput.value : '';
}

function initActionGroupDnD() {
    document.querySelectorAll('.action-group').forEach(function(el) {
        if (el.getAttribute('data-sortable-initialized')) return;
        Sortable.create(el, {
            draggable: '.action-item',
            group: 'actions',
            onEnd: function(evt) {
                const itemId = evt.item.dataset.id;
                const fromList = evt.from.dataset.list;
                const toList   = evt.to.dataset.list;
                const newIndex = evt.newIndex;
                const csrfToken = getCSRFToken();
                if (!csrfToken) {
                    console.error('CSRF token not found!');
                    return;
                }
                htmx.ajax('POST', window.LFS_SORT_ACTIONS_URL || '', {
                    values: {
                        csrfmiddlewaretoken: csrfToken,
                        item_id: itemId,
                        from_list: fromList,
                        to_list: toList,
                        new_index: newIndex,
                    },
                    swap: "none"
                });
            }
        });
        el.setAttribute('data-sortable-initialized', 'true');
    });
}

function initActionsUI() {
    initActionGroupDnD();
    // SidebarSearch removed - using HTMX backend search instead
}

document.addEventListener('DOMContentLoaded', () => {
    initActionsUI();
});

// A failed sort leaves the list in the dragged order, which is not stored: show the stored one again (shared.js says
// that the request failed).
function reloadActionsAfterFailedSort(event) {
    if (event.detail.requestConfig?.path !== window.LFS_SORT_ACTIONS_URL) return;
    htmx.ajax('GET', window.location.href, {target: '#action-groups', select: '#action-groups', swap: 'outerHTML'});
}
document.addEventListener('htmx:responseError', reloadActionsAfterFailedSort);
document.addEventListener('htmx:sendError', reloadActionsAfterFailedSort);

document.addEventListener('htmx:afterSwap', () => {
    // Re-initialize drag & drop after HTMX swaps
    initActionGroupDnD();
});