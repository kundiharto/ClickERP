import { askAction } from "@clickerp_guide/action_confirm";
import { Component, proxy, markup, onMounted, onWillUnmount, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const WO = "mrp.workorder";
const LS_WC = "clickerp_sf_workcenters";
const LS_OPS = "clickerp_sf_operators";
const LS_ACTIVE = "clickerp_sf_active_operator";
const MO_STATE = { confirmed: "Dikonfirmasi", progress: "Sedang Berjalan", to_close: "Siap Ditutup" };
const WO_STATE = { ready: "Siap", progress: "Berjalan", blocked: "Terblokir", done: "Selesai", cancel: "Batal" };

function pad(n) {
    return String(n).padStart(2, "0");
}
export function formatClock(seconds) {
    const s = Math.max(0, Math.floor(seconds));
    return `${pad(Math.floor(s / 3600))}:${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
}
function load(key, fallback) {
    try {
        const v = JSON.parse(window.localStorage.getItem(key));
        return v === null || v === undefined ? fallback : v;
    } catch {
        return fallback;
    }
}
function save(key, value) {
    window.localStorage.setItem(key, JSON.stringify(value));
}

export class ShopFloor extends Component {
    static template = "clickerp_mrp_shopfloor.ShopFloor";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = proxy({
            loading: true,
            tab: "overview", // overview | mine | <id work center>
            activeWcs: load(LS_WC, []),
            workcenters: [],
            cards: [],
            overview: [],
            caps: { maintenance: false, quality: false },
            search: "",
            onlyReady: true,
            employees: [],
            operatorIds: load(LS_OPS, []),
            operatorId: load(LS_ACTIVE, null),
            pins: {},
            losses: [],
            now: Date.now(),
            busy: false,
            // dialog
            dlgWc: false,
            wcPick: [],
            dlgOps: false,
            opPick: [],
            pinFor: null,
            pinInput: "",
            step: null, // { card, step, html, value, note, photo }
            menuFor: null,
            menuDown: false,
            noteDlg: null, // { kind, card, text, loss }
            image: null,
            fm: null, // dialog formulir tambahan
        });
        onMounted(async () => {
            this.timer = setInterval(() => (this.state.now = Date.now()), 1000);
            this.poll = setInterval(() => {
                const s = this.state;
                if (!s.step && !s.dlgWc && !s.dlgOps && !s.pinFor && !s.noteDlg && !s.busy) {
                    this.load();
                }
            }, 30000);
            const [employees, losses] = await Promise.all([
                this.orm.call(WO, "sf_employees", []),
                this.orm.call(WO, "sf_losses", []),
            ]);
            this.state.employees = employees;
            this.state.losses = losses;
            await this.load();
            if (!this.state.activeWcs.length && this.state.workcenters.length) {
                this.openWcDialog();
            }
        });
        onWillUnmount(() => {
            clearInterval(this.timer);
            clearInterval(this.poll);
        });
    }

    // ---------- data ----------
    async load() {
        this.state.loading = true;
        try {
            const data = await this.orm.call(WO, "sf_board", [], {
                employee_id: this.state.operatorId || false,
                search: this.state.search,
                only_ready: this.state.onlyReady,
            });
            this.state.workcenters = data.workcenters;
            this.state.cards = data.cards;
            this.state.overview = data.overview;
            this.state.caps = data.capabilities;
            // buang tab work center yang sudah tidak ada
            this.state.activeWcs = this.state.activeWcs.filter((id) => data.workcenters.some((w) => w.id === id));
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.loading = false;
        }
    }
    fail(e) {
        this.notification.add(e?.data?.message || e?.message || "Terjadi kesalahan.", { type: "danger" });
    }
    async call(method, id, args = [], model = WO) {
        this.state.busy = true;
        try {
            const res = await this.orm.call(model, method, [[id], ...args]);
            await this.load();
            return res;
        } catch (e) {
            this.fail(e);
            return null;
        } finally {
            this.state.busy = false;
        }
    }

    // ---------- tab ----------
    get tabs() {
        return this.state.activeWcs
            .map((id) => this.state.workcenters.find((w) => w.id === id))
            .filter(Boolean);
    }
    get tabWc() {
        return typeof this.state.tab === "number" ? this.state.workcenters.find((w) => w.id === this.state.tab) : null;
    }
    selectTab(t) {
        this.state.tab = t;
        this.state.menuFor = null;
    }
    get isWc() {
        return typeof this.state.tab === "number";
    }
    gotoWo(w) {
        if (w.state !== "done" && w.state !== "cancel") {
            this.gotoWc(w.workcenter_id);
        }
    }
    get keys() {
        return ["1", "2", "3", "4", "5", "6", "7", "8", "9", "del", "0", "ok"];
    }
    get pinMask() {
        return "•".repeat(this.state.pinInput.length);
    }
    press(k) {
        if (k === "ok") {
            return this.confirmPin();
        }
        return this.keypad(k);
    }
    get wcCards() {
        const id = this.state.tab;
        return this.state.cards.filter((c) => c.workcenter_id === id && c.board);
    }
    get mineCards() {
        return this.state.cards.filter((c) => c.mine);
    }
    onSearchInput(ev) {
        this.state.search = ev.target.value;
    }
    async onSearchKey(ev) {
        if (ev.key !== "Enter") {
            return;
        }
        const code = this.state.search.trim();
        const wc = code && this.state.workcenters.find((w) => w.barcode && w.barcode === code);
        if (wc) {
            // pindai barcode work center
            if (!this.state.activeWcs.includes(wc.id)) {
                this.state.activeWcs = [...this.state.activeWcs, wc.id];
                save(LS_WC, this.state.activeWcs);
            }
            this.state.search = "";
            this.state.tab = wc.id;
        } else if (code) {
            this.state.tab = "overview";
        }
        await this.load();
    }
    async clearSearch() {
        this.state.search = "";
        await this.load();
    }
    async toggleReady() {
        this.state.onlyReady = !this.state.onlyReady;
        await this.load();
    }

    // ---------- work center aktif ----------
    openWcDialog() {
        this.state.wcPick = [...this.state.activeWcs];
        this.state.dlgWc = true;
    }
    toggleWcPick(id) {
        const p = this.state.wcPick;
        this.state.wcPick = p.includes(id) ? p.filter((x) => x !== id) : [...p, id];
    }
    confirmWc() {
        this.state.activeWcs = this.state.wcPick;
        save(LS_WC, this.state.activeWcs);
        this.state.dlgWc = false;
        if (typeof this.state.tab === "number" && !this.state.activeWcs.includes(this.state.tab)) {
            this.state.tab = "overview";
        }
    }
    closeWcDialog() {
        this.state.dlgWc = false;
    }
    gotoWc(wcId) {
        if (!this.state.activeWcs.includes(wcId)) {
            this.state.activeWcs = [...this.state.activeWcs, wcId];
            save(LS_WC, this.state.activeWcs);
        }
        this.state.tab = wcId;
    }

    // ---------- operator ----------
    get operators() {
        return this.state.operatorIds
            .map((id) => this.state.employees.find((e) => e.id === id))
            .filter(Boolean);
    }
    get operator() {
        return this.state.employees.find((e) => e.id === this.state.operatorId) || null;
    }
    initials(name) {
        return name
            .split(" ")
            .filter(Boolean)
            .slice(0, 2)
            .map((p) => p[0].toUpperCase())
            .join("");
    }
    openOpsDialog() {
        this.state.opPick = [...this.state.operatorIds];
        this.state.dlgOps = true;
    }
    toggleOpPick(id) {
        const p = this.state.opPick;
        this.state.opPick = p.includes(id) ? p.filter((x) => x !== id) : [...p, id];
    }
    confirmOps() {
        this.state.operatorIds = this.state.opPick;
        save(LS_OPS, this.state.operatorIds);
        if (this.state.operatorId && !this.state.operatorIds.includes(this.state.operatorId)) {
            this.setActive(null);
        }
        this.state.dlgOps = false;
    }
    closeOpsDialog() {
        this.state.dlgOps = false;
    }
    setActive(id) {
        this.state.operatorId = id;
        save(LS_ACTIVE, id);
        this.load();
    }
    chooseOperator(emp) {
        if (emp.has_pin && this.state.pins[emp.id] === undefined) {
            this.state.pinFor = emp;
            this.state.pinInput = "";
        } else {
            this.setActive(emp.id);
        }
    }
    keypad(k) {
        if (k === "del") {
            this.state.pinInput = this.state.pinInput.slice(0, -1);
        } else if (this.state.pinInput.length < 12) {
            this.state.pinInput += k;
        }
    }
    async confirmPin() {
        const emp = this.state.pinFor;
        try {
            await this.orm.call(WO, "sf_check_pin", [emp.id, this.state.pinInput]);
            this.state.pins[emp.id] = this.state.pinInput;
            this.state.pinFor = null;
            this.setActive(emp.id);
        } catch (e) {
            this.state.pinInput = "";
            this.fail(e);
        }
    }
    cancelPin() {
        this.state.pinFor = null;
    }
    get opArgs() {
        const id = this.state.operatorId;
        return [id || false, id ? this.state.pins[id] || "" : ""];
    }

    // ---------- kartu WO ----------
    elapsed(card) {
        let secs = (card.duration || 0) * 60;
        if (card.is_working && card.timer_start) {
            const start = new Date(card.timer_start.replace(" ", "T") + "Z").getTime();
            secs += Math.max(0, (this.state.now - start) / 1000);
        }
        return formatClock(secs);
    }
    stateLabel(s) {
        return WO_STATE[s] || s;
    }
    moStateLabel(s) {
        return MO_STATE[s] || s;
    }
    stepIcon(st) {
        return { done: "check_circle", fail: "error", skipped: "remove_circle" }[st.state] || "radio_button_unchecked";
    }
    stepColor(st) {
        return { done: "text-success", fail: "text-danger", skipped: "text-muted" }[st.state] || "";
    }
    kindLabel(k) {
        return { instruction: "Instruksi", checklist: "Ceklis", measure: "Ukur", photo: "Foto" }[k] || k;
    }
    toggleTimer(card) {
        if (card.state === "blocked") {
            this.notification.add("Work order terblokir.", { type: "warning" });
            return;
        }
        if (card.is_working) {
            return this.call("sf_pause", card.id);
        }
        return this.call("sf_start", card.id, this.opArgs);
    }
    start(card) {
        return this.call("sf_start", card.id, this.opArgs);
    }
    async finish(card) {
        const res = await this.call("sf_finish", card.id, this.opArgs);
        if (res) {
            this.notification.add(`${card.name} selesai.`, { type: "success" });
        }
    }
    /** Memindahkan stok, jadi ditanyakan dulu dengan penjelasan yang sama seperti di formulir produksinya. */
    askCloseMo(mo) {
        return askAction(this, { model: "mrp.production", name: "button_mark_done", ids: [mo.id], label: "Tutup Produksi" }, () => this.closeMo(mo));
    }
    async closeMo(mo) {
        const wo = mo.workorders[0];
        const res = await this.call("sf_close_mo", wo.id);
        if (res && res.type) {
            this.action.doAction(res);
        } else if (res) {
            this.notification.add(`${mo.name} ditutup.`, { type: "success" });
        }
    }
    async setQty(card, ev) {
        const input = ev.target;
        if ((await this.call("sf_set_qty", card.id, [parseFloat(input.value) || 0])) === null) {
            input.value = card.qty_producing;   // ditolak: kembalikan angkanya
        }
    }
    toggleMenu(card, ev) {
        ev.stopPropagation();
        const button = ev.currentTarget;
        const main = button.closest(".sf_main");
        // Menunya terbuka ke atas hanya bila muat; pada kartu di baris pertama bagian atasnya terpotong dan tidak bisa digulir.
        this.state.menuDown = !main || button.getBoundingClientRect().top - main.getBoundingClientRect().top < 380;
        this.state.menuFor = this.state.menuFor === card.id ? null : card.id;
        if (this.state.menuFor && this.state.menuDown) {
            setTimeout(() => button.parentElement?.querySelector(".sf_menu")?.scrollIntoView({ block: "nearest" }), 50);
        }
    }
    openMo(card) {
        this.state.menuFor = null;
        this.action.doAction({
            type: "ir.actions.act_window", res_model: "mrp.production",
            res_id: card.mo_id, views: [[false, "form"]],
        });
    }
    async scrap(card) {
        this.state.menuFor = null;
        const act = await this.orm.call(WO, "action_scrap", [[card.id]]);
        if (act) {
            this.action.doAction(act);
        }
    }
    openNote(kind, card) {
        this.state.menuFor = null;
        this.state.noteDlg = {
            kind, card, text: "", loss: this.state.losses.length ? String(this.state.losses[0].id) : "",
            equipment: [], equipmentId: "", block: false, open: "", blocked: false, photo: null, photoName: "",
        };
        if (kind === "maint") {
            return this.loadMaintenance(this.state.noteDlg);
        }
    }
    async loadMaintenance(d) {
        try {
            const options = await this.orm.call(WO, "sf_maintenance_options", [[d.card.id]]);
            // id-nya teks, sama seperti nilai dari <select>; bila berbeda jenis, pilihannya tidak tampil terpilih
            const equipment = options.equipment.map((e) => ({ ...e, id: String(e.id) }));
            Object.assign(d, options, { equipment, equipmentId: equipment.length === 1 ? equipment[0].id : "" });
        } catch (e) {
            this.fail(e);
        }
    }
    /** Nama permintaan yang masih terbuka untuk alat yang dipilih. */
    get openRequest() {
        const d = this.state.noteDlg;
        const equipment = d.equipment.find((e) => e.id === d.equipmentId);
        return equipment ? equipment.open : d.open;
    }
    closeNote() {
        this.state.noteDlg = null;
    }
    async submitNote() {
        const d = this.state.noteDlg;
        let ok = null;
        if (d.kind === "note") {
            ok = await this.call("sf_log_note", d.card.id, [d.text]);
        } else if (d.kind === "block") {
            ok = await this.call("sf_block", d.card.id, [parseInt(d.loss), d.text]);
        } else if (d.kind === "alert") {
            ok = await this.call("sf_create_alert", d.card.id, [d.text]);
        } else if (d.kind === "maint") {
            ok = await this.call("sf_request_maintenance", d.card.id, [d.text, parseInt(d.equipmentId) || false, d.block, d.photo, d.photoName]);
        }
        if (ok !== null) {
            this.state.noteDlg = null;
            this.notification.add(d.kind === "maint" ? this.maintenanceDone(ok) : "Tersimpan.", { type: "success" });
        }
    }
    maintenanceDone(res) {
        const text = res.existing ? `Keterangan ditambahkan ke ${res.name}.` : `${res.name} dikirim.`;
        return res.blocked ? `${text} Pusat kerja diblokir.` : text;
    }
    unblock(card) {
        return this.call("sf_unblock", card.id);
    }
    noteTitle(kind) {
        return { note: "Catatan", block: "Blokir Work Center", alert: "Buat Peringatan Mutu", maint: "Minta Perawatan" }[kind];
    }

    // ---------- langkah ----------
    openStep(card, st) {
        this.state.step = {
            card, step: st, html: markup(st.instruction || ""), value: st.value || "", note: st.note || "", photo: null,
            photoName: "",
        };
    }
    closeStep() {
        this.state.step = null;
    }
    async showImage(st) {
        const cardId = this.state.step.card.id;
        const data = await this.orm.call(WO, "sf_step_image", [[cardId], st.step_id]);
        if (data) {
            this.state.image = `data:image/png;base64,${data}`;
        }
    }
    closeImage() {
        this.state.image = null;
    }
    /** Foto untuk langkah kerja atau permintaan perawatan, sesuai `target`. */
    onPhoto(ev, target = this.state.step) {
        const file = ev.target.files && ev.target.files[0];
        if (!file) {
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            target.photo = String(reader.result).split(",")[1];
            target.photoName = file.name;
        };
        reader.readAsDataURL(file);
    }
    async stepAction(action) {
        const d = this.state.step;
        const st = d.step;
        let value = null;
        if (action === "done" && st.kind === "measure") {
            value = parseFloat(String(d.value).replace(",", "."));
            if (Number.isNaN(value)) {
                this.notification.add("Isi nilai ukur terlebih dahulu.", { type: "warning" });
                return;
            }
        }
        if (action === "done" && st.kind === "photo" && !d.photo && !st.has_photo && st.source === "quality") {
            this.notification.add("Ambil atau pilih foto terlebih dahulu.", { type: "warning" });
            return;
        }
        const op = this.opArgs;
        const res = await this.call("sf_step", d.card.id, [st.id, action, value, d.note || null, op[0], op[1], d.photo || null]);
        if (res) {
            // lanjut ke langkah belum selesai berikutnya; bila tidak ada, tutup
            const card = this.state.cards.find((c) => c.id === d.card.id);
            const next = card && card.steps.find((s) => s.state === "todo" && s.id !== st.id);
            if (next && action === "done") {
                this.openStep(card, next);
            } else {
                this.state.step = null;
            }
        }
    }

    // ---------- fitur tambahan: komponen, by-product, WO, rute, lot ----------
    pause(card) {
        return this.call("sf_pause", card.id);
    }
    openOperation(card) {
        this.state.menuFor = null;
        if (!card.operation_id) {
            this.notification.add("Work order ini tidak berasal dari operasi BoM.", { type: "warning" });
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window", res_model: "mrp.routing.workcenter", res_id: card.operation_id,
            views: [[false, "form"]],
        });
    }
    openForm(kind, ctx = {}) {
        this.state.menuFor = null;
        const base = { kind, q: "", results: [], product: null, qty: "1", name: "", wc: "", duration: "", lots: "", lot: "", rejected: "", similar: [], canCreate: false, askManager: false, reason: "", ...ctx };
        if (kind === "addwo") {
            base.wc = String(ctx.mo.workcenter_default || (this.state.workcenters[0] && this.state.workcenters[0].id) || "");
            base.duration = "60";
        } else if (kind === "route") {
            base.wc = String(ctx.card.workcenter_id);
            base.duration = String(Math.round(ctx.card.duration_expected));
        } else if (kind === "prodlot") {
            base.lots = (ctx.mo.lots || []).join("\n");
        } else if (kind === "complot") {
            base.qty = String(ctx.comp.open || ctx.comp.need);
        }
        this.state.fm = base;
    }
    // komponen di jendela Catat Lot dibaca dari kartu terbaru, supaya berubah begitu nomor dilepas
    get formComp() {
        const fm = this.state.fm;
        const card = this.state.cards.find((c) => c.id === fm.card.id);
        return (card && card.components.find((c) => c.id === fm.comp.id)) || fm.comp;
    }
    get formClosed() {
        const fm = this.state.fm;
        return fm.kind === "complot" && this.formComp.tracking === "serial" && !this.formComp.open;
    }
    recordedText(comp) {
        return comp.recorded.map((r) => (comp.tracking === "lot" ? `${r.lot} (${r.qty} ${comp.uom})` : r.lot)).join(", ");
    }
    pickLot(fm, name) {
        fm.lot = name;
        fm.rejected = "";
        fm.reason = "";
    }
    async releaseLot(fm, name) {
        if ((await this.call("sf_release_component", fm.card.id, [fm.comp.id, name])) !== null) {
            this.notification.add(`Nomor ${name} dilepas.`, { type: "success" });
        }
    }
    closeForm() {
        this.state.fm = null;
    }
    formTitle(kind) {
        return {
            addcomp: "Tambah Komponen", addbp: "Tambah By-product", addwo: "Tambah Work Order",
            route: "Ubah Rute", prodlot: "Registrasi Produksi (Lot/Serial)", complot: "Catat Lot Komponen",
        }[kind];
    }
    async searchProducts(ev) {
        const fm = this.state.fm;
        fm.q = ev.target.value;
        fm.results = await this.orm.call(WO, "sf_products", [], { query: fm.q });
    }
    pickProduct(p) {
        this.state.fm.product = p;
        this.state.fm.results = [];
    }
    async submitForm(withReason = false) {
        const fm = this.state.fm;
        const qty = parseFloat(String(fm.qty).replace(",", "."));
        let res = null;
        if (fm.kind === "addcomp" || fm.kind === "addbp") {
            if (!fm.product) {
                this.notification.add("Pilih produk terlebih dahulu.", { type: "warning" });
                return;
            }
            res = await this.call(fm.kind === "addcomp" ? "sf_add_component" : "sf_add_byproduct", fm.card.id, [fm.product.id, qty || 0]);
        } else if (fm.kind === "addwo") {
            res = await this.call("sf_add_workorder", fm.mo.id, [fm.name, parseInt(fm.wc) || false, parseFloat(fm.duration) || 60], "mrp.production");
        } else if (fm.kind === "route") {
            res = await this.call("sf_modify_routing", fm.card.id, [parseInt(fm.wc) || false, parseFloat(fm.duration) || 0]);
        } else if (fm.kind === "prodlot") {
            const names = fm.lots.split(/[\n,;]+/).map((x) => x.trim()).filter(Boolean);
            res = await this.call("sf_register_lots", fm.mo.id, [names], "mrp.production");
        } else if (fm.kind === "complot") {
            res = await this.call("sf_register_component", fm.card.id, [
                fm.comp.id, fm.lot, fm.comp.tracking === "serial" ? 1 : qty || 0, withReason ? fm.reason : "",
            ]);
            if (res && res.rejected) {
                // jendelanya tetap terbuka supaya nomornya bisa langsung dibetulkan
                Object.assign(fm, { rejected: res.rejected, similar: res.similar, canCreate: res.can_create, askManager: res.ask_manager });
                return;
            }
            if (res && res.warning) {
                this.state.fm = null;
                this.notification.add(res.warning, { type: "warning", sticky: true });
                return;
            }
        }
        if (res !== null) {
            this.state.fm = null;
            this.notification.add("Tersimpan.", { type: "success" });
        }
    }
    exit() {
        this.action.doAction("mrp.mrp_production_action", { clearBreadcrumbs: true });
    }
}

registry.category("actions").add("clickerp_shopfloor", ShopFloor);
