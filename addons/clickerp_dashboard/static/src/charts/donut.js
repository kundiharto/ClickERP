import { Component, proxy, t, useProps } from "@odoo/owl";
import { arcPath } from "./geometry";
import { compact, full } from "../format";

const TAU = Math.PI * 2;

/** Donat distribusi. Warna mengikuti urutan tetap; nama, nilai, dan persen selalu tertulis di legenda. */
export class Donut extends Component {
    static template = "clickerp_dashboard.Donut";
    props = useProps({ items: t.array(), total: t.number(), kind: t.string(), currency: t.object(), onSelect: t.function() });

    setup() {
        this.state = proxy({ active: -1 });
    }

    get slices() {
        const gap = this.props.items.length > 1 ? 0.028 : 0;
        let angle = 0;
        return this.props.items.map((item, i) => {
            const size = (item.value / this.props.total) * TAU;
            const start = angle;
            angle += size;
            const pad = Math.min(gap / 2, size / 4);
            return {
                ...item,
                i,
                color: item.other ? "var(--ck-chart-other)" : `var(--ck-chart-${(i % 5) + 1})`,
                path: arcPath(90, 90, 84, 54, start + pad, start + size - pad),
                short: compact(item.value, this.props.kind, this.props.currency),
                full: full(item.value, this.props.kind, this.props.currency),
                percent: `${item.share.toLocaleString("id-ID")}%`,
            };
        });
    }
    get center() {
        const slice = this.slices[this.state.active];
        return slice
            ? { label: slice.label, value: slice.short, sub: slice.percent }
            : { label: "Total", value: compact(this.props.total, this.props.kind, this.props.currency), sub: "" };
    }
}
