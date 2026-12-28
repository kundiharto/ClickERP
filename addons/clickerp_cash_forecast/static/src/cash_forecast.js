import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const FIRST = 25;

/** Prakiraan arus kas per minggu. Semua hitungannya di server; layar ini membuka rincian dan mengirim perubahan tanggal. */
export class CashForecast extends Component {
    static template = "clickerp_cash_forecast.Page";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({ data: null, busy: true, error: "", open: null, moving: null, all: false });
        onMounted(() => this.run("get_page"));
    }

    async run(method, args = []) {
        this.state.busy = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call("clickerp.cash.plan", method, args);
            this.state.moving = null;
        } catch (e) {
            const message = e?.data?.message || "Prakiraan gagal dimuat. Periksa koneksi, lalu coba lagi.";
            if (this.state.data) {
                this.notification.add(message, { type: "danger" });
            } else {
                this.state.error = message;
            }
        } finally {
            this.state.busy = false;
        }
    }

    toggle(week, into) {
        const { open } = this.state;
        this.state.open = open && open.week === week && open.into === into ? null : { week, into };
        this.state.moving = null;
        this.state.all = false;
    }
    isOpen(week, into) {
        const { open } = this.state;
        return Boolean(open) && open.week === week && open.into === into;
    }
    rowsOf(week, into) {
        return this.state.data.items.filter((item) => item.counted && item.week === week && item.into === into);
    }
    shown(rows) {
        return this.state.all ? rows : rows.slice(0, FIRST);
    }
    /** Jumlah per jenis, dari yang terbesar. */
    totals(rows) {
        const sums = {};
        for (const row of rows) {
            sums[row.kind] = (sums[row.kind] || 0) + row.size;
        }
        const money = (value) => `${this.state.data.symbol} ${Math.round(value).toLocaleString("id-ID")}`;
        return Object.entries(sums).sort((a, b) => b[1] - a[1]).map(([kind, sum]) => `${kind} ${money(sum)}`);
    }
    get left() {
        return this.state.data.items.filter((item) => !item.counted);
    }
    get verdict() {
        const { low_label: low, careful_label: careful, limit } = this.state.data;
        if (low) {
            return { tone: "danger", text: `Saldo diperkirakan di bawah batas aman mulai minggu ${low}. Klik angkanya untuk melihat apa yang bisa ditagih lebih awal atau digeser.` };
        }
        if (careful) {
            return { tone: "warning", text: `Cukup bila pelanggan membayar seperti biasa. Bila mereka lebih lambat, saldo turun di bawah batas aman mulai minggu ${careful}.` };
        }
        return limit ? { tone: "success", text: "Saldo diperkirakan tetap di atas batas aman, juga bila pelanggan membayar lebih lambat." } : null;
    }

    openDocument(item) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: item.model, res_id: item.res_id, views: [[false, "form"]] });
    }
    /** Tahun yang baru diketik sebagian terbaca sebagai tanggal lampau, jadi diabaikan sampai lengkap. */
    move(item, value) {
        return value >= this.state.data.today && value !== item.date ? this.run("shift", [item.key, value]) : undefined;
    }
    openRoutines() {
        return this.action.doAction("clickerp_cash_forecast.action_cash_routine");
    }
    async openSettings() {
        return this.action.doAction(await this.orm.call("clickerp.cash.plan", "open_settings", []));
    }
}

registry.category("actions").add("clickerp_cash_forecast", CashForecast);
