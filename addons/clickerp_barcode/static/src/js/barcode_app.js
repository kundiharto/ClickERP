/** Aplikasi Barcode ClickERP (Owl 3). Seluruh logika pindai ada di server (clickerp.barcode.service);
 * file ini hanya: menangkap pemindai keyboard-wedge, kamera (BarcodeDetector), umpan balik, dan tampilan. */
import { askAction } from "@clickerp_guide/action_confirm";
import { Component, proxy, onMounted, onWillUnmount, signal, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 3 });
const STATE_LABEL = {
    draft: "Draf", waiting: "Menunggu", confirmed: "Menunggu", assigned: "Siap", done: "Selesai", cancel: "Batal",
    in_progress: "Berjalan", progress: "Berjalan", to_close: "Siap ditutup",
};
const PRINT_KINDS = [
    { key: "product", label: "Produk" },
    { key: "location", label: "Lokasi" },
    { key: "lot", label: "Lot/Serial" },
    { key: "picking", label: "Operasi" },
];
// Pemindai keyboard-wedge mengetik < ~40 ms antar karakter; manusia jauh lebih lambat.
const WEDGE_GAP_MS = 80;
const WEDGE_MIN_LEN = 3;
const WEDGE_AVG_GAP_MS = 50; // rata-rata jeda antar karakter harus < 50 ms agar dianggap pemindai

export function fmtQty(n) {
    return nf.format(n || 0);
}

