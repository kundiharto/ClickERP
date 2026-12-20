import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const SEV = { critical: "danger", warning: "warning", info: "info" };

export class MrpPanel extends Component {
    static template = "clickerp_mrp_panel.Panel";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.state = proxy({ loading: true, data: null, days: 30, error: "" });
        onMounted(() => this.load());
    }

    fmt(v) {
        return nf.format(v || 0);
    }
    sev(s) {
        return SEV[s] || "secondary";
    }
    fmtMinutes(m) {
        const h = Math.floor(m / 60);
        return h ? `${h} j ${m % 60} m` : `${m} m`;
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call("clickerp.mrp.panel", "get_data", [], { days: this.state.days });
        } catch (e) {
            this.state.error = e?.data?.message || e?.message || "Gagal memuat panel.";
        } finally {
            this.state.loading = false;
        }
    }
    setDays(d) {
        this.state.days = d;
        this.load();
    }

    get maxThroughput() {
        return Math.max(1, ...this.state.data.throughput.map((t) => t.count));
    }
    barHeight(t) {
        return Math.round((t.count / this.maxThroughput) * 100);
    }
    downtimePct(x) {
        return Math.round((x.minutes / this.maxDowntime) * 100);
    }
    get maxDowntime() {
        return Math.max(1, ...this.state.data.downtime.map((d) => d.minutes));
    }

    drill(model, domain, name) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name,
            res_model: model,
            views: [[false, "list"], [false, "form"]],
            domain,
        });
    }
    openKpi(k) {
        this.drill(k.model, k.domain, k.label);
    }
    openInsight(i) {
        this.dialog.add(AiChatDialog, { prompt: i.prompt });
    }
    openMo(o) {
        this.action.doAction({
            type: "ir.actions.act_window", res_model: "mrp.production", res_id: o.id,
            views: [[false, "form"]],
        });
    }
    openShopfloor() {
        this.action.doAction("clickerp_mrp_shopfloor.action_clickerp_shopfloor");
    }
    openPlanning() {
        this.action.doAction("clickerp_mrp_planning.action_clickerp_planning");
    }
    askAi() {
        const d = this.state.data;
        const ringkas = {
            periode_hari: d.days,
            kpi: d.kpis.map((k) => `${k.label}: ${k.value}`),
            oee_rata_rata: d.oee_avg,
            waktu_henti_menit: d.downtime_total,
            alasan_henti: d.downtime.map((x) => `${x.name}: ${x.minutes} menit`),
            work_center: d.workcenters.map((w) => `${w.name} (OEE ${w.oee}%, beban 7 hari ${w.load}%)`),
            mutu: d.quality,
        };
        this.dialog.add(AiChatDialog, {
            prompt: `Analisis kondisi produksi berikut dan beri rekomendasi prioritas tindakan (dalam Bahasa Indonesia):\n${JSON.stringify(ringkas)}`,
        });
    }
}

registry.category("actions").add("clickerp_mrp_panel", MrpPanel);
