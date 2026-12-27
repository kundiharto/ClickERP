import { Component, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });

export class ReplenishPreview extends Component {
    static template = "clickerp_mrp_mps.ReplenishPreview";
    static components = { Dialog };
    props = useProps({ close: t.function(), rows: t.array(), submit: t.function(), done: t.function() });

    setup() {
        this.state = proxy({ rows: this.props.rows.map((r) => ({ ...r })), busy: false, error: "" });
    }
    get groups() {
        const groups = new Map();
        for (const row of this.state.rows) {
            if (!groups.has(row.start)) {
                groups.set(row.start, { start: row.start, label: row.label, rows: [] });
            }
            groups.get(row.start).rows.push(row);
        }
        return [...groups.values()];
    }
    get picked() {
        return this.state.rows.filter((r) => r.pick);
    }
    get blocked() {
        return this.state.rows.filter((r) => r.problem).length;
    }
    allPicked(group) {
        const free = group.rows.filter((r) => !r.problem);
        return free.length > 0 && free.every((r) => r.pick);
    }
    toggleGroup(group) {
        const on = !this.allPicked(group);
        for (const row of group.rows) {
            row.pick = on && !row.problem;
        }
    }
    fmt(v) {
        return nf.format(v);
    }
    async confirm() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const run = await this.props.submit(this.picked.map(({ line_id, start, qty }) => ({ line_id, start, qty })));
            this.props.close();
            this.props.done(run);
        } catch (e) {
            this.state.error = e?.data?.message || "Pasokan gagal dibuat. Periksa koneksi, lalu buka lagi pratinjaunya.";
        } finally {
            this.state.busy = false;
        }
    }
}
