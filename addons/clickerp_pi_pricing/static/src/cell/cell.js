import { Component, onWillDestroy, proxy, useEffect, useProps } from "@odoo/owl";
import { formatMonetary } from "@web/views/fields/formatters";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { SOURCES, STATUS, pricingPayload } from "../preview_service";
import { PricePanelDialog } from "../panel/panel";

/** Ringkasan harga satu baris: harga aktif, sumber, status, dan tombol "Rincian Harga". */
export class PriceCell extends Component {
    static template = "clickerp_pi_pricing.PriceCell";
    props = useProps({ ...standardFieldProps });

    setup() {
        this.dialog = useService("dialog");
        this.pricing = useService("clickerp_pricing_preview");
        this.state = proxy({ preview: null, loading: false, failed: false });
        this.seq = 0;
        this.savedKey = this.props.record.resId ? this.key : null;
        this.savedPrice = this.storedKey;
        useEffect(() => this.refresh(), () => [this.key, this.storedKey]);
        onWillDestroy(() => this.seq++);
    }
    get record() {
        return this.props.record;
    }
    get key() {
        return JSON.stringify(pricingPayload(this.record));
    }
    /** Berubah hanya ketika server menyimpan hasil hitung baru. */
    get storedKey() {
        const d = this.record.data;
        return JSON.stringify([this.record.resId, d.latest_recommendation_id?.id, d.pricing_status]);
    }

    async refresh() {
        const seq = ++this.seq;
        const saved = this.record.resId && this.storedKey !== this.savedPrice;
        if (saved) {
            this.savedPrice = this.storedKey;
            this.savedKey = this.key;
        }
        if (this.key === this.savedKey || !this.record.data.product_tmpl_id) {
            Object.assign(this.state, { preview: null, loading: false, failed: false });
            return;
        }
        this.state.loading = true;
        try {
            const preview = await this.pricing.preview(pricingPayload(this.record));
            if (seq === this.seq) {
                Object.assign(this.state, { preview, failed: false });
            }
        } catch {
            if (seq === this.seq) {
                Object.assign(this.state, { preview: null, failed: true });
            }
        } finally {
            if (seq === this.seq) {
                this.state.loading = false;
            }
        }
    }

    get hasProduct() {
        return Boolean(this.record.data.product_tmpl_id);
    }
    get statusKey() {
        return this.state.preview ? this.state.preview.status : this.record.data.pricing_status;
    }
    get status() {
        return STATUS[this.statusKey];
    }
    get source() {
        const key = this.state.preview ? this.state.preview.selected.source : this.record.data.price_source;
        return SOURCES[key] || "";
    }
    get price() {
        if (this.state.preview) {
            return this.state.preview.selected.display;
        }
        const value = this.record.data[this.props.name];
        return value ? formatMonetary(value, { currencyId: this.record.data.pricing_currency_id?.id }) : "";
    }
    onDetails() {
        this.dialog.add(PricePanelDialog, {
            record: this.record,
            readonly: Boolean(this.record.data.sale_line_id),
            onChanged: () => {
                const root = this.record.model.root;
                if (!root.dirty) {
                    root.load();
                }
            },
        });
    }
}

registry.category("fields").add("pi_price_cell", {
    component: PriceCell,
    supportedTypes: ["monetary"],
});
