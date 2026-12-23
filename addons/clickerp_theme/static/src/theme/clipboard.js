/**
 * Browser hanya menyediakan `navigator.clipboard` di HTTPS dan localhost. Saat dibuka lewat alamat jaringan lokal
 * (http://192.168.x.x), semua tombol salin berakhir dengan error. Cara lama `execCommand("copy")` masih bekerja di sana.
 */
export function copyWithSelection(text) {
    const previous = document.activeElement;
    const area = document.createElement("textarea");
    area.value = text;
    area.readOnly = true;
    area.style.cssText = "position:fixed;top:0;left:0;opacity:0;pointer-events:none;";
    // Di dalam dialog yang terbuka, supaya fokusnya tidak ditolak
    (previous?.closest?.(".modal, .o_dialog") || document.body).append(area);
    try {
        area.select();
        area.setSelectionRange(0, area.value.length);
        if (!document.execCommand("copy")) {
            throw new Error("Browser menolak menyalin teks.");
        }
    } finally {
        area.remove();
        previous?.focus?.({ preventScroll: true });
    }
}

if (!window.navigator.clipboard) {
    Object.defineProperty(window.navigator, "clipboard", {
        configurable: true,
        value: {
            async writeText(text) {
                copyWithSelection(String(text));
            },
            async write(items) {
                const blob = await items[0].getType("text/plain");
                copyWithSelection(typeof blob === "string" ? blob : await blob.text());
            },
        },
    });
    window.ClipboardItem ||= class ClipboardItem {
        constructor(items) {
            this.items = items;
            this.types = Object.keys(items);
        }
        async getType(type) {
            return this.items[type];
        }
    };
}
