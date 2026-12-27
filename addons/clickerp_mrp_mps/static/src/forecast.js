import { Component, onWillStart, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { browser } from "@web/core/browser/browser";

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const CHOICES = {
    day: [[7, "7 hari"], [14, "14 hari"], [28, "28 hari"], [56, "56 hari"]],
    week: [[4, "4 minggu"], [8, "8 minggu"], [12, "12 minggu"], [26, "26 minggu"], [52, "52 minggu"]],
    month: [[3, "3 bulan"], [6, "6 bulan"], [12, "12 bulan"]],
};
const UNIT = { day: "hari", week: "minggu", month: "bulan" };
const KEY = "clickerp_mps_history_";

export class ForecastDialog extends Component {
    static template = "clickerp_mrp_mps.ForecastDialog";
    static components = { Dialog };
    props = useProps({ close: t.function(), period: t.string(), load: t.function(), submit: t.function(), done: t.function() });

    setup() {
        const saved = parseInt(browser.localStorage.getItem(KEY + this.props.period), 10);
        this.state = proxy({ rows: [], history: this.choices.some(([n]) => n === saved) ? saved : null, busy: true, error: "" });
        onWillStart(() => this.refresh());
    }
    get choices() {
        return CHOICES[this.props.period];
    }
    get unit() {
        return UNIT[this.props.period];
    }
    get picked() {
        return this.state.rows.filter((r) => r.pick);
    }
    fmt(v) {
        return nf.format(v);
    }
    fail(e) {
        this.state.error = e?.data?.message || "Usulannya gagal dihitung. Periksa koneksi, lalu coba lagi.";
    }
    async refresh() {
        this.state.busy = true;
        this.state.error = "";
        try {
            const preview = await this.props.load(this.state.history);
            this.state.history = preview.history;
            this.state.rows = preview.rows;
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.busy = false;
        }
    }
    async setHistory(ev) {
        this.state.history = parseInt(ev.target.value, 10);
        browser.localStorage.setItem(KEY + this.props.period, this.state.history);
        await this.refresh();
    }
    async confirm() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const ids = this.picked.map((r) => r.line_id);
            const result = await this.props.submit(ids, this.state.history);
            this.props.close();
            this.props.done(ids, result);
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.busy = false;
        }
    }
}
