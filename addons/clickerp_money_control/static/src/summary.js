import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { RecordSelector } from "@web/core/record_selectors/record_selector";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** Ringkasan uang masuk dan pengembalian. Semua angka, teks, dan tujuan kliknya disusun server; layar ini hanya menyaring dan membuka daftarnya. */
export class MoneySummary extends Component {
    static template = "clickerp_money_control.Summary";
    static components = { RecordSelector };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ data: null, filters: this.props.state?.filters || { period: "days30" }, loading: true, error: "" });
        this.request = 0;
        onMounted(() => this.load());
    }

    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("clickerp.money.summary", "get_page", [{ ...this.state.filters }]);
            if (request === this.request) {
                this.state.data = data;
                this.state.filters = data.filters;
            }
        } catch (e) {
            if (request === this.request) {
                this.state.error = e?.data?.message || "Ringkasan gagal dimuat. Periksa koneksi, lalu coba lagi.";
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }

    set(name, value) {
        this.state.filters = { ...this.state.filters, [name]: value };
        // Rentang pilihan sendiri baru dihitung setelah kedua tanggalnya terisi.
        if (this.state.filters.period !== "custom" || (this.state.filters.date_from && this.state.filters.date_to)) {
            return this.load();
        }
    }

    /** Saringan yang tampil. Yang hanya punya satu pilihan tidak ditampilkan. */
    get fields() {
        const { options } = this.state.data;
        const custom = this.state.filters.period === "custom";
        const pick = (name, label, rows) => ({ name, label, rows: [["", "Semua"], ...rows] });
        return [
            { name: "period", label: "Periode", rows: options.periods },
            ...(custom ? [{ name: "date_from", label: "Dari" }, { name: "date_to", label: "Sampai" }] : []),
            ...(options.companies.length ? [pick("company", "Perusahaan", options.companies)] : []),
            ...(options.journals.length > 1 ? [pick("journal", "Rekening", options.journals)] : []),
            { name: "partner", label: "Pelanggan" },
            ...(options.currencies.length > 1 ? [pick("currency", "Mata uang", options.currencies)] : []),
            pick("user", "Petugas", options.users),
            pick("type", "Jenis pengembalian", options.types),
            pick("state", "Status pengembalian", options.states),
        ];
    }

    chosen(name, value) {
        return String(this.state.filters[name] || "") === String(value);
    }

    change(ev) {
        return this.set(ev.target.name, ev.target.value);
    }

    clear() {
        this.state.filters = { period: "days30" };
        return this.load();
    }

    get filtered() {
        return Object.entries(this.state.filters).some(([name, value]) => value && !["period", "date_from", "date_to"].includes(name)) || this.state.filters.period !== "days30";
    }

    open(target) {
        return this.action.doAction(target);
    }

    width(count) {
        const top = Math.max(...this.state.data.causes.map((row) => row.count), 1);
        return `width: ${Math.round((100 * count) / top)}%`;
    }
}

registry.category("actions").add("clickerp_money_summary", MoneySummary);
