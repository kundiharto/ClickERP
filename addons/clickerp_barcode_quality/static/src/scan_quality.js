/** Pemeriksaan mutu di layar pindai: diisi di tempat, lalu kembali memindai atau validasinya dilanjutkan. */
import { patch } from "@web/core/utils/patch";
import { BarcodeApp } from "@clickerp_barcode/js/barcode_app";

const parse = (text) => {
    const raw = String(text ?? "").trim().replace(",", ".");
    return raw === "" ? NaN : Number(raw);
};

patch(BarcodeApp.prototype, {
    setup() {
        super.setup();
        // resume: pilihan backorder yang dilanjutkan sesudah semua terisi; undefined bila dibuka sendiri, bukan dari Validasi
        this.state.qDlg = null; // { resume, values, pictures, error }
        this.state.failDlg = null; // { id, titles, lines, can_quarantine, can_release, reason, backorder, error }
    },
    get qualityLabel() {
        const doc = this.state.doc;
        if (doc.checks_pending) {
            return `Isi Pemeriksaan (${doc.checks_pending})`;
        }
        return doc.checks_failed ? `Pemeriksaan (${doc.checks_failed} gagal)` : "Pemeriksaan";
    },
    onKey(ev) {
        // Selama dialog mutu terbuka, ketikan adalah hasil pemeriksaan, bukan barang yang dipindai.
        if (this.state.qDlg || this.state.failDlg) {
            this.buffer = "";
            return;
        }
        return super.onKey(ev);
    },
    async handleCode(code) {
        if (this.state.qDlg || this.state.failDlg) {
            return; // kamera tetap menyala di belakang dialog
        }
        return super.handleCode(code);
    },
    async validate(backorder) {
        const res = await super.validate(backorder);
        this.qualityStop(res, backorder);
        return res;
    },
    afterScan(res) {
        const done = super.afterScan(res);
        this.qualityStop(res);
        return done;
    },
    qualityStop(res, backorder) {
        if (res?.quality === "pending") {
            this.state.failDlg = null;
            this.state.qDlg = { resume: backorder || null, values: {}, pictures: {}, error: "" };
        } else if (res?.quality === "failed") {
            this.state.qDlg = null;
            this.state.failDlg = { ...res.failed, lines: res.failed.lines.map((l) => ({ ...l, qty: String(l.qty) })), reason: "", backorder: backorder || null, error: "" };
        }
    },
    async openQuality() {
        const d = this.state.doc;
        this.state.busy = true;
        try {
            this.state.doc = await this.call("quality_open", { model: d.model, res_id: d.id });
            this.state.qDlg = { resume: undefined, values: {}, pictures: {}, error: "" };
        } finally {
            this.state.busy = false;
        }
    },
    closeQuality() {
        this.state.qDlg = null;
    },
    closeFail() {
        this.state.failDlg = null;
    },
    reviewFailed() {
        this.state.failDlg = null;
        return this.openQuality();
    },
    checkValue(check) {
        return this.state.qDlg.values[check.id] ?? (check.measure === null ? "" : String(check.measure).replace(".", ","));
    },
    setCheckValue(check, ev) {
        this.state.qDlg.values[check.id] = ev.target.value;
    },
    async setCheckPicture(check, ev) {
        const file = ev.target.files?.[0];
        if (!file) {
            return;
        }
        const dlg = this.state.qDlg;
        const url = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
        dlg.pictures[check.id] = url;
    },
    async fillCheck(check, result) {
        const dlg = this.state.qDlg;
        const d = this.state.doc;
        if (this.state.busy) {
            return;
        }
        const params = { model: d.model, res_id: d.id, check_id: check.id, result };
        if (result === "measure") {
            params.value = parse(this.checkValue(check));
            if (Number.isNaN(params.value)) {
                dlg.error = `Isi hasil ukur “${check.title}” dengan angka.`;
                return;
            }
        }
        if (dlg.pictures[check.id]) {
            params.picture = dlg.pictures[check.id].split(",")[1];
        } else if (result === "pass" && check.type === "picture" && !check.picture) {
            dlg.error = `“${check.title}” perlu foto.`;
            return;
        }
        dlg.error = "";
        this.state.busy = true;
        let res;
        try {
            res = await this.call("quality_fill", params);
        } catch {
            return; // pesan sudah ditampilkan oleh call()
        } finally {
            this.state.busy = false;
        }
        this.state.doc = res.data;
        this.feedback(res);
        delete dlg.values[check.id];
        if (result !== "reset" && !res.data.checks_pending) {
            this.state.qDlg = null;
            if (dlg.resume !== undefined) {
                await this.validate(dlg.resume);
            }
        }
    },
    async settleFailed(action) {
        const dlg = this.state.failDlg;
        const d = this.state.doc;
        if (this.state.busy) {
            return;
        }
        const lines = dlg.lines.map((l) => ({ id: l.id, qty: parse(l.qty) }));
        if (lines.some((l) => Number.isNaN(l.qty))) {
            dlg.error = "Isi jumlah yang gagal dengan angka.";
            return;
        }
        dlg.error = "";
        this.state.busy = true;
        let res;
        try {
            res = await this.call("quality_settle", {
                model: d.model, res_id: d.id, wizard_id: dlg.id, action, lines, reason: dlg.reason, backorder: dlg.backorder,
            });
        } catch {
            return;
        } finally {
            this.state.busy = false;
        }
        this.state.failDlg = null;
        this.state.doc = res.data || this.state.doc;
        this.feedback(res);
        this.qualityStop(res, dlg.backorder);
        if (res.status === "backorder") {
            this.state.backorder = true;
        } else if (res.action) {
            await this.openWindow(res.action);
        } else if (res.redirect) {
            this.openForm(res.redirect.model, res.redirect.id);
        }
    },
});