export class BarcodeApp extends Component {
    static template = "clickerp_barcode.App";
    props = useProps({ ...standardActionServiceProps });
    video = signal.ref();

    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = proxy({
            screen: "home", // home | list | op | count | print
            loading: true,
            busy: false,
            cfg: { gs1: false, sound: true, manual: true, manager: false },
            home: null,
            list: { kind: "", typeId: false, title: "", items: [], search: "" },
            doc: null, // keadaan dokumen dari server
            ctx: {}, // konteks pindai (lokasi, produk menunggu lot, tipe paket)
            fb: { status: "", message: "", n: 0 }, // umpan balik terakhir
            manual: "",
            lineDlg: null, // { line, move, qty }
            backorder: false,
            addDlg: null, // { q, results, qty }
            linkDlg: null, // { code, q, results }
            cam: { on: false, error: "" },
            count: { rows: [], ctx: {}, showExpected: false },
            pasteDlg: null, // { text, problems }
            print: { kind: "product", q: "", results: [], sel: {} },
        });
        this.buffer = "";
        this.lastKeyAt = 0;
        this.firstKeyAt = 0;
        this.audio = null;
        this.camTimer = null;
        this.camStream = null;
        this.camLast = { code: "", at: 0 };
        this.onKey = this.onKey.bind(this);
        onMounted(async () => {
            document.addEventListener("keydown", this.onKey, true);
            try {
                this.state.cfg = await this.call("get_config");
                await this.loadHome();
            } finally {
                this.state.loading = false;
            }
        });
        onWillUnmount(() => {
            document.removeEventListener("keydown", this.onKey, true);
            this.stopCamera();
        });
    }

    // ------------------------------------------------------------ util
    label(state) {
        return STATE_LABEL[state] || state;
    }
    fmt(n) {
        return fmtQty(n);
    }
    pct(move) {
        if (!move.demand) {
            return move.done ? 100 : 0;
        }
        return Math.min(100, Math.round((100 * move.done) / move.demand));
    }
    get printKinds() {
        return PRINT_KINDS;
    }
    get ctxChips() {
        const chips = [];
        const c = this.state.ctx;
        if (c.location_id) {
            chips.push({ key: "location_id", text: "Sumber: " + this.locName(c.location_id) });
        }
        if (c.location_dest_id) {
            chips.push({ key: "location_dest_id", text: "Tujuan: " + this.locName(c.location_dest_id) });
        }
        if (c.product_id) {
            chips.push({ key: "product_id", text: "Menunggu lot/serial" });
        }
        if (c.package_type_id) {
            chips.push({ key: "package_type_id", text: "Tipe paket dipilih" });
        }
        return chips;
    }
    locName(id) {
        const found = this.locNames && this.locNames[id];
        return found || "#" + id;
    }
    rememberLocations(doc) {
        this.locNames = this.locNames || {};
        for (const m of doc?.moves || []) {
            for (const l of m.lines) {
                for (const loc of [l.location, l.location_dest]) {
                    if (loc) {
                        this.locNames[loc.id] = loc.name;
                    }
                }
            }
        }
        for (const loc of [doc?.location, doc?.location_dest]) {
            if (loc) {
                this.locNames[loc.id] = loc.name;
            }
        }
    }
    clearChip(key) {
        delete this.state.ctx[key];
    }

    async call(method, params = {}) {
        try {
            return await rpc(`/clickerp_barcode/rpc/${method}`, params);
        } catch (e) {
            this.notification.add(e?.data?.message || e?.message || "Terjadi kesalahan.", { type: "danger" });
            throw e;
        }
    }

    // ------------------------------------------------------------ umpan balik
    beep(kind) {
        if (!this.state.cfg.sound) {
            return;
        }
        try {
            const AC = window.AudioContext || window.webkitAudioContext;
            if (!AC) {
                return;
            }
            this.audio = this.audio || new AC();
            const tones = {
                ok: [[880, 0.09]],
                warn: [[520, 0.12], [520, 0.12]],
                error: [[180, 0.35]],
            }[kind] || [[300, 0.2]];
            let t = this.audio.currentTime;
            for (const [freq, dur] of tones) {
                const osc = this.audio.createOscillator();
                const gain = this.audio.createGain();
                osc.frequency.value = freq;
                osc.type = kind === "error" ? "sawtooth" : "sine";
                gain.gain.value = 0.15;
                osc.connect(gain);
                gain.connect(this.audio.destination);
                osc.start(t);
                osc.stop(t + dur);
                t += dur + 0.06;
            }
            if (navigator.vibrate) {
                navigator.vibrate(kind === "error" ? [200, 80, 200] : 60);
            }
        } catch {
            // bunyi bersifat tambahan; jangan ganggu alur kerja
        }
    }
    feedback(res) {
        const status = res.status === "need_lot" ? "warning" : res.status;
        const n = this.state.fb.n + 1;
        this.state.fb = { status, message: res.message || "", n };
        this.beep(res.sound || (status === "ok" ? "ok" : "error"));
        if (status === "unknown") {
            return; // tetap tampil sampai pindaian berikutnya atau ditutup, supaya kodenya sempat dibaca
        }
        setTimeout(() => {
            if (this.state.fb.n === n) {
                this.state.fb.status = "";
            }
        }, 1800);
    }

    closeFeedback() {
        this.state.fb = { status: "", message: "", n: this.state.fb.n + 1 };
    }

    leaveUnknown() {
        if (this.state.fb.status === "unknown") {
            this.closeFeedback();
        }
    }

    // ------------------------------------------------------------ pemindai
    onKey(ev) {
        if (this.state.pasteDlg || this.windowOpen || ev.ctrlKey || ev.metaKey || ev.altKey) {
            return;
        }
        const tag = ev.target?.tagName;
        const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
        const now = Date.now();
        if (ev.key === "Enter") {
            const code = this.buffer;
            this.buffer = "";
            const avgGap = code.length > 1 ? (this.lastKeyAt - this.firstKeyAt) / (code.length - 1) : Infinity;
            if (code.length >= WEDGE_MIN_LEN && now - this.lastKeyAt < WEDGE_GAP_MS * 3 && avgGap <= WEDGE_AVG_GAP_MS) {
                // hasil pemindaian cepat: ambil alih (juga bila fokus ada di kolom masukan)
                ev.preventDefault();
                ev.stopPropagation();
                if (typing) {
                    ev.target.value = "";
                    this.state.manual = "";
                }
                this.handleCode(code);
            }
            return;
        }
        if (ev.key.length !== 1) {
            return;
        }
        if (now - this.lastKeyAt > WEDGE_GAP_MS || !this.buffer) {
            this.buffer = "";
            this.firstKeyAt = now;
        }
        this.buffer += ev.key;
        this.lastKeyAt = now;
    }
    onManualInput(ev) {
        this.state.manual = ev.target.value;
    }
    onManualKey(ev) {
        // Enter dari ketikan manual (lambat). Pindaian cepat sudah ditangani onKey.
        if (ev.key === "Enter" && this.state.manual.trim()) {
            const code = this.state.manual.trim();
            this.state.manual = "";
            ev.target.value = "";
            this.handleCode(code);
        }
    }
    submitManual() {
        const code = this.state.manual.trim();
        if (code) {
            this.state.manual = "";
            this.handleCode(code);
        }
    }
    async handleCode(code) {
        if (this.state.busy || this.windowOpen) {
            return;
        }
        this.state.busy = true;
        try {
            const s = this.state;
            if (s.screen === "op" && s.doc) {
                const res = await this.call("scan", { model: s.doc.model, res_id: s.doc.id, barcode: code, ctx: { ...s.ctx } });
                this.afterScan(res);
                if (res.status === "unknown") {
                    await this.offerLink(code);
                }
            } else if (s.screen === "count") {
                const res = await this.call("count_scan", { barcode: code, ctx: { ...s.count.ctx } });
                s.count.ctx = res.ctx || {};
                s.count.rows = res.rows || [];
                this.feedback(res);
                if (res.status === "unknown") {
                    await this.offerLink(code);
                }
            } else {
                await this.homeScan(code);
            }
        } catch {
            this.feedback({ status: "error", message: "Gagal menghubungi server.", sound: "error" });
        } finally {
            this.state.busy = false;
        }
    }
    afterScan(res) {
        const s = this.state;
        if (res.status === "redirect") {
            this.feedback({ status: "ok", message: res.message, sound: "ok" });
            const r = res.redirect || {};
            if (r.type === "menu") {
                return this.goHome();
            }
            if (r.model && r.id) {
                if (r.type === "form") {
                    return this.openForm(r.model, r.id);
                }
                return this.openDoc(r.model, r.id);
            }
            return;
        }
        s.ctx = res.ctx || {};
        if (res.data) {
            s.doc = res.data;
            this.rememberLocations(res.data);
        }
        this.feedback(res);
        if (res.status === "backorder") {
            s.backorder = true;
        } else if (res.action) {
            return this.openWindow(res.action);
        }
    }
    async homeScan(code) {
        const res = await this.call("resolve", { barcode: code });
        if (res.type === "document") {
            this.feedback({ status: "ok", message: res.name, sound: "ok" });
            return this.openDoc(res.model, res.id);
        }
        if (res.type === "picking_type") {
            this.feedback({ status: "ok", message: res.picking_type.name, sound: "ok" });
            return this.openList("picking", res.picking_type.id, res.picking_type.name);
        }
        if (res.type === "unknown") {
            this.feedback({ status: "unknown", message: `Kode "${code}" tidak dikenal.`, sound: "error" });
            return this.offerRegister(code, res);
        }
        this.feedback({ status: "warning", message: "Buka dokumen operasi dulu, lalu pindai barang.", sound: "warn" });
    }

    // ------------------------------------------------------------ kamera
    get cameraSupported() {
        return "BarcodeDetector" in window && !!navigator.mediaDevices?.getUserMedia;
    }
    async toggleCamera() {
        if (this.state.cam.on) {
            return this.stopCamera();
        }
        this.state.cam.error = "";
        if (!this.cameraSupported) {
            this.state.cam.error = "Kamera/BarcodeDetector tidak tersedia di peramban ini. Gunakan pemindai atau ketik manual.";
            return;
        }
        try {
            this.camStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
            this.state.cam.on = true;
            await new Promise((r) => setTimeout(r, 0));
            const video = this.video();
            if (video) {
                video.srcObject = this.camStream;
                await video.play();
            }
            const detector = new window.BarcodeDetector();
            this.camTimer = setInterval(async () => {
                const v = this.video();
                if (!v || v.readyState < 2 || this.state.busy) {
                    return;
                }
                try {
                    const found = await detector.detect(v);
                    const code = found?.[0]?.rawValue;
                    const now = Date.now();
                    if (code && (code !== this.camLast.code || now - this.camLast.at > 2000)) {
                        this.camLast = { code, at: now };
                        this.handleCode(code);
                    }
                } catch {
                    // bingkai gagal dibaca; coba lagi pada putaran berikutnya
                }
            }, 300);
        } catch (e) {
            this.state.cam.error = "Kamera tidak dapat dibuka: " + (e?.message || e);
            this.stopCamera();
        }
    }
    stopCamera() {
        if (this.camTimer) {
            clearInterval(this.camTimer);
            this.camTimer = null;
        }
        if (this.camStream) {
            this.camStream.getTracks().forEach((t) => t.stop());
            this.camStream = null;
        }
        if (this.state?.cam) {
            this.state.cam.on = false;
        }
    }

    // ------------------------------------------------------------ navigasi
    async loadHome() {
        this.state.home = await this.call("get_home");
        this.state.cfg = this.state.home.config;
    }
    async goHome() {
        this.leaveUnknown();
        this.stopCamera();
        this.state.screen = "home";
        this.state.doc = null;
        this.state.ctx = {};
        this.state.backorder = false;
        await this.loadHome();
    }
    async openList(kind, typeId, title) {
        this.leaveUnknown();
        this.state.list = { kind, typeId: typeId || false, title, items: [], search: "" };
        this.state.screen = "list";
        await this.reloadList();
    }
    async reloadList() {
        const l = this.state.list;
        l.items = await this.call("list_documents", { kind: l.kind, type_id: l.typeId, search: l.search });
    }
    onListSearch(ev) {
        this.state.list.search = ev.target.value;
        clearTimeout(this.listTimer);
        this.listTimer = setTimeout(() => this.reloadList(), 300);
    }
    async openDoc(model, id) {
        const doc = await this.call("get_document", { model, res_id: id });
        this.state.doc = doc;
        this.state.ctx = {};
        this.state.screen = "op";
        this.rememberLocations(doc);
        this.state.fb = { status: "", message: "", n: this.state.fb.n };
    }
    /** Pertanyaan validasi dijawab di atas layar pindai. Selama terbuka, ketikan milik jendelanya, bukan barang yang dipindai. */
    async openWindow(action) {
        this.windowOpen = true;
        const release = () => {
            this.windowOpen = false;
            if (this.state.screen === "op" && this.state.doc) {
                return this.refreshDoc();
            }
        };
        try {
            await this.action.doAction(action, { onClose: release });
        } catch (error) {
            this.windowOpen = false;
            throw error;
        }
    }
    openForm(model, id) {
        this.stopCamera();
        this.action.doAction({ type: "ir.actions.act_window", res_model: model, res_id: id, views: [[false, "form"]], target: "current" });
    }
    backFromOp() {
        this.stopCamera();
        if (this.state.list.kind) {
            this.state.screen = "list";
            this.reloadList();
        } else {
            this.goHome();
        }
    }
    async openCount() {
        this.state.screen = "count";
        const res = await this.call("count_get", {});
        this.state.count = { rows: res.rows, ctx: {}, showExpected: false };
    }
    openPrint() {
        this.state.screen = "print";
        this.searchPrint();
    }
    // ------------------------------------------------------------ operasi
    async refreshDoc() {
        const d = this.state.doc;
        this.state.doc = await this.call("get_document", { model: d.model, res_id: d.id });
        this.rememberLocations(this.state.doc);
    }
    async validate(backorder) {
        const d = this.state.doc;
        this.state.busy = true;
        try {
            const res = await this.call("validate", { model: d.model, res_id: d.id, backorder: backorder || null });
            this.state.backorder = false;
            if (res.data) {
                this.state.doc = res.data;
            }
            this.feedback(res);
            if (res.status === "backorder") {
                this.state.backorder = true;
            } else if (res.action) {
                this.openWindow(res.action);
            } else if (res.redirect) {
                this.openForm(res.redirect.model, res.redirect.id);
            }
            return res;
        } finally {
            this.state.busy = false;
        }
    }
    async cancelDoc() {
        const d = this.state.doc;
        const plain = { purpose: `Membatalkan ${d.name}.`, confirm: "Ya, Batalkan Dokumen" };
        await askAction(this, { model: d.model, name: "action_cancel", ids: [d.id], label: "Batalkan", plain }, async () => {
            const res = await this.call("cancel", { model: d.model, res_id: d.id });
            if (res.data) {
                this.state.doc = res.data;
            }
            this.feedback(res);
        });
    }
    async putInPack() {
        const d = this.state.doc;
        const res = await this.call("put_in_pack", { model: d.model, res_id: d.id, ctx: { ...this.state.ctx } });
        this.state.ctx = res.ctx || {};
        if (res.data) {
            this.state.doc = res.data;
        }
        this.feedback(res);
        if (res.redirect) {
            this.openForm(res.redirect.model, res.redirect.id);
        }
    }
    async printDoc() {
        const d = this.state.doc;
        if (d.model !== "stock.picking") {
            return;
        }
        this.action.doAction(await this.call("print_action", { kind: "picking", ids: [d.id] }));
    }
    // --- baris
    editLine(move, line) {
        this.state.lineDlg = { move, line, qty: String(line.quantity), lot: line.lot };
    }
    bgClose(ev, key) {
        if (ev.target === ev.currentTarget) {
            this.state[key] = null;
        }
    }
    setLineQty(ev) {
        this.state.lineDlg.qty = ev.target.value;
    }
    setLineLot(ev) {
        this.state.lineDlg.lot = ev.target.value;
    }
    setAddQty(ev) {
        this.state.addDlg.qty = ev.target.value;
    }
    setAddLot(ev) {
        this.state.addDlg.lot = ev.target.value;
    }
    // Kode belum dikenal → tautkan ke produk yang sudah ada (hanya bila pengguna boleh mengubah produk).
    async offerLink(code) {
        const res = await this.call("resolve", { barcode: code });
        if (res.type === "unknown") {
            this.offerRegister(code, res);
        }
    }
    // Yang boleh mengubah produk langsung menautkan; yang lain meminta didaftarkan.
    offerRegister(code, res) {
        if (res.can_link) {
            this.state.linkDlg = { code, q: "", results: [] };
        } else if (this.state.fb.status === "unknown") {
            this.state.fb.ask = code;
        }
    }
    async requestBarcode() {
        const barcode = this.state.fb.ask;
        const doc = this.state.screen === "op" ? this.state.doc : null;
        if (!barcode || this.state.busy) {
            return;
        }
        this.state.busy = true;
        try {
            this.feedback(await this.call("request_barcode", { barcode, model: doc?.model, res_id: doc?.id }));
        } finally {
            this.state.busy = false;
        }
    }
    async onLinkSearch(ev) {
        const dlg = this.state.linkDlg;
        dlg.q = ev.target.value;
        dlg.results = dlg.q.length >= 2 ? await this.call("search_products", { query: dlg.q }) : [];
    }
    async linkProduct(p) {
        const code = this.state.linkDlg.code;
        await this.call("link_barcode", { barcode: code, product_id: p.id });
        this.state.linkDlg = null;
        this.feedback({ status: "ok", message: `Kode "${code}" ditautkan ke ${p.name}.`, sound: "ok" });
        if (this.state.screen !== "home") {
            await this.handleCode(code);
        }
    }
    closeLink() {
        this.state.linkDlg = null;
    }
    closeAdd() {
        this.state.addDlg = null;
    }
    closeBackorder() {
        this.state.backorder = false;
    }
    closeLineDlg() {
        this.state.lineDlg = null;
    }
    bump(delta) {
        const dlg = this.state.lineDlg;
        dlg.qty = String(Math.max(0, (parseFloat(dlg.qty) || 0) + delta));
    }
    async saveLine() {
        const dlg = this.state.lineDlg;
        const d = this.state.doc;
        const vals = { quantity: parseFloat(dlg.qty) || 0 };
        if (dlg.move.product.tracking !== "none" && !dlg.line.lot_id) {
            vals.lot_name = dlg.lot || false;
        }
        try {
            const res = await this.call("update_line", { model: d.model, res_id: d.id, line_id: dlg.line.id, vals });
            this.state.doc = res.data;
            this.state.lineDlg = null;
        } catch {
            // pesan sudah ditampilkan oleh call()
        }
    }
    async deleteLine() {
        const dlg = this.state.lineDlg;
        const d = this.state.doc;
        const res = await this.call("delete_line", { model: d.model, res_id: d.id, line_id: dlg.line.id });
        this.state.doc = res.data;
        this.state.lineDlg = null;
    }
    // --- tambah produk manual
    openAdd() {
        this.state.addDlg = { q: "", results: [], qty: "1", lot: "" };
    }
    async onAddSearch(ev) {
        const dlg = this.state.addDlg;
        dlg.q = ev.target.value;
        dlg.results = dlg.q.length >= 2 ? await this.call("search_products", { query: dlg.q }) : [];
    }
    async addProduct(p) {
        const dlg = this.state.addDlg;
        const d = this.state.doc;
        const res = await this.call("add_product", {
            model: d.model, res_id: d.id, product_id: p.id, qty: parseFloat(dlg.qty) || 1,
            lot_name: dlg.lot || null, ctx: { ...this.state.ctx },
        });
        this.afterScan(res);
        if (res.status !== "need_lot") {
            this.state.addDlg = null;
        }
    }
    // ------------------------------------------------------------ hitung stok
    openPaste() {
        this.state.pasteDlg = { text: "", problems: [], busy: false };
    }
    closePaste() {
        this.state.pasteDlg = null;
    }
    async submitPaste() {
        const dlg = this.state.pasteDlg;
        if (!dlg || dlg.busy) {
            return; // klik ganda tidak boleh menghitung dua kali
        }
        dlg.busy = true;
        let res;
        try {
            res = await this.call("count_paste", { text: dlg.text, ctx: { ...this.state.count.ctx } });
        } finally {
            dlg.busy = false;
        }
        this.state.count.ctx = res.ctx || {};
        this.state.count.rows = res.rows || [];
        this.feedback(res);
        if (res.problems.length) {
            // yang sudah dihitung tidak boleh terkirim dua kali: sisakan hanya baris yang bermasalah
            dlg.problems = res.problems;
            dlg.text = res.retry;
        } else {
            this.closePaste();
        }
    }
    async countSet(row) {
        const v = window.prompt(`Jumlah terhitung untuk ${row.product.name}:`, String(row.counted));
        if (v === null) {
            return;
        }
        const res = await this.call("count_set", { quant_id: row.id, qty: parseFloat(v) || 0 });
        this.state.count.rows = res.rows;
    }
    async countDiscardAll() {
        const ids = this.state.count.rows.map((r) => r.id);
        if (!ids.length) {
            return;
        }
        const plain = {
            purpose: this.state.cfg.manager
                ? "Membuang semua hitungan yang belum diterapkan, termasuk hitungan rekan. Stoknya tidak berubah."
                : "Membuang hitungan Anda yang belum diterapkan. Stoknya tidak berubah.",
            undo: "Barangnya harus dihitung lagi.",
            confirm: "Ya, Buang Hitungan",
        };
        await askAction(this, { label: "Buang Hitungan", plain }, async () => {
            const res = await this.call("count_discard", { quant_ids: ids });
            this.state.count.rows = res.rows;
            this.feedback(res);
        });
    }
    async countApply() {
        const rows = this.state.count.rows;
        if (!rows.length) {
            return;
        }
        const ids = rows.map((r) => r.id);
        const plain = { purpose: `Menerapkan ${rows.length} hitungan menjadi penyesuaian stok.`, confirm: "Ya, Terapkan Hitungan" };
        await askAction(this, { model: "stock.quant", name: "action_apply_inventory", ids, label: "Terapkan Hitungan", plain }, async () => {
            const res = await this.call("count_apply", { quant_ids: ids });
            this.state.count.rows = res.rows;
            this.feedback(res);
        });
    }
    toggleExpected() {
        this.state.count.showExpected = !this.state.count.showExpected;
    }
    // ------------------------------------------------------------ cetak
    setPrintKind(kind) {
        this.state.print = { kind, q: "", results: [], sel: {} };
        this.searchPrint();
    }
    async onPrintSearch(ev) {
        this.state.print.q = ev.target.value;
        clearTimeout(this.printTimer);
        this.printTimer = setTimeout(() => this.searchPrint(), 300);
    }
    async searchPrint() {
        const p = this.state.print;
        p.results = await this.call("search_records", { kind: p.kind, query: p.q });
    }
    togglePrint(id) {
        const sel = this.state.print.sel;
        if (sel[id]) {
            delete sel[id];
        } else {
            sel[id] = true;
        }
    }
    get printCount() {
        return Object.keys(this.state.print.sel).length;
    }
    async doPrint() {
        const p = this.state.print;
        const ids = Object.keys(p.sel).map(Number);
        if (!ids.length) {
            return;
        }
        this.action.doAction(await this.call("print_action", { kind: p.kind, ids }));
    }
}

registry.category("actions").add("clickerp_barcode.main", BarcodeApp);
