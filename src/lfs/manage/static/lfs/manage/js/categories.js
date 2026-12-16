// Expands or collapses a category
function toggleCategory(categoryId) {
    const toggleBtn = document.querySelector(`.toggle-btn[data-category-id="${categoryId}"]`);
    const categoryLi = document.getElementById(`category_${categoryId}`);

    if (!toggleBtn || !categoryLi) {
        return;
    }

    // Find the next UL level
    const childUl = categoryLi.querySelector('ul');

    if (childUl) {
        const isExpanded = toggleBtn.classList.contains('expanded');

        const icon = toggleBtn.querySelector('i');

        if (isExpanded) {
            // Collapse
            toggleBtn.classList.remove('expanded');
            toggleBtn.classList.add('collapsed');
            if (icon) {
                icon.className = 'bi bi-chevron-right';
            }
            childUl.classList.add('collapsed');
            childUl.classList.remove('expanded');
        } else {
            // Expand
            toggleBtn.classList.remove('collapsed');
            toggleBtn.classList.add('expanded');
            if (icon) {
                icon.className = 'bi bi-chevron-down';
            }
            childUl.classList.add('expanded');
            childUl.classList.remove('collapsed');
        }
    }
}

// Drag & drop starts locked so that nothing is moved by accident. The state is the class `dnd-locked` on
// `.lfs-categories`; the CSS derives the lock button and the drag handles from it. An inline script in category.html
// restores an unlocked state from the browser's storage before the page is painted.
function categoriesRoot() {
    return document.querySelector('.lfs-categories');
}

function isDnDEnabled() {
    const root = categoriesRoot();
    return Boolean(root) && !root.classList.contains('dnd-locked');
}

function rememberDnD(enabled) {
    const root = categoriesRoot();
    try {
        localStorage.setItem(root.dataset.dndStorageKey, enabled ? '1' : '0');
    } catch (e) {
        // Storage can be blocked (private mode); drag & drop then starts locked on the next page load.
    }
}

// Creates a Sortable for every list of the tree; sub lists get an id first.
function initAllSortables() {
    initSortable('level-1', 'nested-list');
    ['level-2', 'level-3', 'level-4'].forEach(level => {
        document.querySelectorAll(`.${level}`).forEach((list, index) => {
            list.id = list.id || `${level}-${index}`;
            initSortable(list.id, 'nested-list');
        });
    });
}

function destroyAllSortables() {
    document.querySelectorAll('.level-1, .level-2, .level-3, .level-4').forEach(list => {
        if (list.sortable) {
            list.sortable.destroy();
            list.sortable = null;
        }
    });
}

// Locks or unlocks drag & drop and remembers the choice for the next page load.
function toggleDnD() {
    const root = categoriesRoot();
    if (!root) return;

    const enabled = root.classList.toggle('dnd-locked') === false;
    document.getElementById('toggle-dnd')?.setAttribute('aria-pressed', String(enabled));
    if (enabled) {
        initAllSortables();
    } else {
        destroyAllSortables();
    }
    rememberDnD(enabled);
}

// Expands all categories
function expandAllCategories() {
    // Set all toggle buttons to expanded
    document.querySelectorAll('.toggle-btn').forEach(btn => {
        btn.classList.remove('collapsed');
        btn.classList.add('expanded');
        const icon = btn.querySelector('i');
        if (icon) {
            icon.className = 'bi bi-chevron-down';
        }
    });

    // Show all UL elements
    document.querySelectorAll('.level-2, .level-3, .level-4').forEach(ul => {
        ul.classList.remove('collapsed');
        ul.classList.add('expanded');
    });
}

// Collapses all categories
function collapseAllCategories() {
    // Set all toggle buttons to collapsed
    document.querySelectorAll('.toggle-btn').forEach(btn => {
        btn.classList.remove('expanded');
        btn.classList.add('collapsed');
        const icon = btn.querySelector('i');
        if (icon) {
            icon.className = 'bi bi-chevron-right';
        }
    });

    // Hide all UL elements; empty ones stay open so that a category can be dragged into them
    document.querySelectorAll('.level-2, .level-3, .level-4').forEach(ul => {
        if (!ul.querySelector(':scope > li')) return;
        ul.classList.remove('expanded');
        ul.classList.add('collapsed');
    });
}

// Event handlers for the toggle buttons
function initToggleButtons() {
    document.addEventListener('click', function(e) {
        if (e.target.classList.contains('toggle-btn') || e.target.closest('.toggle-btn')) {
            e.preventDefault();
            e.stopPropagation();
            const toggleBtn = e.target.closest('.toggle-btn');
            if (toggleBtn) {
                const categoryId = toggleBtn.getAttribute('data-category-id');
                if (categoryId) {
                    toggleCategory(categoryId);
                }
            }
        }
    });

    // Prevent dragging when the toggle button is clicked
    document.addEventListener('mousedown', function(e) {
        if (e.target.classList.contains('toggle-btn') || e.target.closest('.toggle-btn')) {
            e.stopPropagation();
        }
    });
}

