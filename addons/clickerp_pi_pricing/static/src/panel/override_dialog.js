import { Component, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";

const REASONS = [
    ["competitor", "Menyamai harga pesaing"], ["strategic", "Pelanggan atau proyek strategis"], ["volume", "Jumlah besar / kontrak"],
    ["clearance", "Menghabiskan stok"], ["relationship", "Menjaga hubungan pelanggan"], ["other", "Lainnya (tulis di catatan)"],
];

export class OverrideDialog extends Component {
    static template = "clickerp_pi_pricing.OverrideDialog";
    static components = { Dialog };
    props = useProps({ close: t.function(), data: t.object(), submit: t.function() });

    setup() {
        this.state = proxy({ reason_code: "", reason_note: "", competitor_ref: "", busy: false, error: "" });
        this.reasons = REASONS;
    }
    get missing() {
        const s = this.state;
        return !s.reason_code || (s.reason_code === "other" && !s.reason_note.trim());
    }
    async onSubmit() {
        this.state.busy = true;
        this.state.error = "";
        const { reason_code, reason_note, competitor_ref } = this.state;
        try {
            await this.props.submit({ reason_code, reason_note, competitor_ref });
            this.props.close();
        } catch (error) {
            this.state.error = error.data?.message || "Pengajuan gagal dikirim. Periksa koneksi lalu coba lagi.";
        } finally {
            this.state.busy = false;
        }
    }
}
