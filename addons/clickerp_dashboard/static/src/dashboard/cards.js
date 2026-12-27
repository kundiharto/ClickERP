import { Component, onMounted, onWillUnmount, proxy, t, useEffect, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { deserializeDateTime } from "@web/core/l10n/dates";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { AreaChart } from "../charts/area_chart";
import { Sparkline } from "../charts/sparkline";
import { VisualChart } from "../charts/visual_chart";
import { VISUALS } from "../charts/visuals";
import { canMove } from "../charts/motion";
import { compact, full, initials, percent, tint } from "../format";

const COUNT = 1000; // lama angka KPI menghitung naik

/** Pil perubahan. good: "up" (naik = baik), "down" (turun = baik), atau null (netral, mis. pembelian). */
export class ChangePill extends Component {
    static template = "clickerp_dashboard.ChangePill";
    static components = { LucideIcon };
    props = useProps({ value: t.any(), good: t.any().optional("up") });

    get tone() {
        const { value, good } = this.props;
        if (!value || !good) {
            return "neutral";
        }
        return value > 0 === (good === "up") ? "good" : "bad";
    }
    get icon() {
        return !this.props.value ? "minus" : this.props.value > 0 ? "arrow-up" : "arrow-down";
    }
    get text() {
        return percent(this.props.value);
    }
    get spoken() {
        const v = this.props.value;
        return !v ? "Tidak berubah" : `${v > 0 ? "Naik" : "Turun"} ${percent(v)}`;
    }
}

/** Kerangka kartu: judul, keterangan sumber, dan keadaan memuat / kosong / tidak tersedia / galat yang seragam. */
export class Card extends Component {
    static template = "clickerp_dashboard.Card";
    static components = { LucideIcon };
    props = useProps({
        title: t.string(),
        source: t.string().optional(""),
        data: t.any().optional(),
        empty: t.boolean().optional(false),
        emptyText: t.string().optional("Belum ada data pada rentang waktu ini."),
        emptyIcon: t.string().optional("inbox"),
        busy: t.boolean().optional(false),
        skeleton: t.string().optional("list"),
        class: t.string().optional(""),
        retry: t.function(),
        slots: t.object().optional(),
    });

    get status() {
        const data = this.props.data;
        if (!data) {
            return "loading";
        }
        return data.status === "ok" && this.props.empty ? "empty" : data.status;
    }
}

export class KpiCard extends Component {
    static template = "clickerp_dashboard.KpiCard";
    static components = { ChangePill, LucideIcon, Sparkline };
    props = useProps({ meta: t.object(), data: t.any().optional(), currency: t.object(), busy: t.boolean(), open: t.function(), retry: t.function() });

    setup() {
        this.state = proxy({ shown: null });
        this.counted = false;
        useEffect(() => {
            const data = this.props.data;
            if (data?.status === "ok") {
                this.count(data.value);
            }
        });
        onWillUnmount(() => {
            browser.cancelAnimationFrame(this.frame);
            browser.clearTimeout(this.timer);
        });
    }

    /** Hitung naik hanya saat pertama kali tampil; perubahan rentang waktu langsung memakai angka akhirnya. */
    count(target) {
        if (this.counted || !canMove() || !target) {
            browser.cancelAnimationFrame(this.frame);
            this.counted = true;
            this.state.shown = target;
            return;
        }
        this.counted = true;
        const started = performance.now();
        const step = (now) => {
            if (this.props.data?.status !== "ok") {
                return; // tampilan diganti saat angka masih bergerak: data dikosongkan sampai jawaban baru tiba
            }
            const p = Math.min(1, (now - started) / COUNT);
            const eased = 1 - Math.pow(1 - p, 3);
            this.state.shown = p === 1 ? target : this.props.data.kind === "money" ? target * eased : Math.round(target * eased);
            if (p < 1) {
                this.frame = browser.requestAnimationFrame(step);
            }
        };
        this.frame = browser.requestAnimationFrame(step);
        // tab yang disembunyikan menghentikan animasi: pastikan angka akhir tetap tampil
        this.timer = browser.setTimeout(() => {
            browser.cancelAnimationFrame(this.frame);
            this.state.shown = this.props.data?.value ?? target;
        }, COUNT + 500);
    }

    get value() {
        const { data, currency } = this.props;
        return compact(this.state.shown ?? data.value, data.kind, currency);
    }
    get fullValue() {
        return full(this.props.data.value, this.props.data.kind, this.props.currency);
    }
    get hasChange() {
        const { data } = this.props;
        return data?.status === "ok" && !data.alert && data.change !== null && data.change !== undefined;
    }
    get alertMoney() {
        const { data, currency } = this.props;
        return data.caption_money ? compact(data.caption_money, "money", currency) : "";
    }
}

export class TrendCard extends Component {
    static template = "clickerp_dashboard.TrendCard";
    static components = { AreaChart, Card, ChangePill, LucideIcon };
    props = useProps({ data: t.any().optional(), period: t.any().optional(), series: t.array(), selected: t.string(), currency: t.object(), busy: t.boolean(), select: t.function(), open: t.function(), retry: t.function() });

    setup() {
        this.state = proxy({ current: true, previous: true, table: false });
    }
    toggle(which) {
        const other = which === "current" ? "previous" : "current";
        // paling sedikit satu garis tetap tampil
        if (this.state[which] && !this.state[other]) {
            this.state[other] = true;
        }
        this.state[which] = !this.state[which];
    }
    get good() {
        return this.props.selected === "purchase" || this.props.selected === "leave" || this.props.selected === "activity" ? null : "up";
    }
    text(value) {
        return compact(value, this.props.data.kind, this.props.currency);
    }
    get rows() {
        const d = this.props.data;
        const f = (v) => full(v, d.kind, this.props.currency);
        return d.labels.map((l, i) => ({ i, title: l.title, value: f(d.points[i]), prevTitle: l.prev_title, prev: f(d.prev_points[i]) }));
    }
}

/** Kartu bergambar: perkiraan, corong, peta, komposisi, dan lainnya. Isinya selalu bisa dibaca juga sebagai tabel. */
export class VisualCard extends Component {
    static template = "clickerp_dashboard.VisualCard";
    static components = { Card, LucideIcon, VisualChart };
    props = useProps({
        type: t.string(),
        meta: t.object(),
        data: t.any().optional(),
        period: t.any().optional(),
        splits: t.array().optional(() => []),
        selected: t.string().optional(""),
        currency: t.object(),
        busy: t.boolean(),
        select: t.function().optional(() => () => {}),
        open: t.function(),
        retry: t.function(),
    });

    setup() {
        this.state = proxy({ table: false });
    }
    get visual() {
        return VISUALS[this.props.type];
    }
    get ready() {
        return this.props.data?.status === "ok" && !this.props.data.empty;
    }
    get source() {
        return this.props.meta.source || this.props.data?.source || "";
    }
    get emptyText() {
        return this.props.data?.empty_text || (this.props.data?.current ? "Belum ada yang bisa dikelompokkan." : "Belum ada data pada rentang waktu ini.");
    }
    get sub() {
        return this.visual.sub(this.props.data, this.props.period?.label || "");
    }
    get legend() {
        return this.visual.legend?.(this.props.data) || [];
    }
    get facts() {
        return this.visual.facts?.(this.props.data, this.props.currency) || [];
    }
    get table() {
        return this.visual.table(this.props.data, this.props.currency);
    }
}

export class ListCard extends Component {
    static template = "clickerp_dashboard.ListCard";
    static components = { Card, ChangePill, LucideIcon };
    props = useProps({ meta: t.object(), data: t.any().optional(), currency: t.object(), busy: t.boolean(), openItem: t.function(), open: t.function(), retry: t.function() });

    setup() {
        this.tint = tint;
        this.initials = initials;
    }
    value(item) {
        return compact(item.value, item.kind, this.props.currency);
    }
    fullValue(item) {
        return full(item.value, item.kind, this.props.currency);
    }
}

export class ActivityCard extends Component {
    static template = "clickerp_dashboard.ActivityCard";
    static components = { Card, LucideIcon };
    props = useProps({ meta: t.object(), data: t.any().optional(), expanded: t.boolean(), busy: t.boolean(), openItem: t.function(), expand: t.function(), retry: t.function() });

    setup() {
        this.state = proxy({ now: Date.now() });
        onMounted(() => (this.timer = browser.setInterval(() => (this.state.now = Date.now()), 60000)));
        onWillUnmount(() => browser.clearInterval(this.timer));
    }
    ago(at) {
        const when = deserializeDateTime(at);
        const minutes = Math.max(0, Math.floor((this.state.now - when.toMillis()) / 60000));
        if (minutes < 1) {
            return "Baru saja";
        }
        if (minutes < 60) {
            return `${minutes} mnt lalu`;
        }
        if (minutes < 60 * 24) {
            return `${Math.floor(minutes / 60)} jam lalu`;
        }
        const days = Math.floor(minutes / 1440);
        return days < 7 ? `${days} hari lalu` : when.setLocale("id").toFormat("d LLL");
    }
    exact(at) {
        return deserializeDateTime(at).setLocale("id").toFormat("d LLLL yyyy, HH.mm");
    }
}
