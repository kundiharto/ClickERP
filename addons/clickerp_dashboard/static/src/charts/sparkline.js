import { Component, t, useProps } from "@odoo/owl";
import { round, smoothPath } from "./geometry";

const W = 240;
const H = 56;

/** Garis kecil di kartu KPI: hanya bentuk tren, angkanya ada di kartu dan di grafik utama. */
export class Sparkline extends Component {
    static template = "clickerp_dashboard.Sparkline";
    static nextId = 1;
    props = useProps({ points: t.array(), color: t.string().optional("violet") });
    id = `ck-spark-${Sparkline.nextId++}`;

    get coords() {
        const values = this.props.points;
        const max = Math.max(...values, 0);
        const min = Math.min(...values, 0);
        const span = max - min || 1;
        const step = values.length > 1 ? W / (values.length - 1) : 0;
        return values.map((v, i) => [i * step, H - 4 - ((v - min) / span) * (H - 10)]);
    }
    get flat() {
        return !this.props.points.some((v) => v);
    }
    get line() {
        return smoothPath(this.coords);
    }
    get area() {
        const c = this.coords;
        return `${this.line}L${round(c[c.length - 1][0])},${H}L0,${H}Z`;
    }
}
