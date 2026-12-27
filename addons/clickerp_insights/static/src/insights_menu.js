import { Component, proxy, onMounted } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { useDropdownState } from "@web/core/dropdown/dropdown_hooks";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";
import { runAction } from "./run_action";

const SEVERITY_LABELS = { critical: "Kritis", warning: "Perlu perhatian", info: "Info" };

export class InsightsMenu extends Component {
    static template = "clickerp_insights.Menu";
    static components = { Dropdown };

    setup() {
        this.shown = 12;
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.dropdown = useDropdownState();
        this.state = proxy({ items: [], counts: { critical: 0, warning: 0, info: 0 }, loaded: false, busy: false });
        this.round = 0;
        onMounted(() => this.load());
        useBus(this.env.bus, "CLICKERP:BADGES", () => this.load());
    }

    get badge() {
        return this.state.counts.critical + this.state.counts.warning;
    }
    get badgeClass() {
        return this.state.counts.critical ? "text-bg-danger" : "text-bg-warning";
    }
    severityLabel(s) {
        return SEVERITY_LABELS[s] || s;
    }

    async load(force = false) {
        try {
            const feed = await this.orm.call("clickerp.insight", "get_feed", [], { force });
            this.state.items = feed.items;
            this.state.counts = feed.counts;
            this.round = Date.now();
            if (feed.stale) {
                this.renew();
            }
        } finally {
            this.state.loaded = true;
        }
    }
    /** Yang tampil hasil terakhir; hitungan barunya berjalan di belakang, lalu menggantikannya di sini dan di Ringkasan. */
    async renew() {
        if (this.renewing) {
            return;
        }
        this.renewing = true;
        try {
            const feed = await this.orm.silent.call("clickerp.insight", "get_feed", [], { wait: true });
            this.state.items = feed.items;
            this.state.counts = feed.counts;
            this.round = Date.now();
            this.env.bus.trigger("CLICKERP:INSIGHTS");
        } catch {
            // Hasil terakhir tetap tampil dan dicoba lagi pada pemuatan berikutnya.
        } finally {
            this.renewing = false;
        }
    }
    onBeforeOpen() {
        return this.load();
    }
    refresh() {
        return this.load(true);
    }

    /** Rekomendasi per dokumen dibuka beserta konteksnya; ringkasan langsung ke daftarnya. */
    open(item) {
        return item.res_id ? this.openPage({ insight_id: item.id }) : this.openList(item);
    }
    /** Satu klik dari lampu. Yang masih perlu isian dibuka di lacinya. */
    async start(item) {
        if (!item.primary.direct) {
            return this.open(item);
        }
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.dropdown.close();
        try {
            const result = await runAction(this, { id: item.id, code: item.primary.code, key: `lampu-${item.id}-${this.round}` }, () => this.env.bus.trigger("CLICKERP:BADGES"));
            if (result.state === "blocked") {
                await this.open(item); // alasannya sudah tampil; di laci ada tindakan lain yang masih bisa
            }
        } catch (e) {
            this.notification.add(e?.data?.message || "Tindakan gagal dikirim. Coba lagi.", { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    openAll() {
        return this.openPage({});
    }
    openPage(params) {
        this.dropdown.close();
        return this.action.doAction({ type: "ir.actions.client", tag: "clickerp_insights.workspace", name: "Insights", params: { page: "inbox", ...params } }, { clearBreadcrumbs: true });
    }

    async openList(item) {
        this.dropdown.close();
        if (item.count === 1) {
            // Hanya satu dokumen: buka langsung, tanpa singgah di daftar berisi satu baris.
            const ids = await this.orm.search(item.res_model, item.domain, { limit: 2 });
            if (ids.length === 1) {
                return this.action.doAction({ type: "ir.actions.act_window", res_model: item.res_model, res_id: ids[0], views: [[false, "form"]] });
            }
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: item.title,
            res_model: item.res_model,
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: item.domain,
        });
    }
    askAi(item) {
        this.dropdown.close();
        this.dialog.add(AiChatDialog, { prompt: item.prompt });
    }
    async dismiss(item) {
        await this.orm.call("clickerp.insight", "dismiss", [[item.id]]);
        this.state.items = this.state.items.filter((i) => i.id !== item.id);
        this.state.counts[item.severity] = Math.max(0, this.state.counts[item.severity] - 1);
    }
}

registry
    .category("systray")
    .add("clickerp_insights.menu", { Component: InsightsMenu }, { sequence: 4 });
