// The portlets tab: existing portlets are dragged between and within slots (saved at once); a portlet type is dragged
// from the palette to a place in a slot, or clicked (Enter or Space), to open the add form in the modal.
class PortletManager {
    constructor() {
        this.bindPaletteClicks();
        this.init();
    }

    init() {
        this.initPortletSlotDnD();
        this.initPalette();
    }

    updateSlotEmptyState(slotEl) {
        const hasPortlets = slotEl.querySelector('.portlet-item') !== null;
        const emptyInfo = slotEl.querySelector('.portlet-empty-info');

        if (hasPortlets) {
            slotEl.classList.remove('portlet-slot-empty');
            if (emptyInfo) {
                emptyInfo.classList.add('d-none');
                emptyInfo.classList.remove('d-flex');
            }
        } else {
            slotEl.classList.add('portlet-slot-empty');
            if (emptyInfo) {
                emptyInfo.classList.remove('d-none');
                emptyInfo.classList.add('d-flex');
            }
        }
    }

    initPortletSlotDnD() {
        document.querySelectorAll('.portlet-slot').forEach((slotEl) => {
            if (slotEl.getAttribute('data-sortable-initialized')) return;

            // Initial state
            this.updateSlotEmptyState(slotEl);

            Sortable.create(slotEl, {
                draggable: '.portlet-item',
                group: 'portlets',

                onChange: (evt) => {
                    // Update empty state when items are added/removed
                    this.updateSlotEmptyState(evt.to);
                    if (evt.from !== evt.to) {
                        this.updateSlotEmptyState(evt.from);
                    }
                },
                onAdd: (evt) => {
                    if (evt.item.classList.contains('portlet-tile')) {
                        this.handleTileDrop(evt);
                    }
                },
                onEnd: (evt) => {
                    this.handleDragEnd(evt);
                }
            });
            slotEl.setAttribute('data-sortable-initialized', 'true');
        });
    }

    // The palette only gives: a dragged tile is copied, the tile itself stays.
    initPalette() {
        document.querySelectorAll('.portlet-palette').forEach((paletteEl) => {
            if (paletteEl.getAttribute('data-sortable-initialized')) return;

            Sortable.create(paletteEl, {
                draggable: '.portlet-tile',
                group: {name: 'portlets', pull: 'clone', put: false},
                sort: false,
            });
            paletteEl.setAttribute('data-sortable-initialized', 'true');
        });
    }

    // Delegated, so that tiles which SortableJS cloned after a drag work as well.
    bindPaletteClicks() {
        document.addEventListener('click', (evt) => {
            const tile = evt.target.closest('.portlet-palette .portlet-tile');
            if (tile) {
                this.openAddForm(tile.closest('.portlet-palette'), tile.dataset.portletType);
            }
        });
        document.addEventListener('keydown', (evt) => {
            const tile = evt.target.closest ? evt.target.closest('.portlet-palette .portlet-tile') : null;
            if (tile && (evt.key === 'Enter' || evt.key === ' ')) {
                evt.preventDefault();
                this.openAddForm(tile.closest('.portlet-palette'), tile.dataset.portletType);
            }
        });
        // In the add form, the drop position only belongs to the slot it was dropped in: another slot gets the
        // portlet at its end.
        document.addEventListener('change', (evt) => {
            if (evt.target.matches('#portlet-add-form select[name="slot"]')) {
                const position = evt.target.form.querySelector('input[name="position"]');
                if (position) position.value = '';
            }
        });
    }

    // Opens the add form for the portlet type; without slot and position the form chooses the first slot and the
    // portlet goes to the end.
    openAddForm(paletteEl, portletType, slot = '', position = '') {
        const values = {portlet_type: portletType};
        if (slot !== '') {
            values.slot = slot;
            values.position = position;
        }
        htmx.ajax('GET', paletteEl.dataset.addUrl, {
            target: '#modal-body-lg',
            swap: 'innerHTML',
            values: values,
        });
    }

    // A tile dropped into a slot: note where it landed, take it out again (nothing is added before the form is
    // saved) and open the add form for that slot and position.
    handleTileDrop(evt) {
        const slotEl = evt.to;
        const tile = evt.item;
        let position = 0;
        for (let el = tile.previousElementSibling; el; el = el.previousElementSibling) {
            if (el.classList.contains('portlet-item')) position += 1;
        }
        const paletteEl = evt.from;
        tile.remove();
        this.updateSlotEmptyState(slotEl);
        this.openAddForm(paletteEl, tile.dataset.portletType, slotEl.dataset.list, position);
    }

    handleDragEnd(evt) {
        const portletId = evt.item.dataset.id;
        const toSlot = evt.to.dataset.list;
        const newIndex = evt.newIndex;
        const portletsEl = evt.to.closest('.lfs-portlets');

        // shared.js adds the CSRF token to the request.
        htmx.ajax('POST', portletsEl.dataset.sortUrl, {
            values: {
                portlet_id: portletId,
                to_slot: toSlot,
                new_index: newIndex,
            },
            swap: "none"
        });
    }
}

// Initialize portlet manager
const portletManager = new PortletManager();

document.addEventListener('DOMContentLoaded', () => {
    portletManager.init();
});

document.addEventListener('htmx:afterSwap', () => {
    portletManager.init();
});
