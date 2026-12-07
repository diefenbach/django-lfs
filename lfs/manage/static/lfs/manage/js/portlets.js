// The portlets tab (manage/portlets/portlets_inline.html). Nothing is stored before the save pill of its form
// (#portlets-form): portlets are dragged between and within slots; a portlet type dragged from the palette to a place
// in a slot, or clicked (Enter or Space), is added there at once with its defaults (only a type that needs input opens
// its form in the modal); the pencil opens the edit form, whose Apply validates the portlet. The server sends back the
// portlet's row into #portlet-staging, from where it is put into its slot. The trash marks a stored portlet for removal (again: undo) and takes out one added
// on the page. Each row's hidden checkbox "portlets" ("<slot id>:<key>", see portlet_row.html) tells the save where
// the portlet is; saving while portlets are marked for removal asks first in the large modal. Above a slot's
// portlets, the ones the object inherits are listed read-only, marked while the slot is blocked.
class PortletManager {
    constructor() {
        this.bindEvents();
        this.init();
    }

    init() {
        this.initPortletSlotDnD();
        this.initPalette();
        this.fitPalette();
    }

    // On wide screens the palette card stays where it is while the slots scroll (sticky, see _portlets.scss) and
    // ends above the fixed footer. Where it is depends on the page (the header and tabs above it), so its sticky
    // offset and height are measured here, from its place before scrolling; set again when the window changes size.
    fitPalette() {
        const card = document.querySelector('.portlet-palette-card');
        if (!card) return;
        card.style.top = '';
        card.style.maxHeight = '';
        if (getComputedStyle(card).position !== 'sticky') return;
        const scroller = card.closest('.scrollable-content');
        const footer = document.querySelector('.lfs-manage-footer');
        card.style.position = 'static';
        const top = card.getBoundingClientRect().top;
        card.style.position = '';
        const scrollerTop = scroller ? scroller.getBoundingClientRect().top : 0;
        const scrolled = scroller ? scroller.scrollTop : 0;
        const bottom = footer ? footer.getBoundingClientRect().top : window.innerHeight;
        const gap = 16;
        card.style.top = Math.floor(top - scrollerTop + scrolled) + 'px';
        card.style.maxHeight = Math.floor(bottom - gap - (top + scrolled)) + 'px';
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
                    this.placeRow(evt.item);
                    this.updateSlotEmptyState(evt.from);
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

    // Delegated, so that tiles which SortableJS cloned after a drag and rows put in by Apply work as well.
    bindEvents() {
        document.addEventListener('click', (evt) => {
            const tile = evt.target.closest('.portlet-palette .portlet-tile');
            if (tile) {
                this.addPortlet(tile.closest('.portlet-palette'), tile.dataset.portletType);
                return;
            }
            const edit = evt.target.closest('[data-edit-portlet]');
            if (edit) {
                this.openEditForm(edit.closest('.portlet-item'));
                return;
            }
            const remove = evt.target.closest('[data-remove-portlet]');
            if (remove) {
                this.toggleRemoved(remove.closest('.portlet-item'), remove);
            }
        });
        document.addEventListener('keydown', (evt) => {
            const tile = evt.target.closest ? evt.target.closest('.portlet-palette .portlet-tile') : null;
            if (tile && (evt.key === 'Enter' || evt.key === ' ')) {
                evt.preventDefault();
                this.addPortlet(tile.closest('.portlet-palette'), tile.dataset.portletType);
            }
        });
        window.addEventListener('resize', () => this.fitPalette());
        // Blocking a slot (staged until Save) marks the portlets it no longer inherits.
        document.addEventListener('change', (evt) => {
            if (!evt.target.matches('#portlets-form input[name="block_slot"]')) return;
            const inherited = document.querySelector('[data-inherited-slot="' + evt.target.value + '"]');
            if (inherited) inherited.classList.toggle('is-blocked', evt.target.checked);
        });
        document.addEventListener('htmx:afterSwap', (evt) => {
            if (evt.detail.target.id === 'portlet-staging') {
                this.stageRow(evt.detail.target.firstElementChild);
            }
        });
        // Saving while stored portlets are marked for removal asks first; the modal's button submits with
        // "confirmed".
        document.addEventListener('submit', (evt) => {
            const form = evt.target;
            if (form.id !== 'portlets-form' || (evt.submitter && evt.submitter.name === 'confirmed')) return;
            const removed = [...form.querySelectorAll('.portlet-item[data-stored].is-removed')];
            if (!removed.length) return;
            evt.preventDefault();
            const query = removed.map((row) => 'portlet=' + row.dataset.key.replace('pa-', '')).join('&');
            htmx.ajax('GET', form.dataset.removeConfirmUrl + '?' + query, {target: '#modal-body-lg', swap: 'innerHTML'});
        });
    }

    // Adds a portlet of the type with its defaults; without slot and position at the end of the first slot. The row
    // comes back into #portlet-staging; the form of a type that needs input comes into the modal.
    addPortlet(paletteEl, portletType, slot = '', position = '') {
        const values = {portlet_type: portletType, defaults: '1'};
        if (slot !== '') {
            values.slot = slot;
            values.position = position;
        }
        htmx.ajax('POST', paletteEl.dataset.addUrl, {target: '#modal-body-lg', swap: 'innerHTML', values: values});
    }

    // Opens the edit form of a row with its staged values: the add form for a portlet added on the page.
    openEditForm(row) {
        const values = {slot: row.closest('.portlet-slot').dataset.list};
        const data = row.querySelector('textarea[name^="data-"]');
        if (data) values.data = data.value;
        if (row.hasAttribute('data-new')) values.key = row.dataset.key;
        htmx.ajax('GET', row.dataset.editUrl, {target: '#modal-body-lg', swap: 'innerHTML', values: values});
    }

    // A tile dropped into a slot: note where it landed, take it out again and add the portlet at that place.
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
        this.addPortlet(paletteEl, tile.dataset.portletType, slotEl.dataset.list, position);
    }

