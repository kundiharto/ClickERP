import { Component, t, useProps } from "@odoo/owl";
import { LUCIDE } from "./lucide";

/** Ikon Lucide: `<LucideIcon name="'house'" size="18"/>`. Warna mengikuti teks, garis selalu sama. */
export class LucideIcon extends Component {
    static template = "clickerp_theme.LucideIcon";
    props = useProps({
        name: t.string(),
        size: t.number().optional(20),
        stroke: t.number().optional(1.9),
    });

    get nodes() {
        return LUCIDE[this.props.name] || LUCIDE["circle-dot"];
    }
}
