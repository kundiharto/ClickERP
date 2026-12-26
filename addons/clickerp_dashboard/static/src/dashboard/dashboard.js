import { Component, onMounted, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { useDropdownState } from "@web/core/dropdown/dropdown_hooks";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useBus, useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { ActivityCard, KpiCard, ListCard, SplitCard, TrendCard } from "./cards";
import { GlobalSearch } from "./global_search";

const STORAGE = "clickerp.dashboard";

function rangeError(from, to) {
    if (!from || !to) {
        return "Isi kedua tanggal.";
    }
    if (from > to) {
        return "Tanggal mulai harus sebelum tanggal akhir.";
    }
    return (new Date(to) - new Date(from)) / 864e5 >= 1096 ? "Rentang paling panjang 3 tahun." : "";
}

/** Dashboard utama. Server menentukan widget apa yang boleh tampil dan menghitung semua angka; komponen ini hanya menampilkan. */
export class ClickDashboard extends Component {
    static template = "clickerp_dashboard.Dashboard";
    static components = { ActivityCard, Dropdown, DropdownItem, GlobalSearch, KpiCard, ListCard, LucideIcon, SplitCard, TrendCard };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.ui = useService("ui");
        this.periodMenu = useDropdownState();
        let saved = {};
        try {
            saved = JSON.parse(browser.localStorage.getItem(STORAGE)) || {};
        } catch {
            // simpanan rusak: pakai bawaan
        }
        if (saved.period === "custom" && rangeError(saved.from, saved.to)) {
            saved.period = null;
        }
        this.state = proxy({
            layout: null,
            error: "",
            view: saved.view || null,
            period: saved.period || "month",
            from: saved.from || "",
            to: saved.to || "",
            // tanggal yang sedang diketik; baru berlaku setelah "Terapkan tanggal"
            draftFrom: saved.from || "",
            draftTo: saved.to || "",
            customError: "",
            range: null,
            data: {},
            busy: false,
            series: "",
            split: "",
            expanded: false,
            hour: new Date().getHours() + new Date().getMinutes() / 60,
            navbar: !!document.querySelector(".o_main_navbar .o_navbar_breadcrumbs"),
        });
        // Sepulang dari layar penuh (Lantai Produksi, dll.) dashboard dipasang lebih dulu daripada navbar
        useBus(this.env.bus, "CLICKERP:NAVBAR-READY", () => {
            this.state.navbar = true;
        });
        // Rekomendasi selesai dihitung ulang di belakang: kartunya ikut berganti
        useBus(this.env.bus, "CLICKERP:INSIGHTS", () => {
            if (this.state.data.attention) {
                this.reload("attention");
            }
        });
        this.request = 0;
        this.partial = {};
        onMounted(() => {
            document.body.classList.add("ck-dash-on");
            this.env.config?.setDisplayName?.("Ringkasan");
            this.loadLayout();
        });
        onWillUnmount(() => {
            this.request++;
            document.body.classList.remove("ck-dash-on");
        });
    }

    // ---- kepala
    get greeting() {
        const h = this.state.hour;
        const part = h < 4 ? "malam" : h < 11 ? "pagi" : h < 15 ? "siang" : h < 18.5 ? "sore" : "malam";
        return `Selamat ${part}, ${(user.name || "").split(" ")[0]}!`;
    }
    get today() {
        return new Intl.DateTimeFormat("id-ID", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(new Date());
    }
    get periodLabel() {
        return this.state.period === "custom" ? this.state.range?.label || "Pilih tanggal" : this.state.layout.periods.find((p) => p.id === this.state.period)?.label;
    }

    // ---- memuat
    save() {
        const { view, period, from, to } = this.state;
        browser.localStorage.setItem(STORAGE, JSON.stringify({ view, period, from, to }));
    }
    message(e) {
        return e?.data?.message || "Server tidak dapat dihubungi. Periksa koneksi, lalu coba lagi.";
    }
    async loadLayout() {
        const request = ++this.request;
        this.state.error = "";
        try {
            const layout = await this.orm.silent.call("clickerp.dashboard", "get_layout", [this.state.view]);
            if (request !== this.request) {
                return;
            }
            this.state.data = {};
            this.state.layout = layout;
            this.state.view = layout.view;
            this.state.series = layout.series[0]?.id || "";
            this.state.split = layout.splits[0]?.id || "";
            this.state.expanded = false;
            await this.loadAll();
        } catch (e) {
            if (request === this.request) {
                this.state.error = this.message(e);
            }
        }
    }
    spec(code) {
        const options = { trend: { series: this.state.series }, split: { by: this.state.split }, activity: { limit: this.state.expanded ? 40 : 6 } }[code];
        return options ? { code, options } : { code };
    }
    async fetch(codes) {
        const { period, from, to } = this.state;
        return this.orm.silent.call("clickerp.dashboard", "get_data", [codes.map((c) => this.spec(c)), period, from || null, to || null]);
    }
    /** Tiga permintaan terpisah supaya KPI muncul lebih dulu dan rekomendasi yang lebih berat tidak menahan yang lain. */
    async loadAll() {
        const request = ++this.request;
        const { kpis, series, splits, lists, focus } = this.state.layout;
        const middle = [...(series.length ? ["trend"] : []), ...(splits.length ? ["split"] : []), ...lists, "activity"];
        this.state.busy = true;
        await Promise.all([kpis, middle, focus].filter((g) => g.length).map((g) => this.loadGroup(g, request)));
        if (request === this.request) {
            this.state.busy = false;
            this.env.bus.trigger("CLICKERP:BADGES");
        }
    }
    async loadGroup(codes, request = this.request) {
        try {
            const result = await this.fetch(codes);
            if (request === this.request) {
                Object.assign(this.state.data, result.widgets);
                this.state.range = result.period;
            }
        } catch (e) {
            if (request === this.request) {
                for (const code of codes) {
                    this.state.data[code] = { status: "error", message: this.message(e) };
                }
            }
        }
    }
    async retry(code) {
        this.state.data[code] = null;
        await this.loadGroup([code]);
    }
    /** Ganti isi satu kartu; hanya jawaban permintaan terakhir untuk kartu itu yang dipakai. */
    async reload(code) {
        const token = (this.partial[code] = (this.partial[code] || 0) + 1);
        const request = this.request;
        try {
            const result = await this.fetch([code]);
            if (token === this.partial[code] && request === this.request) {
                this.state.data[code] = result.widgets[code];
            }
        } catch (e) {
            if (token === this.partial[code] && request === this.request) {
                this.state.data[code] = { status: "error", message: this.message(e) };
            }
        }
    }

    // ---- pilihan pengguna
    setView(view) {
        if (view !== this.state.view) {
            this.state.view = view;
            this.save();
            this.loadLayout();
        }
    }
    setPeriod(period) {
        this.state.period = period;
        this.save();
        this.loadAll();
    }
    applyCustom() {
        const { draftFrom, draftTo } = this.state;
        this.state.customError = rangeError(draftFrom, draftTo);
        if (!this.state.customError) {
            this.periodMenu.close();
            Object.assign(this.state, { from: draftFrom, to: draftTo });
            this.setPeriod("custom");
        }
    }
    setSeries(id) {
        this.state.series = id;
        this.reload("trend");
    }
    setSplit(id) {
        this.state.split = id;
        this.reload("split");
    }
    expand() {
        this.state.expanded = !this.state.expanded;
        this.reload("activity");
    }

    // ---- telusur ke sumber
    open(action) {
        return action && this.action.doAction(action);
    }
    openItem(item) {
        if (item.action) {
            return this.open(item.action);
        }
        return this.action.doAction({ type: "ir.actions.act_window", res_model: item.model, res_id: item.id, views: [[false, "form"]] });
    }
}

registry.category("actions").add("clickerp_dashboard", ClickDashboard);
