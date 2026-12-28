import { Component, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { AreaChart } from "@clickerp_dashboard/charts/area_chart";
import { VisualChart } from "@clickerp_dashboard/charts/visual_chart";
import { useNeu } from "@clickerp_theme/theme/neu";
import { WorkPerformance } from "@clickerp_performance/perf/perf";

const RUPIAH = { symbol: "Rp", position: "before", decimals: 0 };

/** Tren 12 bulan: grafik, dan tabel angkanya bagi yang lebih suka membaca. */
export class SalesTrend extends Component {
    static template = "clickerp_sales_marketing_report.Trend";
    static components = { AreaChart };
    props = useProps({ section: Object });
    currency = RUPIAH;
}

/** Perjalanan penawaran sampai lunas: corong, dan tabel angkanya. */
export class SalesFunnel extends Component {
    static template = "clickerp_sales_marketing_report.Funnel";
    static components = { VisualChart };
    props = useProps({ section: Object });
    currency = RUPIAH;
}

/** Layar Laporan Penjualan. Semua angka dan teks berasal dari server; komponen ini hanya memilih periode, cakupan, dan halaman. */
export class SalesReport extends WorkPerformance {
    static template = "clickerp_sales_marketing_report.Page";
    static sections = { trend: SalesTrend, funnel: SalesFunnel };

    setup() {
        super.setup();
        useNeu();
    }

    get service() {
        return "clickerp.sales.report.page";
    }

    /** Hasil terakhir tampil lebih dulu. Bila sudah lama, hitungan barunya berjalan di belakang lalu menggantikannya. */
    fetch(fresh = false) {
        const orm = fresh ? this.orm.silent : this.orm;
        return orm.call(this.service, "view_page", [this.state.page, { ...this.state.params }, fresh]);
    }

    async load() {
        await super.load();
        if (this.state.data?.stale) {
            this.renew();
        }
    }

    async renew() {
        const request = this.request;
        this.state.renewing = request;
        try {
            const data = await this.fetch(true);
            if (request === this.request) {
                this.state.data = data;
            }
        } catch (e) {
            if (request === this.request) {
                this.notification.add(e?.data?.message || "Angka terbaru belum bisa dihitung. Yang tampil hasil terakhir.", { type: "warning" });
            }
        } finally {
            if (this.state.renewing === request) {
                this.state.renewing = 0;
            }
        }
    }

    get renewing() {
        return Boolean(this.state.renewing) && this.state.renewing === this.request;
    }

    get updated() {
        const at = new Date(`${this.state.data.updated_at.replace(" ", "T")}Z`);
        const time = at.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
        const today = at.toDateString() === new Date().toDateString();
        return today ? `Diperbarui pukul ${time}` : `Diperbarui ${at.toLocaleDateString("id-ID", { day: "numeric", month: "short" })}, ${time}`;
    }

    /** Periode yang sedang dilihat ikut terbawa ke halaman lain. */
    get carried() {
        const { kind, year, number } = this.state.data?.period || {};
        return year ? { kind, year, number } : {};
    }

    run(target) {
        if (target.window) {
            // Setelah jendela kecil ditutup, tanggal tindak lanjut yang baru langsung tampil.
            return this.action.doAction(target.window, target.window.target === "new" ? { onClose: () => this.load() } : {});
        }
        const { page, params } = this.state;
        this.state.trail = [...this.state.trail, { page, params }];
        return this.show(target.page, { ...this.carried, ...target.params });
    }

    change(values) {
        const { scope } = this.state.data;
        this.state.params = { ...this.carried, scope, ...values };
        return this.load();
    }

    setKind(kind) {
        const { number } = this.state.data.period;
        const from = this.state.data.period.kind;
        const month = from === "month" ? number : from === "quarter" ? number * 3 : 12;
        return this.change({ kind, number: kind === "month" ? month : kind === "quarter" ? Math.ceil(month / 3) : 1 });
    }

    download(type) {
        const { data } = this.state;
        const query = new URLSearchParams({ ...this.carried, scope: data.scope });
        if (data.locked && this.state.params.report_id) {
            query.set("report_id", this.state.params.report_id);
        }
        window.open(`/clickerp/laporan-penjualan/${data.page}.${type}?${query}`, "_blank");
    }

    async lock(revise) {
        this.state.busy = true;
        try {
            const action = await this.orm.call(this.service, "lock_period", [this.carried, revise]);
            await this.action.doAction(action, { onClose: () => this.load() });
        } catch (e) {
            this.notification.add(e?.data?.message || "Periode belum bisa dikunci. Coba lagi.", { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    /** Untuk metrik yang makin kecil makin baik, turun berarti hijau. */
    changeClass(change) {
        return super.changeClass({ value: change.good ?? change.value });
    }
}

registry.category("actions").add("clickerp_sales_report", SalesReport);
