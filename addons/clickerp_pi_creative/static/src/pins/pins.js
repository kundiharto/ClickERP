import { Component, t, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/**
 * Gambar versi aset dengan pin komentar. Klik pada gambar = menandai posisi (persen) untuk komentar baru
 * pada versi ini (mengisi pos_x/pos_y dan target di rekaman). Pin yang sudah ada datang dari kolom JSON.
 * Opsi: version_field (kolom versi), pins_field (kolom JSON), side ("a" | "b").
 */
export class ImagePins extends Component {
    static template = "clickerp_pi_creative.ImagePins";
    props = useProps({ ...standardFieldProps, options: t.object().optional({}) });

    get versionId() {
        const v = this.props.record.data[this.props.options?.version_field];
        return v ? (Array.isArray(v) ? v[0] : v.id) : false;
    }

    get src() {
        return this.versionId ? `/web/image/clickerp.documents.version/${this.versionId}/datas` : false;
    }

    get pins() {
        try {
            return JSON.parse(this.props.record.data[this.props.options?.pins_field] || "[]");
        } catch {
            return [];
        }
    }

    get side() {
        return this.props.options?.side || "b";
    }

    get chosen() {
        const d = this.props.record.data;
        if (d.target !== this.side || (!d.pos_x && !d.pos_y)) {
            return false;
        }
        return { x: d.pos_x, y: d.pos_y };
    }

    onClick(ev) {
        const rect = ev.currentTarget.getBoundingClientRect();
        const x = Math.round(((ev.clientX - rect.left) / rect.width) * 1000) / 10;
        const y = Math.round(((ev.clientY - rect.top) / rect.height) * 1000) / 10;
        this.props.record.update({ target: this.side, pos_x: x, pos_y: y });
    }
}

registry.category("fields").add("pi_image_pins", {
    component: ImagePins,
    displayName: _t("Gambar dengan pin komentar"),
    supportedTypes: ["char", "text"],
    extractProps: ({ options }) => ({ options }),
});