// Event handlers for the sidebar buttons
function initSidebarButtons() {
    // Toggle DnD Button
    const toggleDndBtn = document.getElementById('toggle-dnd');
    if (toggleDndBtn) {
        toggleDndBtn.addEventListener('click', toggleDnD);
    }

    // Expand All Button
    const expandAllBtn = document.getElementById('expand-all');
    if (expandAllBtn) {
        expandAllBtn.addEventListener('click', expandAllCategories);
    }

    // Collapse All Button
    const collapseAllBtn = document.getElementById('collapse-all');
    if (collapseAllBtn) {
        collapseAllBtn.addEventListener('click', collapseAllCategories);
    }
}

// Collects the category hierarchy
function collectCategoryData() {
    const data = [];

    // Collect all LI elements with data-category-id
    document.querySelectorAll('li[data-category-id]').forEach(li => {
        const categoryId = li.getAttribute('data-category-id');
        const level = parseInt(li.getAttribute('data-level')) || 0;

        // Find the parent from the UL hierarchy
        let parentId = 'root';
        let parentUl = li.closest('ul');

        // Walk up the hierarchy
        while (parentUl) {
            const parentLi = parentUl.closest('li[data-category-id]');
            if (parentLi) {
                parentId = parentLi.getAttribute('data-category-id');
                break;
            }
            parentUl = parentUl.parentElement.closest('ul');
        }

        data.push(`category[${categoryId}]=${parentId}`);
    });

    return data.join('&');
}

// Each sort sends the whole tree. One waits for the answer to the one before, so that a slow earlier request cannot
// be stored after a later one and bring back the older order.
let categorySorting = Promise.resolve();

function saveCategoryStructure() {
    categorySorting = categorySorting.then(sendCategoryStructure);
}

// Sends the tree as it is now; never rejects, so that the next sort is still sent.
function sendCategoryStructure() {
    const categoriesList = document.getElementById('categories-list');
    if (!categoriesList) {
        return;
    }

    const sortUrl = categoriesList.querySelector('ul')?.getAttribute('data-sort-url');
    const csrfToken = categoriesList.querySelector('ul')?.getAttribute('data-csrf-token');

    if (!sortUrl) {
        return;
    }

    const categoryData = collectCategoryData();

    // Build the FormData for the POST request
    const formData = new FormData();
    formData.append('categories', categoryData);

    return fetch(sortUrl, {
        method: 'POST',
        body: formData,
        headers: {
            'X-CSRFToken': csrfToken,
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(async (response) => {
        if (!response.ok) throw new Error(`Sorting the categories failed with status ${response.status}.`);
        showMessages(await response.text());
    })
    .catch((error) => {
        // The tree shows an order that is not stored: say so and show the stored one again.
        console.error(error);
        showErrorMessage(categoriesList.querySelector('ul').dataset.sortError);
        htmx.ajax('GET', window.location.href, {target: '#categories-list', select: '#categories-list'});
    });
}

// Initializes Sortable for one level
function initSortable(levelId, groupName, handleSelector = '.drag-handle') {
    const element = document.getElementById(levelId);
    if (!element) {
        return;
    }

    // Check if Sortable is already initialized
    if (element.sortable) {
        element.sortable.destroy();
    }

    const sortable = new Sortable(element, {
        animation: 150,
        ghostClass: 'ghost',
        chosenClass: 'chosen',
        handle: handleSelector,
        group: groupName,

        // Event handler for sort changes
        onEnd: function(evt) {
            // Save the structure automatically after sorting
            setTimeout(saveCategoryStructure, 500); // Short delay for a smoother UX
        }
    });

    // Store reference to sortable instance
    element.sortable = sortable;
}

// Wait for DOM to be ready
function initializeWhenReady() {
    // Initialize the toggle buttons
    initToggleButtons();

    // Initialize the sidebar buttons
    initSidebarButtons();

    const toggleBtn = document.getElementById('toggle-dnd');
    toggleBtn?.setAttribute('aria-pressed', String(isDnDEnabled()));
    if (isDnDEnabled()) {
        initAllSortables();
    }
}

// Only initialize once
let initialized = false;

function initializeOnce() {
    if (initialized) {
        return;
    }
    initialized = true;
    initializeWhenReady();
}

// Try different ways to ensure DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeOnce);
} else {
    // DOM is already ready
    initializeOnce();
}

// The sidebar search swaps the list of categories; the new list needs its own Sortables, at once when it is swapped
// in (htmx settles it a moment later, when a drag may have begun). Only a new list: every swap of htmx comes here,
// also one elsewhere on the page (the image browser, which every page loads once it is shown), and setting up the
// same list anew broke off a drag going on.
document.addEventListener('htmx:afterSwap', () => {
    if (isDnDEnabled() && !document.getElementById('level-1')?.sortable) initAllSortables();
});
