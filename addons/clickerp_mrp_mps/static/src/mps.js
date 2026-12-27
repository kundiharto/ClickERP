import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { ReplenishPreview } from "./preview";
import { ForecastDialog } from "./forecast";

const M = "clickerp.mps.line";
const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const PERIOD_LABELS = { day: "Harian", week: "Mingguan", month: "Bulanan" };

export class MasterSchedule extends Component {
    static template = "clickerp_mrp_mps.Mps";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.dialog = useService("dialog");
        this.state = proxy({ loading: true, data: null, period: "week", count: 12, offset: 0, busy: false });
        onMounted(() => this.load());
    }

    get periods() {
        return Object.entries(PERIOD_LABELS).map(([key, label]) => ({ key, label }));
    }
    fmt(v) {
        return v === null || v === undefined ? "" : nf.format(v);
    }
    get dateFrom() {
        const d = new Date();
        const step = { day: 1, week: 7, month: 30 }[this.state.period];
        d.setDate(d.getDate() + this.state.offset * step);
        const p = (n) => String(n).padStart(2, "0");
        return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
    }
    async load() {
        this.state.loading = true;
        try {
            this.state.data = await this.orm.call(M, "mps_get_data", [], {
                date_from: this.dateFrom, count: this.state.count, period: this.state.period,
            });
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.loading = false;
        }
    }
    forecastValue(row) {
        return row.forecast || row.source === "manual" ? this.fmt(row.forecast) : "";
    }
    forecastTitle(row) {
        return { manual: "Diisi sendiri; tidak ditimpa usulan", average: "Usulan dari rata-rata penjualan; ketik untuk mengganti" }[row.source] || "";
    }
    fail(e) {
        this.notification.add(e?.data?.message || e?.message || "Terjadi kesalahan.", { type: "danger" });
    }
    setPeriod(p) {
        this.state.period = p;
        this.state.offset = 0;
        this.load();
    }
    reset() {
        this.state.offset = 0;
        return this.load();
    }
    shift(dir) {
        this.state.offset += dir * Math.max(1, Math.floor(this.state.count / 2));
        this.load();
    }
    async save(line, row, field, ev) {
        const raw = ev.target.value.trim();
        try {
            if (field === "replenish_qty" && raw === "") {
                await this.orm.call(M, "mps_clear_manual", [[line.id], row.start]);
            } else {
                const v = parseFloat(raw.replace(",", "."));
                // peramalan yang dikosongkan boleh diisi usulan lagi; nol yang diketik tetap nol
                const empty = field === "forecast_qty" && raw === "" ? null : 0;
                await this.orm.call(M, "mps_set", [[line.id], row.start, field, Number.isNaN(v) ? empty : v]);
            }
            await this.load();
        } catch (e) {
            this.fail(e);
        }
    }
    async replenishLine(line) {
        await this.replenish([line.id]);
    }
    /** Perlihatkan dulu apa yang akan dibuat; tidak ada dokumen yang terbentuk sebelum disetujui. */
    async replenish(ids) {
        const range = { date_from: this.dateFrom, count: this.state.count, period: this.state.period };
        this.state.busy = true;
        try {
            const preview = await this.orm.call(M, "mps_preview", [], { line_ids: ids || null, ...range });
            if (!preview.rows.length) {
                this.notification.add("Tidak ada yang perlu di-replenish.", { type: "info" });
                return;
            }
            this.dialog.add(ReplenishPreview, {
                rows: preview.rows,
                submit: (rows) => this.orm.call(M, "mps_execute", [rows], range),
                done: (run) => this.replenished(run),
            });
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.busy = false;
        }
    }
    /** Usulan peramalan dari rata-rata penjualan; angka yang diketik orang tidak ditimpa. */
    suggest() {
        const range = { date_from: this.dateFrom, count: this.state.count, period: this.state.period };
        this.dialog.add(ForecastDialog, {
            period: this.state.period,
            load: (history) => this.orm.call(M, "mps_forecast_preview", [], { ...range, history }),
            submit: (ids, history) => this.orm.call(M, "mps_forecast_fill", [ids], { ...range, history }),
            done: async (ids, result) => {
                this.notification.add(`Peramalan ${result.products} produk terisi.`, {
                    type: "success",
                    autocloseDelay: 20000,      // sempat melihat hasilnya dulu sebelum memutuskan mengurungkan
                    buttons: [{ name: "Urungkan", onClick: () => this.clearSuggested(ids, range) }],
                });
                await this.load();
            },
        });
    }
    async clearSuggested(ids, range) {
        await this.orm.call(M, "mps_forecast_clear", [ids], range);
        await this.load();
    }
    async replenished(run) {
        this.notification.add(`${run.name}: ${run.count} pasokan dibuat.`, {
            type: "success",
            buttons: [{ name: "Lihat Hasil", onClick: () => this.openRun(run.id) }],
        });
        await this.load();
    }
    openRun(id) {
        this.action.doAction({ type: "ir.actions.act_window", res_model: "clickerp.mps.run", res_id: id, views: [[false, "form"]] });
    }
    async openOverdue(line, incoming) {
        this.action.doAction(await this.orm.call(M, "mps_open_overdue", [[line.id], incoming]));
    }
    history() {
        this.action.doAction("clickerp_mrp_mps.action_mps_run");
    }
    configure() {
        this.action.doAction("clickerp_mrp_mps.action_mps_line");
    }
}

registry.category("actions").add("clickerp_mps", MasterSchedule);
