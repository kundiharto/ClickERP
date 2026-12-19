import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });

export class ReportViewer extends Component {
    static template = "clickerp_studio.ReportViewer";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.state = proxy({ loading: true, error: "", report: null });
        onMounted(() => this.load());
    }

    get reportId() {
        return this.props.action.context.report_id;
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const [report] = await Promise.all([
                this.orm.call("clickerp.studio.report", "run", [[this.reportId]]),
            ]);
            this.state.report = report;
        } catch (e) {
            this.state.error = e.data?.message || e.message || "Laporan gagal dijalankan.";
        } finally {
            this.state.loading = false;
        }
    }

    fmt(value, col) {
        if (col.numeric && typeof value === "number") {
            return nf.format(value);
        }
        return value === null || value === undefined ? "" : String(value);
    }
    barWidth(value) {
        const values = this.state.report.chart.values;
        const max = Math.max(...values.map((v) => Math.abs(v)), 1);
        return Math.max(1, (Math.abs(value) / max) * 100);
    }

    async exportCsv() {
        const csv = await this.orm.call("clickerp.studio.report", "export_csv", [[this.reportId]]);
        const blob = new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${this.state.report.name}.csv`;
        a.click();
        URL.revokeObjectURL(a.href);
    }
    askAi() {
        const r = this.state.report;
        this.dialog.add(AiChatDialog, {
            prompt: `Analisis laporan "${r.name}" (model ${r.model}) dan beri rekomendasi berdasarkan datanya.`,
        });
    }
}

registry.category("actions").add("clickerp_studio.report_viewer", ReportViewer);
