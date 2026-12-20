import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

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
                await this.orm.call(M, "mps_set", [[line.id], row.start, field, Number.isNaN(v) ? 0 : v]);
            }
            await this.load();
        } catch (e) {
            this.fail(e);
        }
    }
    async replenishLine(line) {
        await this.replenish([line.id]);
    }
    async replenish(ids) {
        this.state.busy = true;
        try {
            const n = await this.orm.call(M, "mps_replenish", [], {
                line_ids: ids || null, date_from: this.dateFrom, count: this.state.count, period: this.state.period,
            });
            this.notification.add(n ? `${n} pasokan dibuat (MO/pembelian).` : "Tidak ada yang perlu di-replenish.", { type: n ? "success" : "info" });
            await this.load();
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.busy = false;
        }
    }
    configure() {
        this.action.doAction("clickerp_mrp_mps.action_mps_line");
    }
}

registry.category("actions").add("clickerp_mps", MasterSchedule);
