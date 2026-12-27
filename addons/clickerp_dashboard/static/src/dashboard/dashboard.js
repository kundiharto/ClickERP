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
import { useNeu } from "@clickerp_theme/theme/neu";
import { VISUALS } from "../charts/visuals";
import { ActivityCard, KpiCard, ListCard, TrendCard, VisualCard } from "./cards";
import { GlobalSearch } from "./global_search";

const STORAGE = "clickerp.dashboard";
// Lebar kartu, dari 20 bagian. Baris yang tidak penuh direntangkan, jadi tidak ada lubang kosong di susunan apa pun.
const SPAN = { kpi: 4, forecast: 9, sales_target: 5, split: 6, funnel: 7, provinces: 13, order_calendar: 14, order_hours: 6, goods_flow: 8, team_scores: 6, trend: 13, activity: 7 };
const FIRST = 4; // kartu yang langsung terlihat; sisanya diambil sesudahnya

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
    static components = { ActivityCard, Dropdown, DropdownItem, GlobalSearch, KpiCard, ListCard, LucideIcon, TrendCard, VisualCard };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        useNeu();
        this.orm = useService("orm");
        this.action = useService("action");
        this.ui = useService("ui");
        this.notification = useService("notification");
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
            old: {}, // kartu yang masih menampilkan angka sebelumnya
            series: "",
            split: "",
            expanded: false,
            arranging: false,
            dragged: null,
            over: null,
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
            this.state.arranging = false;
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
    /** KPI dan kartu yang langsung terlihat lebih dulu, sisanya menyusul: layar terisi tanpa menunggu yang berat.
     * `periodOnly`: rentang waktu diganti, jadi kartu yang angkanya tidak bergantung padanya tidak diambil ulang. */
    async loadAll(periodOnly = false) {
        const request = ++this.request;
        const { cards, kpis, widgets } = this.state.layout;
        const wanted = periodOnly === true ? cards.filter((c) => !widgets[c].fixed || this.state.data[c]?.status !== "ok") : cards;
        const charts = wanted.filter((c) => !kpis.includes(c));
        const rest = charts.slice(FIRST);
        const half = Math.ceil(rest.length / 2);
        const waves = [[wanted.filter((c) => kpis.includes(c)), charts.slice(0, FIRST)], [rest.slice(0, half), rest.slice(half)]];
        this.state.busy = true;
        this.state.old = Object.fromEntries(wanted.filter((c) => this.state.data[c]).map((c) => [c, true]));
        for (const wave of waves) {
            await Promise.all(wave.filter((g) => g.length).map((g) => this.loadGroup(g, request)));
            if (request !== this.request) {
                return;
            }
        }
        this.state.busy = false;
        this.state.old = {};
        this.env.bus.trigger("CLICKERP:BADGES");
    }
    async loadGroup(codes, request = this.request) {
        try {
            const result = await this.fetch(codes);
            if (request === this.request) {
                Object.assign(this.state.data, result.widgets);
                codes.forEach((c) => delete this.state.old[c]);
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
        this.loadAll(true);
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

    // ---- susunan kartu, tersimpan untuk pengguna ini saja
    kind(code) {
        const { kpis } = this.state.layout;
        return kpis.includes(code) ? "kpi" : code === "trend" || code === "activity" ? code : VISUALS[code] ? "visual" : "list";
    }
    span(code) {
        return SPAN[this.kind(code)] || SPAN[code] || 6;
    }
    name(code) {
        return { trend: "Kinerja Bisnis", split: "Komposisi" }[code] || this.state.layout.widgets[code].label;
    }
    /** Judul "Komposisi" lebih jelas daripada nama widgetnya. */
    meta(code) {
        return code === "split" ? { ...this.state.layout.widgets.split, label: this.name(code), source: this.state.data.split?.source || "" } : this.state.layout.widgets[code];
    }
    async arrange(cards, hidden = this.state.layout.hidden) {
        Object.assign(this.state.layout, { cards, hidden, arranged: true });
        try {
            await this.orm.silent.call("clickerp.dashboard", "save_arrangement", [this.state.view, cards, hidden]);
        } catch (e) {
            this.notification.add(this.message(e), { type: "danger" });
        }
    }
    move(code, target) {
        const cards = this.state.layout.cards.filter((c) => c !== code);
        cards.splice(this.state.layout.cards.indexOf(target), 0, code);
        return this.arrange(cards);
    }
    shift(code, step) {
        const { cards } = this.state.layout;
        const target = cards[cards.indexOf(code) + step];
        return target && this.move(code, target);
    }
    hide(code) {
        return this.arrange(this.state.layout.cards.filter((c) => c !== code), [...this.state.layout.hidden, code]);
    }
    async reveal(code) {
        const saved = this.arrange([...this.state.layout.cards, code], this.state.layout.hidden.filter((c) => c !== code));
        if (!this.state.data[code]) {
            await this.loadGroup([code]);
        }
        return saved;
    }
    async restore() {
        try {
            await this.orm.silent.call("clickerp.dashboard", "save_arrangement", [this.state.view]);
            await this.loadLayout();
        } catch (e) {
            this.notification.add(this.message(e), { type: "danger" });
        }
    }
    onDragStart(ev, code) {
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", code);
        this.state.dragged = code;
    }
    onDragOver(ev, code) {
        if (this.state.dragged) {
            ev.preventDefault();
            this.state.over = code;
        }
    }
    onDrop(ev, code) {
        const { dragged } = this.state;
        ev.preventDefault();
        this.onDragEnd();
        if (dragged && dragged !== code) {
            this.move(dragged, code);
        }
    }
    onDragEnd() {
        this.state.dragged = null;
        this.state.over = null;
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
