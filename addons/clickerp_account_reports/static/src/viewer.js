import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";

export class ReportViewer extends Component {
    static template = "clickerp_account_reports.Viewer";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.state = proxy({
            loading: true,
            error: "",
            data: null,
            // opsi yang dikirim ke server
            opts: { date_from: null, date_to: null, comparison: { number: 0, type: "previous_period" }, include_draft: false, unfold_all: false },
            collapsed: {},
            busy: {},
        });
        onMounted(() => this.load());
    }

    get reportId() {
        return this.props.action.context.report_id;
    }

    async load(extra = {}) {
        this.state.loading = true;
        this.state.error = "";
        Object.assign(this.state.opts, extra);
        try {
            const data = await this.orm.call("account.report", "clickerp_get_report", [[this.reportId], { ...this.state.opts }]);
            this.state.data = data;
            const o = data.options;
            this.state.opts.date_from = o.date_from;
            this.state.opts.date_to = o.date_to;
            this.state.collapsed = {};
            for (const l of data.lines) {
                if (l.folded || l.hidden_default) {
                    // baris induk yang berisi anak-anak tersembunyi
                    this.state.collapsed[l.folded ? l.id : l.parent] = true;
                }
            }
            if (this.state.opts.unfold_all) {
                this.state.collapsed = {};
            }
        } catch (e) {
            this.state.error = e.data?.message || e.message || "Laporan gagal dimuat.";
        } finally {
            this.state.loading = false;
        }
    }

    // ---- tampilan
    get visibleLines() {
        const lines = this.state.data.lines;
        const byId = {};
        for (const l of lines) {
            byId[l.id] = l;
        }
        const hidden = (l) => {
            let p = l.parent;
            while (p) {
                if (this.state.collapsed[p]) {
                    return true;
                }
                p = byId[p]?.parent;
            }
            return false;
        };
        return lines.filter((l) => !hidden(l));
    }
    isCollapsed(line) {
        return !!this.state.collapsed[line.id];
    }
    cellClass(cell) {
        return (cell.raw !== null && cell.raw < 0 && cell.figure !== "percentage" ? "clickerp_neg " : "") + (cell.audit ? "clickerp_link" : "");
    }
    headerSub(col) {
        return col.sub && col.sub !== col.label ? col.sub : "";
    }

    // ---- aksi
    applyPreset(ev) {
        const p = this.state.data.presets.find((x) => x.key === ev.target.value);
        if (p) {
            this.load({ date_from: this.state.data.options.mode === "range" ? p.date_from : null, date_to: p.date_to });
        }
        ev.target.value = "";
    }
    onDate(field, ev) {
        this.state.opts[field] = ev.target.value || null;
    }
    apply() {
        return this.load();
    }
    setComparisonNumber(ev) {
        this.state.opts.comparison.number = parseInt(ev.target.value, 10) || 0;
        return this.load();
    }
    setComparisonType(ev) {
        this.state.opts.comparison.type = ev.target.value;
        return this.load();
    }
    toggleDraft(ev) {
        return this.load({ include_draft: ev.target.checked });
    }
    unfoldAll() {
        return this.load({ unfold_all: !this.state.opts.unfold_all });
    }

    async toggle(line) {
        if (!line.foldable) {
            return;
        }
        if (line.lazy && !line.loaded && line.unfold_token) {
            this.state.busy[line.id] = true;
            try {
                const children = await this.orm.call("account.report", "clickerp_unfold", [[this.reportId], { ...this.state.opts }, line.unfold_token]);
                const lines = this.state.data.lines;
                const idx = lines.findIndex((l) => l.id === line.id);
                lines.splice(idx + 1, 0, ...children);
                line.loaded = true;
                this.state.collapsed[line.id] = false;
            } catch (e) {
                this.state.error = e.data?.message || e.message;
            } finally {
                this.state.busy[line.id] = false;
            }
            return;
        }
        this.state.collapsed[line.id] = !this.state.collapsed[line.id];
    }
    async loadMore(line) {
        this.state.busy[line.id] = true;
        try {
            const children = await this.orm.call("account.report", "clickerp_unfold", [[this.reportId], { ...this.state.opts }, line.unfold_token]);
            const lines = this.state.data.lines;
            const idx = lines.findIndex((l) => l.id === line.id);
            lines.splice(idx, 1, ...children);
        } finally {
            this.state.busy[line.id] = false;
        }
    }
    async drill(cell) {
        if (!cell.audit) {
            return;
        }
        const action = await this.orm.call("account.report", "clickerp_audit", [[this.reportId], { ...this.state.opts }, cell.audit]);
        await this.action.doAction(action);
    }
    async runCustom(a) {
        this.state.error = "";
        try {
            const res = await this.orm.call("account.report", "clickerp_custom_action", [[this.reportId], { ...this.state.opts }, a.key]);
            if (res) {
                await this.action.doAction(res);
            }
            await this.load();
        } catch (e) {
            this.state.error = e.data?.message || e.message;
        }
    }
    async exportXlsx() {
        const res = await this.orm.call("account.report", "clickerp_export_xlsx", [[this.reportId], { ...this.state.opts }]);
        const bytes = Uint8Array.from(atob(res.data), (c) => c.charCodeAt(0));
        const blob = new Blob([bytes], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = res.filename;
        a.click();
        URL.revokeObjectURL(a.href);
    }
    print() {
        window.print();
    }
    askAi() {
        const d = this.state.data;
        this.dialog.add(AiChatDialog, {
            prompt: `Analisis laporan "${d.report.name}" periode ${d.options.date_from ? d.options.date_from + " s/d " : "per "}${d.options.date_to} ` +
                `(gunakan alat financial_report, report=${d.report.key}) dan beri temuan penting serta rekomendasi.`,
        });
    }
}

registry.category("actions").add("clickerp_account_reports.viewer", ReportViewer);
