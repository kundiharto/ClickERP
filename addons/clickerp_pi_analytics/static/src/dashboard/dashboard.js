import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** Dasbor analitik Product Intelligence. Semua angka, label, dan saran dihitung server; komponen hanya menampilkan. */
export class PiAnalytics extends Component {
    static template = "clickerp_pi_analytics.Dashboard";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ loading: true, data: null, error: "", days: 90, open: "", area: this.props.action.params?.area || "commercial" });
        this.request = 0;
        onMounted(() => this.load());
    }

    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("pi.analytics", "get_dashboard", [this.state.area, this.state.days]);
            if (request === this.request) {
                this.state.data = data;
                this.env.config?.setDisplayName?.(`Analitik ${data.label}`);
            }
        } catch (e) {
            if (request === this.request) {
                this.state.data = null;
                this.state.error = e?.data?.message || "Dasbor gagal dimuat. Klik Muat ulang untuk mencoba lagi.";
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }

    setArea(area) {
        this.state.area = area;
        this.state.open = "";
        return this.load();
    }

    setDays(ev) {
        this.state.days = parseInt(ev.target.value);
        return this.load();
    }

    toggle(code) {
        this.state.open = this.state.open === code ? "" : code;
    }

    run(action) {
        return this.action.doAction(action);
    }

    async openRecord(target) {
        if (target.model === "product.template") {
            return this.action.doAction(await this.orm.call(target.model, "action_pi_open_360", [[target.id]]));
        }
        return this.action.doAction({ type: "ir.actions.act_window", res_model: target.model, res_id: target.id, views: [[false, "form"]] });
    }

    height(chart, point) {
        const max = Math.max(...chart.points.map((p) => p.value), 1);
        return `height: ${Math.round((point.value / max) * 100)}%`;
    }
}

registry.category("actions").add("clickerp_pi_analytics", PiAnalytics);
