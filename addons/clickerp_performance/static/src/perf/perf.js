import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { GuideLinks } from "@clickerp_guide/navigation";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const WIDTH = 640, HEIGHT = 220, LEFT = 34, BOTTOM = 26, TOP = 10;

/** Garis nilai 0-100. Periode tanpa data memutus garis, tidak digambar sebagai nol. */
export class ScoreTrend extends Component {
    static template = "clickerp_performance.ScoreTrend";
    props = useProps({ section: Object });

    get viewBox() {
        return `0 0 ${WIDTH} ${HEIGHT}`;
    }

    get grid() {
        return [0, 25, 50, 75, 100].map((value) => ({ value, y: this.y(value) }));
    }

    get labels() {
        const { labels } = this.props.section;
        const step = Math.ceil(labels.length / 6);
        return labels.map((text, i) => ({ text, x: this.x(i), show: (labels.length - 1 - i) % step === 0 }));
    }

    get lines() {
        return this.props.section.series.map((serie) => {
            const points = serie.values.map((v, i) => (v === null ? null : { x: this.x(i), y: this.y(v), value: v, label: this.props.section.labels[i] }));
            const path = points.map((p, i) => (p ? `${points[i - 1] ? "L" : "M"}${p.x},${p.y}` : "")).join("");
            return { ...serie, path, points: points.filter(Boolean) };
        });
    }

    x(index) {
        const count = this.props.section.labels.length;
        return count < 2 ? (WIDTH + LEFT) / 2 : LEFT + 12 + (index * (WIDTH - LEFT - 40)) / (count - 1);
    }

    y(value) {
        return TOP + (1 - value / 100) * (HEIGHT - TOP - BOTTOM);
    }
}

/** Layar Kinerja Kerja. Angka, warna, dan tujuan klik dihitung server; komponen ini hanya menggambar dan berpindah halaman. */
export class WorkPerformance extends Component {
    static template = "clickerp_performance.Page";
    static components = { GuideLinks, LucideIcon, ScoreTrend };
    /** Komponen tambahan untuk bagian bertipe "component", diisi layar lain yang memakai kerangka ini. */
    static sections = {};
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        const { page = "my", ...params } = this.props.action.params || {};
        this.state = proxy({ page, params, trail: [], loading: true, busy: false, data: null, error: "", open: "" });
        this.request = 0;
        onMounted(() => this.load());
    }

    /** Model yang menyusun halaman. Layar lain cukup menggantinya. */
    get service() {
        return "clickerp.work.dashboard";
    }

    fetch() {
        return this.orm.call(this.service, "get_page", [this.state.page, { ...this.state.params }]);
    }

    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.fetch();
            if (request === this.request) {
                this.state.data = data;
                this.env.config?.setDisplayName?.(data.title);
            }
        } catch (e) {
            if (request === this.request) {
                this.state.data = null;
                this.state.error = e?.data?.message || "Halaman gagal dimuat. Periksa koneksi, lalu coba lagi.";
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }

    show(page, params) {
        Object.assign(this.state, { page, params, data: null, open: "" });
        return this.load();
    }

    /** Tujuan klik: halaman di layar ini, atau daftar dokumen. Periode yang sedang dilihat ikut terbawa. */
    run(target) {
        if (target.window) {
            return this.action.doAction(target.window);
        }
        const { page, params } = this.state;
        this.state.trail = [...this.state.trail, { page, params }];
        return this.show(target.page, { period_id: params.period_id, ...target.params });
    }

    back() {
        const last = this.state.trail.at(-1);
        this.state.trail = this.state.trail.slice(0, -1);
        return this.show(last.page, last.params);
    }

    setPeriod(ev) {
        this.state.params = { ...this.state.params, period_id: parseInt(ev.target.value) };
        return this.load();
    }

    async recompute() {
        this.state.busy = true;
        try {
            await this.orm.call("clickerp.work.dashboard", "recompute", [this.state.data.period.id]);
            this.notification.add("Hasil sudah dihitung ulang.", { type: "success" });
            await this.load();
        } catch (e) {
            this.notification.add(e?.data?.message || "Penghitungan gagal. Coba lagi.", { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async press(button) {
        const result = await this.orm.call(button.model || "clickerp.sla.instance", button.method, [[button.id]]);
        if (result?.type) {
            // Aksi dari pemanggilan langsung belum membawa daftar tampilan; peladen hanya melengkapinya untuk tombol formulir.
            if (result.type === "ir.actions.act_window" && !result.views) {
                result.views = result.view_mode.split(",").map((mode) => [false, mode]);
            }
            await this.action.doAction(result, { onClose: () => this.load() });
        } else {
            await this.load();
        }
    }

    toggle(key) {
        this.state.open = this.state.open === key ? "" : key;
    }

    isCell(value) {
        return value !== null && typeof value === "object";
    }

    width(value, max = 100) {
        return `width: ${Math.min(100, Math.max(0, (100 * (value || 0)) / (max || 100)))}%`;
    }

    /** Batas kanan batang: minimal 100, atau nilai terbesar bila lebih. */
    top(section) {
        return Math.max(section.mark ? 100 : 0, ...section.items.map((item) => item.value || 0)) || 100;
    }

    place(segment) {
        return `left: ${segment.left}%; width: ${Math.max(segment.width, 0.4)}%`;
    }

    changeClass(change) {
        return change.value > 0 ? "ck-pill-good" : change.value < 0 ? "ck-pill-bad" : "ck-pill-neutral";
    }

    changeText(change) {
        return `${change.value > 0 ? "naik" : change.value < 0 ? "turun" : "tetap,"} ${change.text}`;
    }
}

registry.category("actions").add("clickerp_performance", WorkPerformance);
