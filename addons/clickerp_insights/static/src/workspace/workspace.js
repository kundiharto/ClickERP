import { Component, proxy, onMounted, onWillUnmount, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { useNeu } from "@clickerp_theme/theme/neu";
import { runAction } from "../run_action";

const TABS = [
    { key: "inbox", label: "Rekomendasi" },
    { key: "priority", label: "Prioritas" },
    { key: "analytics", label: "Analitik" },
    { key: "history", label: "Riwayat" },
];
const QUESTIONS = [
    { key: "what", label: "Apa yang terjadi" },
    { key: "why", label: "Mengapa" },
    { key: "affected", label: "Pekerjaan lain yang terdampak" },
    { key: "who", label: "Siapa yang bertanggung jawab" },
    { key: "consequence", label: "Bila dibiarkan" },
    { key: "next", label: "Langkah berikutnya menurut prosesnya" },
];
const BASIS = { fact: "tercatat", inference: "dugaan", prediction: "prediksi" };
const REASONS = ["Bukan masalah", "Sudah saya tangani di luar sistem", "Bukan tanggung jawab saya", "Datanya keliru"];
const relative = new Intl.RelativeTimeFormat("id", { numeric: "auto" });
const RUN_CLASS = { done: "ck-pill-good", failed: "ck-pill-bad", refused: "ck-pill-bad", blocked: "ins-wait", confirm: "ins-wait", prepared: "ins-wait", waiting: "ins-wait" };
const LOG_ICONS = { evidence: "search", status: "circle-dot", action: "circle-check" };

/** Layar Insights. Isi, urutan, hak, dan tindakan yang tersedia ditentukan server; komponen ini menampilkan dan mengirim pilihan pengguna. */
export class InsightsWorkspace extends Component {
    static template = "clickerp_insights.Workspace";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        useNeu();
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.tabs = TABS;
        this.questions = QUESTIONS;
        this.reasons = REASONS;
        const { page = "inbox", insight_id: open, ...params } = this.props.action.params || {};
        this.state = proxy({ page, params: { scope: "mine", ...params }, data: null, loading: true, error: "", detail: null, detailId: open || false, form: null, values: {}, busy: false, menu: "", people: [], explain: null });
        this.request = 0;
        this.left = false;
        onWillUnmount(() => (this.left = true));
        onMounted(async () => {
            await this.load();
            if (open) {
                await this.openDetail(open);
            }
        });
    }

    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("clickerp.insight.workspace", "get_page", [this.state.page, { ...this.state.params }]);
            if (request === this.request) {
                this.state.data = data;
                if (data.stale) {
                    this.renew(request);
                }
            }
        } catch (e) {
            if (request === this.request) {
                this.state.data = null;
                this.state.error = this.message(e, "Halaman gagal dimuat. Periksa koneksi, lalu coba lagi.");
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }

    /** Hitungan baru berjalan di belakang selagi hasil terakhir dibaca. Batal bila pengguna sudah berpindah atau menyaring. */
    async renew(request) {
        try {
            const data = await this.orm.silent.call("clickerp.insight.workspace", "get_page", [this.state.page, { ...this.state.params, wait: true }]);
            if (request === this.request) {
                this.state.data = data;
            }
        } catch {
            // Hasil terakhir tetap tampil.
        }
    }

    message(error, fallback) {
        return error?.data?.message || fallback;
    }

    show(page, extra = {}) {
        const { scope, domain } = this.state.params;
        Object.assign(this.state, { page, params: { scope, domain, ...extra }, data: null });
        return this.load();
    }

    filter(key, value) {
        this.state.params = { ...this.state.params, [key]: value || undefined, offset: 0 };
        return this.load();
    }

    /** Pindah halaman daftar tanpa kehilangan saringannya. */
    turn(step) {
        this.state.params = { ...this.state.params, offset: this.state.data.offset + step * this.state.data.limit };
        return this.load();
    }

    get hasFilter() {
        const { priority, domain, state, search } = this.state.params;
        return Boolean(priority || domain || state || search);
    }

    clearFilters() {
        this.state.params = { scope: this.state.params.scope };
        return this.load();
    }

    when(text) {
        if (!text) {
            return "";
        }
        const moment = new Date(text.length > 10 ? `${text.replace(" ", "T")}Z` : `${text}T00:00:00`);
        const minutes = Math.round((moment - Date.now()) / 60000);
        const size = Math.abs(minutes);
        return size < 60 ? relative.format(minutes, "minute") : size < 1440 ? relative.format(Math.round(minutes / 60), "hour") : size < 43200 ? relative.format(Math.round(minutes / 1440), "day") : moment.toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" });
    }

    day(text) {
        return text ? new Date(`${text.slice(0, 10)}T00:00:00`).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" }) : "";
    }

    note(row) {
        return [row.who, this.when(row.at)].filter(Boolean).join(", ");
    }

    basis(kind) {
        return BASIS[kind] || "";
    }

    runClass(state) {
        return `ck-pill ${RUN_CLASS[state] || "ck-pill-neutral"}`;
    }

    logIcon(kind) {
        return LOG_ICONS[kind];
    }

    // ------------------------------------------------------------------ laci
    async openDetail(id) {
        Object.assign(this.state, { detailId: id, detail: null, form: null, menu: "", explain: null });
        this.turn = Date.now(); // kunci anti klik ganda; berganti setiap kali isi laci dibaca ulang
        try {
            const detail = await this.orm.call("clickerp.insight.workspace", "get_detail", [id]);
            if (this.state.detailId === id) {
                this.state.detail = detail;
                const item = this.items.find((i) => i.id === id);
                if (item && item.state === "new") {
                    Object.assign(item, { state: detail.state, state_label: detail.state_label });
                }
            }
        } catch (e) {
            this.notification.add(this.message(e, "Rekomendasi gagal dibuka. Coba lagi."), { type: "danger" });
            this.closeDetail();
        }
    }

    get items() {
        const data = this.state.data || {};
        return data.items || (data.columns || []).flatMap((c) => c.items);
    }

    closeDetail() {
        Object.assign(this.state, { detailId: false, detail: null, form: null, menu: "" });
    }

    onKeydown(ev) {
        if (ev.key === "Escape" && this.state.detailId) {
            ev.stopPropagation();
            this.closeDetail();
        }
    }

    get primary() {
        return this.state.detail.actions.find((a) => a.best);
    }

    get others() {
        return this.state.detail.actions.filter((a) => !a.best);
    }

    /** Tindakan tanpa isian langsung berjalan; yang lain menampilkan isiannya dulu. */
    async choose(act) {
        if (act.blocked || this.state.busy) {
            return;
        }
        if (act.inputs.length || act.approval) {
            if (act.inputs.some((i) => i.type === "user") && !this.state.people.length) {
                this.state.people = await this.orm.call("clickerp.insight.workspace", "people", []);
            }
            this.state.values = { ...act.values };
            this.state.form = act;
            return;
        }
        return this.run(act, act.values);
    }

    setValue(input, value) {
        this.state.values = { ...this.state.values, [input.name]: input.type === "user" ? parseInt(value) || null : value };
    }

    async run(act, values) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        const id = this.state.detailId;
        try {
            await runAction(this, { id, code: act.code, values, key: `${id}-${act.key}-${this.turn}` }, () => this.after(id));
            this.state.form = null;
        } catch (e) {
            this.notification.add(this.message(e, "Tindakan gagal dikirim. Coba lagi."), { type: "danger" });
            await this.load();
        } finally {
            this.state.busy = false;
        }
    }

    /** Hasilnya selalu dibaca ulang dari server, juga setelah layar kirim ditutup. */
    async after(id) {
        this.env.bus.trigger("CLICKERP:BADGES");
        if (this.left) {
            return; // tindakannya sudah membuka layar lain; panel ini tidak ada lagi
        }
        // Berurutan: membuka panel membaca hasil terbaru, dan daftarnya harus memuat hasil yang sama.
        if (this.state.detailId === id) {
            await this.openDetail(id);
        }
        await this.load();
    }

    async decide(method, args, text) {
        await this.orm.call("clickerp.insight", method, [[this.state.detailId], ...args]);
        this.notification.add(text, { type: "success" });
        this.closeDetail();
        this.env.bus.trigger("CLICKERP:BADGES");
        return this.load();
    }

    snooze(days) {
        return this.decide("snooze", [days], `Ditunda ${days} hari. Muncul lagi lebih cepat bila bertambah mendesak.`);
    }

    ignore(reason) {
        return this.decide("ignore", [reason], "Diabaikan. Alasannya dipakai untuk memperbaiki aturannya.");
    }

    async explain() {
        this.state.explain = { busy: true };
        try {
            this.state.explain = await this.orm.call("clickerp.insight.context", "explain", [this.state.detailId, true]);
        } catch (e) {
            this.state.explain = { text: "", note: this.message(e, "Penjelasan gagal dimuat.") };
        }
    }

    askAi() {
        this.dialog.add(AiChatDialog, { prompt: this.state.detail.prompt });
    }

    openDocument(model, id) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: model, res_id: id, views: [[false, "form"]], target: "current" });
    }

    openSummary(detail) {
        return this.action.doAction({ type: "ir.actions.act_window", name: detail.title, res_model: detail.res_model, views: [[false, "list"], [false, "form"]], domain: detail.domain_filter });
    }

    openRules() {
        return this.action.doAction("clickerp_insights.action_insight_rule");
    }

    width(value, max) {
        return `width: ${max ? Math.max(2, Math.min(100, (100 * value) / max)) : 0}%`;
    }

    most(rows, key) {
        return Math.max(0, ...rows.map((r) => r[key]));
    }
}

registry.category("actions").add("clickerp_insights.workspace", InsightsWorkspace);
