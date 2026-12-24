import { Component, proxy, onMounted } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { useDropdownState } from "@web/core/dropdown/dropdown_hooks";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";

const SEVERITY_LABELS = { critical: "Kritis", warning: "Perlu perhatian", info: "Info" };

export class InsightsMenu extends Component {
    static template = "clickerp_insights.Menu";
    static components = { Dropdown };

    setup() {
        this.shown = 12;
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.dropdown = useDropdownState();
        this.state = proxy({ items: [], counts: { critical: 0, warning: 0, info: 0 }, loaded: false });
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
        } finally {
            this.state.loaded = true;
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
    openAll() {
        return this.openPage({});
    }
    openPage(params) {
        this.dropdown.close();
        return this.action.doAction({ type: "ir.actions.client", tag: "clickerp_insights.workspace", name: "Insights", params: { page: "inbox", ...params } }, { clearBreadcrumbs: true });
    }

    openList(item) {
        this.dropdown.close();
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
