import { patch } from "@web/core/utils/patch";
import { uuid } from "@web/core/utils/strings";
import { Record } from "@web/model/relational_model/record";

/**
 * Setiap data baru mendapat satu kunci, dari simpan pertama sampai server memberi ID. Bila jawaban server hilang karena koneksi putus, simpan ulang
 * (oleh pengguna atau antrean luring) membawa kunci yang sama, dan server mengembalikan data yang sudah tersimpan (models/web_save.py).
 */
patch(Record.prototype, {
    get context() {
        const context = super.context;
        return this._saveKey ? { ...context, clickerp_save_key: this._saveKey } : context;
    },

    async _save() {
        if (!this.resId) {
            this._saveKey ??= uuid();
        }
        try {
            return await super._save(...arguments);
        } finally {
            if (this.resId) {
                this._saveKey = undefined;
            }
        }
    },
});
