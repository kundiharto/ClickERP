import { Component, onMounted, onWillUnmount, proxy, signal, t, useProps } from "@odoo/owl";
import { niceScale, round, smoothPath } from "./geometry";
import { compact, full } from "../format";

/** Grafik area dengan pembanding putus-putus, garis bantu + tooltip (tetikus, sentuh, dan tombol panah).
 * Titik pembanding boleh null: bulan tanpa riwayat tidak digambar sebagai nol. */
export class AreaChart extends Component {
    static template = "clickerp_dashboard.AreaChart";
    static nextId = 1;
    props = useProps({
        points: t.array(),
        previous: t.array(),
        labels: t.array(),
        kind: t.string(),
        currency: t.object(),
        name: t.string(),
        showCurrent: t.boolean().optional(true),
        showPrevious: t.boolean().optional(true),
    });
    root = signal.ref();
    id = `ck-area-${AreaChart.nextId++}`;

    setup() {
        this.state = proxy({ width: 0, hover: -1 });
        onMounted(() => {
            this.observer = new ResizeObserver(([entry]) => {
                const width = Math.floor(entry.contentRect.width);
                if (width && width !== this.state.width) {
                    this.state.width = width;
                }
            });
            this.observer.observe(this.root());
            this.state.width = Math.floor(this.root().clientWidth);
        });
        onWillUnmount(() => this.observer?.disconnect());
    }

    get height() {
        return this.state.width < 480 ? 250 : 330;
    }
    get box() {
        const left = this.state.width < 480 ? 58 : 74;
        return { left, right: this.state.width - 14, top: 14, bottom: this.height - 30 };
    }
    get scale() {
        const values = [...(this.props.showCurrent ? this.props.points : []), ...(this.props.showPrevious ? this.props.previous : [])];
        return niceScale(Math.min(...values, 0), Math.max(...values, 0), 5, this.props.kind === "int");
    }
    x(i) {
        const n = this.props.points.length;
        const { left, right } = this.box;
        return n < 2 ? (left + right) / 2 : left + 8 + (i * (right - left - 8)) / (n - 1);
    }
    y(v) {
        const { from, to } = this.scale;
        const { top, bottom } = this.box;
        return bottom - ((v - from) / (to - from)) * (bottom - top);
    }
    coords(values) {
        return values.map((v, i) => [round(this.x(i)), round(this.y(v))]);
    }
    get line() {
        return smoothPath(this.coords(this.props.points));
    }
    get previousLine() {
        return smoothPath(this.coords(this.props.previous).filter((_, i) => this.props.previous[i] !== null));
    }
    get area() {
        const zero = round(this.y(0));
        const c = this.coords(this.props.points);
        return `${this.line}L${c[c.length - 1][0]},${zero}L${c[0][0]},${zero}Z`;
    }
    get yTicks() {
        return this.scale.ticks.map((v) => ({ v, y: round(this.y(v)), text: compact(v, this.props.kind, this.props.currency) }));
    }
    get xTicks() {
        const n = this.props.labels.length;
        const room = Math.max(2, Math.floor((this.box.right - this.box.left) / 78));
        const every = Math.ceil(n / room);
        const out = [];
        for (let i = 0; i < n; i += every) {
            out.push({ i, x: round(this.x(i)), text: this.props.labels[i].label });
        }
        return out;
    }

    // ---- penunjuk
    get hover() {
        const i = this.state.hover;
        if (i < 0 || i >= this.props.points.length) {
            return null;
        }
        const x = this.x(i);
        const { kind, currency, points, previous, labels } = this.props;
        const main = this.props.showCurrent ? points[i] : previous[i];
        const width = 196;
        return {
            x: round(x),
            y: round(this.y(points[i])),
            py: previous[i] === null ? null : round(this.y(previous[i])),
            title: labels[i].title,
            prevTitle: labels[i].prev_title,
            value: full(points[i], kind, currency),
            prevValue: previous[i] === null ? "Belum ada riwayat" : full(previous[i], kind, currency),
            style: `left:${Math.min(Math.max(x - width / 2, 0), Math.max(this.state.width - width, 0))}px;` +
                (this.y(main) > 130 ? `top:${round(this.y(main) - 16)}px;transform:translateY(-100%);` : `top:${round(this.y(main) + 18)}px;`),
        };
    }
    onPointer(ev) {
        const rect = this.root().getBoundingClientRect();
        const n = this.props.points.length;
        const ratio = (ev.clientX - rect.left - this.x(0)) / (this.x(n - 1) - this.x(0) || 1);
        this.state.hover = Math.min(n - 1, Math.max(0, Math.round(ratio * (n - 1))));
    }
    onLeave() {
        this.state.hover = -1;
    }
    onKeydown(ev) {
        const move = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
        if (move) {
            ev.preventDefault();
            const n = this.props.points.length;
            const from = this.state.hover < 0 ? (move > 0 ? -1 : n) : this.state.hover;
            this.state.hover = Math.min(n - 1, Math.max(0, from + move));
        } else if (ev.key === "Escape") {
            this.state.hover = -1;
        }
    }
}
