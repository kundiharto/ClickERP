import { BaseImportModel } from "@base_import/import_model";
import { patch } from "@web/core/utils/patch";

const SHOWN = 10;

/** Satu kalimat per jenis isian; baris yang banyak diringkas supaya layarnya tetap terbaca. */
export function summarize(warnings) {
    const byLabel = new Map();
    for (const { label, rows } of warnings) {
        byLabel.set(label, [...(byLabel.get(label) || []), ...rows]);
    }
    return [...byLabel].map(([label, rows]) => {
        const shown = rows.slice(0, SHOWN).map(([row, value, name]) => {
            const who = name ? ` (${name})` : "";
            return `baris ${row} "${value}"${who}`;
        });
        const rest = rows.length - shown.length;
        const more = rest ? `, dan ${rest} baris lain` : "";
        const list = shown.join(", ");
        return `${label} tidak sah di ${rows.length} baris: ${list}${more}.`;
    });
}

/** Peringatan isi kontak hanya saat Tes. Tidak menahan apa pun: tombol Impor tetap bekerja seperti biasa. */
patch(BaseImportModel.prototype, {
    async executeImport(isTest = false) {
        const warnings = (this.clickerpRowWarnings = []);
        const result = await super.executeImport(...arguments);
        if (isTest && warnings.length) {
            const failed = result.res.hasError;
            if (!failed) {
                this.importMessages = []; // "Segalanya tampak sah" tidak lagi benar
            }
            this._addMessage("warning", [
                failed
                    ? "Selain itu, isian ini perlu diperiksa:"
                    : "Berkas ini bisa diimpor, tetapi isian di bawah tampaknya keliru. Perbaiki di berkasnya, atau tetap klik Impor.",
                ...summarize(warnings),
                "Nomor baris dihitung dari baris judul, tanpa baris kosong.",
            ]);
        }
        return result;
    },
    async _callImport() {
        const result = await super._callImport(...arguments);
        this.clickerpRowWarnings?.push(...(result.clickerp_row_warnings || []));
        return result;
    },
});
