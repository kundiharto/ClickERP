import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const PALETTE = ["#4f46e5", "#0ea5e9", "#16a34a", "#f59e0b", "#e11d48", "#8b5cf6", "#14b8a6", "#64748b"];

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

    get line() {
        const c = this.state.report.chart;
        const W = 640, H = 220, P = 34;
        const v = c.values;
        const min = Math.min(0, ...v);
        const max = Math.max(...v, 1);
        const span = max - min || 1;
        const n = v.length;
        const y = (val) => H - P - ((val - min) / span) * (H - 2 * P);
        const pts = v.map((val, i) => ({
            x: P + (n > 1 ? (i * (W - 2 * P)) / (n - 1) : (W - 2 * P) / 2),
            y: y(val),
            label: c.labels[i],
            value: val,
        }));
        return { W, H, P, pts, baseY: y(0), points: pts.map((p) => `${p.x},${p.y}`).join(" ") };
    }
    get pie() {
        const c = this.state.report.chart;
        const total = c.values.reduce((a, b) => a + b, 0) || 1;
        const cx = 100, cy = 100, r = 90;
        let a = -Math.PI / 2;
        return c.values.map((val, i) => {
            const frac = val / total;
            const a2 = a + frac * 2 * Math.PI;
            const d =
                frac >= 0.9999
                    ? `M ${cx - r} ${cy} A ${r} ${r} 0 1 1 ${cx + r} ${cy} A ${r} ${r} 0 1 1 ${cx - r} ${cy} Z`
                    : `M ${cx} ${cy} L ${cx + r * Math.cos(a)} ${cy + r * Math.sin(a)} A ${r} ${r} 0 ${
                          frac > 0.5 ? 1 : 0
                      } 1 ${cx + r * Math.cos(a2)} ${cy + r * Math.sin(a2)} Z`;
            a = a2;
            return { d, color: PALETTE[i % PALETTE.length], label: c.labels[i], value: val, pct: (frac * 100).toLocaleString("id-ID", { maximumFractionDigits: 1 }) };
        });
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