    // Puts a row sent back by the server into its slot: in place of the row with its key while that stays in its slot,
    // otherwise at the position it was dropped at, or at the end.
    stageRow(row) {
        if (!row) return;
        const slotEl = document.querySelector('.portlet-slot[data-list="' + row.dataset.slot + '"]');
        const existing = document.querySelector('#portlets-form .portlet-item[data-key="' + row.dataset.key + '"]');
        const position = row.dataset.position;
        delete row.dataset.slot;
        delete row.dataset.position;
        if (existing && existing.closest('.portlet-slot') === slotEl) {
            existing.replaceWith(row);
        } else {
            if (existing) {
                const oldSlot = existing.closest('.portlet-slot');
                existing.remove();
                this.updateSlotEmptyState(oldSlot);
            }
            const items = slotEl.querySelectorAll('.portlet-item');
            const before = position !== undefined && position !== '' ? items[parseInt(position, 10)] : null;
            slotEl.insertBefore(row, before || null);
        }
        this.updateSlotEmptyState(slotEl);
        const modal = bootstrap.Modal.getInstance(document.getElementById('lfs-modal-lg'));
        if (modal) modal.hide();
        this.notify(row);
    }

    // A row moved into another slot sends that slot with the save.
    placeRow(row) {
        const checkbox = row.querySelector('input[name="portlets"]');
        checkbox.value = row.closest('.portlet-slot').dataset.list + ':' + row.dataset.key;
        this.notify(row);
    }

    // The trash: a portlet added on the page is taken out; a stored one is marked for removal, or unmarked again.
    toggleRemoved(row, button) {
        if (row.hasAttribute('data-new')) {
            // The save pill sees rows taken out of the form by itself.
            const slotEl = row.closest('.portlet-slot');
            row.remove();
            this.updateSlotEmptyState(slotEl);
            return;
        }
        const removing = !row.classList.contains('is-removed');
        row.classList.toggle('is-removed', removing);
        row.querySelector('input[name="portlets"]').checked = !removing;
        row.querySelector('[data-removed-badge]').hidden = !removing;
        const label = removing ? button.dataset.labelUndo : button.dataset.labelRemove;
        button.title = label;
        button.setAttribute('aria-label', label);
        button.querySelector('i').className = removing ? 'bi bi-arrow-counterclockwise' : 'bi bi-trash';
        this.notify(row);
    }

    // Lets the save pill (shared.js) compare the form again: changed values send no input event.
    notify(row) {
        const checkbox = row.querySelector('input[name="portlets"]');
        if (checkbox) checkbox.dispatchEvent(new Event('change', {bubbles: true}));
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
