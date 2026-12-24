import { Component, onWillDestroy, proxy, t, useEffect, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { CONFIDENCE, SOURCES, STATUS, pricingPayload } from "../preview_service";
import { OverrideDialog } from "./override_dialog";

const errorText = (error) => error.data?.message || "Server tidak dapat dihubungi. Periksa koneksi lalu coba lagi.";

/**
 * Panel tiga jangkar harga. Semua angka dan hak lihat ditentukan server; komponen ini hanya menampilkan.
 * Baris tersimpan tanpa perubahan → tindakan langsung ke server. Baris yang sedang diedit → "Terapkan" mengisi formulir
 * dan ikut tersimpan bersama inquiry.
 */
export class PricePanel extends Component {
    static template = "clickerp_pi_pricing.PricePanel";
    props = useProps({ ...standardWidgetProps, onChanged: t.function().optional() });

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.pricing = useService("clickerp_pricing_preview");
        this.state = proxy({ data: null, loading: true, busy: false, error: "", access: { sales: false, cost: false }, savedKey: null });
        this.seq = 0;
        this.changed = false;
        this.pricing.access().then((access) => (this.state.access = access));
        useEffect(() => this.load(), () => [this.key]);
        onWillDestroy(() => {
            this.seq++;
            if (this.changed) {
                this.props.onChanged?.();
            }
        });
    }

    get record() {
        return this.props.record;
    }
    get payload() {
        return pricingPayload(this.record);
    }
    get key() {
        return JSON.stringify(this.payload);
    }
    /** Baris sudah tersimpan dan tidak ada masukan harga yang berubah sejak dibuka. */
    get isSaved() {
        return Boolean(this.record.resId) && !this.record.dirty && !this.record.model.root.dirty;
    }

    async load() {
        const seq = ++this.seq;
        if (!this.payload.product_tmpl_id) {
            Object.assign(this.state, { data: null, loading: false, error: "" });
            return;
        }
        this.state.loading = true;
        try {
            const data = this.isSaved
                ? await this.orm.silent.call("pi.inquiry.line", "pricing_panel", [[this.record.resId]])
                : await this.pricing.preview(this.payload);
            if (seq === this.seq) {
                Object.assign(this.state, { data, error: "" });
            }
        } catch (error) {
            if (seq === this.seq) {
                this.state.error = errorText(error);
            }
        } finally {
            if (seq === this.seq) {
                this.state.loading = false;
            }
        }
    }

    // ---- tampilan
    get data() {
        return this.state.data;
    }
    get status() {
        return STATUS[this.data.status];
    }
    get confidence() {
        return CONFIDENCE[this.data.confidence];
    }
    /** Harga otomatis sudah berubah di pratinjau, tetapi kolom di formulir baru ikut saat disimpan. */
    get pendingSave() {
        const { value: price, source } = this.data.selected;
        return !this.isSaved && price > 0 && source !== "manual" && price !== this.record.data.selected_unit_price;
    }
    get sourceLabel() {
        return SOURCES[this.data.selected.source] || "";
    }
    get canEdit() {
        const locked = this.record.data.sale_line_id || (this.isSaved && this.data.editable === false);
        return this.state.access.sales && !this.props.readonly && !locked;
    }
    get canApplyApproved() {
        return this.canEdit && this.data.approved_price > 0 && this.data.status === "pending_sourcing" && this.data.selected.source !== "approved";
    }
    get needsOverride() {
        return this.canEdit && this.data.status === "below_floor_pending_approval" && this.data.override?.state !== "pending";
    }
    get canReconfirm() {
        return this.data.requires_reconfirm_cost || ["medium", "low"].includes(this.data.confidence);
    }
    get bandStyle() {
        const b = this.data.band;
        return `background: linear-gradient(to right, var(--o-price-red) 0 ${b.floor}%, var(--o-price-yellow) ${b.floor}% ${b.recommended}%, ` +
            `var(--o-price-green) ${b.recommended}% ${b.list}%, var(--o-price-over) ${b.list}% 100%)`;
    }
    isActive(anchor) {
        return this.data.selected.source === anchor.kind;
    }
    get stockLabel() {
        return this.data.stock_status === "ready" ? "Stok siap" : "Harus dipesan (indent)";
    }

    // ---- tindakan
    async run(method, args, message) {
        this.state.busy = true;
        try {
            const data = await this.orm.call("pi.inquiry.line", method, [[this.record.resId], ...args]);
            this.changed = true;
            this.seq++;
            Object.assign(this.state, { data, error: "", loading: false });
            if (data.notice || message) {
                this.notification.add(data.notice || message, { type: "success" });
            }
        } finally {
            this.state.busy = false;
        }
    }
    async onApply(kind, price) {
        if (this.isSaved) {
            await this.run("apply_price", [kind], "Harga diterapkan.");
        } else {
            await this.record.update({ selected_unit_price: price, price_choice: `${kind}:${price}` });
        }
    }
    async onRefresh() {
        if (this.isSaved) {
            await this.run("action_recalculate_price", []);
        } else {
            await this.load();
        }
    }
    async onReconfirm() {
        await this.run("request_cost_reconfirm", []);
    }
    onOverride() {
        this.dialog.add(OverrideDialog, {
            data: this.data,
            submit: async (values) => {
                const data = await this.orm.silent.call("pi.inquiry.line", "request_price_override", [[this.record.resId], values]);
                this.changed = true;
                this.state.data = data;
                this.notification.add(values.approve ? "Harga diajukan dan disetujui. Riwayatnya tercatat." : "Pengajuan dikirim ke penyetuju.", { type: "success" });
            },
        });
    }
}

registry.category("view_widgets").add("pi_price_panel", {
    component: class PricePanelWidget extends PricePanel {
        setup() {
            super.setup();
            // Setelah tindakan langsung dari form baris, muat ulang inquiry supaya daftar menampilkan harga terbaru.
            onWillDestroy(() => {
                const root = this.record.model.root;
                if (this.changed && root !== this.record && !root.dirty) {
                    root.load();
                }
            });
        }
    },
});

export class PricePanelDialog extends Component {
    static template = "clickerp_pi_pricing.PricePanelDialog";
    static components = { Dialog, PricePanel };
    props = useProps({ close: t.function(), record: t.object(), readonly: t.boolean().optional(false), onChanged: t.function().optional() });

    get title() {
        return `Rincian Harga — ${this.props.record.data.name || ""}`;
    }
}
