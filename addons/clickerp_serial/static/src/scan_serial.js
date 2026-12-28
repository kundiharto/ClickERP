/** Barang tanpa nomor seri di layar pindai: alasannya dipilih di tempat, lalu kembali memindai. */
import { patch } from "@web/core/utils/patch";
import { BarcodeApp } from "@clickerp_barcode/js/barcode_app";

patch(BarcodeApp.prototype, {
    setup() {
        super.setup();
        this.state.snDlg = null; // { product_id, line_id, name, reason, note, error }
    },
    /** Barang yang nomornya sedang ditunggu, bila boleh dilewati. */
    get serialWaiting() {
        const doc = this.state.doc;
        const id = this.state.ctx?.product_id;
        if (!doc?.serial_may_skip || !id) {
            return null;
        }
        const move = (doc.moves || []).find((m) => m.product.id === id);
        return { product_id: id, name: move?.product.name || "" };
    },
    onKey(ev) {
        if (this.state.snDlg) {
            this.buffer = "";
            return; // ketikan adalah keterangan, bukan pindaian
        }
        return super.onKey(ev);
    },
    async handleCode(code) {
        if (this.state.snDlg) {
            return;
        }
        return super.handleCode(code);
    },
    openSkip(item) {
        this.state.lineDlg = null;
        this.state.snDlg = { line_id: false, ...item, reason: "", note: "", error: "" };
    },
    closeSkip() {
        this.state.snDlg = null;
    },
    setSkipNote(ev) {
        this.state.snDlg.note = ev.target.value;
    },
    async chooseSkip(reason) {
        const dlg = this.state.snDlg;
        dlg.reason = reason;
        if (reason === "other" && !dlg.note.trim()) {
            dlg.error = "";
            return; // menunggu keterangannya
        }
        const d = this.state.doc;
        let res;
        try {
            res = await this.call("serial_skip", {
                model: d.model, res_id: d.id, product_id: dlg.product_id, reason, note: dlg.note, ctx: { ...this.state.ctx }, line_id: dlg.line_id || false,
            });
        } catch {
            this.state.snDlg = null; // pesannya sudah tampil; kembali ke layar pindai
            return;
        }
        this.state.snDlg = null;
        this.afterScan(res);
    },
});
