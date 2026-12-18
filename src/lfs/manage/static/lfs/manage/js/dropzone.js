// Upload zones: every file input of the management sits in a zone (manage/snippets/dropzone.html) on which files can be
// dropped or which opens the file dialog when clicked; Enter or Space on the input, which keeps the keyboard focus,
// does the same. Dropped files go into the input as if they had been chosen, so the form, its Upload or Save button and
// the save pill work as before; an input marked data-upload-on-select submits its form as soon as it has files. The
// zone shows the chosen names, and for a single image a preview. It refuses files the input does not accept and, on an
// input for one file, more than one file.

// Whether the file matches the input's accept attribute: extensions (".pdf"), types ("image/png") or groups ("image/*").
function dropzoneAccepts(input, file) {
    const tokens = input.accept.split(',').map((token) => token.trim().toLowerCase()).filter(Boolean);
    if (!tokens.length) return true;
    const name = file.name.toLowerCase();
    const type = (file.type || '').toLowerCase();
    return tokens.some((token) => {
        if (token.startsWith('.')) return name.endsWith(token);
        if (token.endsWith('/*')) return type.startsWith(token.slice(0, -1));
        return type === token;
    });
}

function draggingFiles(event) {
    return event.dataTransfer && [...event.dataTransfer.types].includes('Files');
}

// Shows the input's files in the zone and clears its message.
function showDropzoneFiles(zone, input) {
    const files = [...input.files];
    zone.querySelector('.lfs-dropzone-files').textContent = files.map((file) => file.name).join(', ');
    zone.querySelector('.lfs-dropzone-message').textContent = '';
    const preview = zone.querySelector('.lfs-dropzone-preview');
    if (preview.src) URL.revokeObjectURL(preview.src);
    const image = !input.multiple && files.length === 1 && files[0].type.startsWith('image/');
    if (image) preview.src = URL.createObjectURL(files[0]);
    else preview.removeAttribute('src');
    preview.hidden = !image;
}

function setUpDropzone(input, template) {
    const zone = template.content.firstElementChild.cloneNode(true);
    const texts = template.dataset;
    const message = zone.querySelector('.lfs-dropzone-message');
    zone.querySelector('.lfs-dropzone-text').textContent = input.multiple ? texts.textMultiple : texts.textSingle;
    // A field shown with errors: Bootstrap shows the error below a sibling marked invalid.
    zone.classList.toggle('is-invalid', input.classList.contains('is-invalid'));
    input.before(zone);
    zone.prepend(input);
    input.classList.add('visually-hidden');

    input.addEventListener('change', () => {
        showDropzoneFiles(zone, input);
        // An upload without a button (manage/snippets/upload_files.html) sends the files at once.
        if (input.hasAttribute('data-upload-on-select') && input.files.length) input.form.requestSubmit();
    });
    // A reset form (the image library after an upload) empties the input after the event.
    input.form?.addEventListener('reset', () => setTimeout(() => showDropzoneFiles(zone, input)));

    for (const type of ['dragenter', 'dragover']) {
        zone.addEventListener(type, (event) => {
            if (!draggingFiles(event)) return;
            event.preventDefault();
            event.dataTransfer.dropEffect = 'copy';
            zone.classList.add('is-dragover');
        });
    }
    zone.addEventListener('dragleave', (event) => {
        if (!zone.contains(event.relatedTarget)) zone.classList.remove('is-dragover');
    });
    zone.addEventListener('drop', (event) => {
        if (!draggingFiles(event)) return;
        event.preventDefault();
        zone.classList.remove('is-dragover');
        const dropped = [...event.dataTransfer.files];
        if (!input.multiple && dropped.length > 1) {
            message.textContent = texts.tooMany;
            return;
        }
        const taken = dropped.filter((file) => dropzoneAccepts(input, file));
        const refused = dropped.filter((file) => !dropzoneAccepts(input, file));
        if (taken.length) {
            const transfer = new DataTransfer();
            taken.forEach((file) => transfer.items.add(file));
            input.files = transfer.files;
            // As after choosing in the dialog: the zone shows the names, the save pill sees the change.
            input.dispatchEvent(new Event('change', {bubbles: true}));
        }
        if (refused.length) message.textContent = `${texts.refused} ${refused.map((file) => file.name).join(', ')}`;
    });
}

// The file inputs of the page and of content loaded later by htmx.
htmx.onLoad((root) => {
    const template = document.getElementById('lfs-dropzone-template');
    const inputs = root.matches?.('input[type="file"]') ? [root] : root.querySelectorAll?.('input[type="file"]') || [];
    for (const input of inputs) {
        if (!input.closest('.lfs-dropzone')) setUpDropzone(input, template);
    }
});

// Files dropped beside a zone would make the browser leave the page and open them.
for (const type of ['dragover', 'drop']) {
    document.addEventListener(type, (event) => {
        if (!draggingFiles(event) || event.target.closest?.('.lfs-dropzone')) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = 'none';
    });
}
