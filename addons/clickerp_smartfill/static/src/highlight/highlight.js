import { patch } from "@web/core/utils/patch";
import { Field } from "@web/views/fields/field";
import { ListRenderer } from "@web/views/list/list_renderer";

const cache = new Map();

function zfMeta(record) {
    const raw = record && record.data && record.data.zf_meta;
    if (!raw || typeof raw !== "string") {
        return null;
    }
    if (!cache.has(raw)) {
        try {
            cache.set(raw, JSON.parse(raw));
        } catch {
            cache.set(raw, null);
        }
        if (cache.size > 200) {
            cache.delete(cache.keys().next().value);
        }
    }
    return cache.get(raw);
}

/**
 * Sorot isian yang diisi otomatis: keyakinan rendah = kuning bergaris putus ("perlu dicek"),
 * lainnya = garis biru tipis di kiri. Hanya tampil bila form memuat field `zf_meta` (tak terlihat).
 * Mengubah isian secara manual menghapus catatannya di server, sehingga sorotan hilang sendiri.
 */
patch(Field.prototype, {
    get classNames() {
        const classNames = super.classNames;
        const meta = zfMeta(this.props.record);
        const entry = meta && meta[this.props.name];
        if (entry) {
            classNames.o_zf_auto = true;
            classNames.o_zf_low = entry.confidence === "low";
        }
        return classNames;
    },
});

// Sel daftar mode baca (tanpa komponen Field): sorot sel berkeyakinan rendah.
patch(ListRenderer.prototype, {
    getCellClass(column, record) {
        let cls = super.getCellClass(...arguments);
        const meta = zfMeta(record);
        const entry = meta && column && meta[column.name];
        if (entry && entry.confidence === "low") {
            cls = `${cls || ""} o_zf_low`;
        }
        return cls;
    },
});
