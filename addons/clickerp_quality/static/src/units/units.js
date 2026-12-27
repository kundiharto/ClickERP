import { signal } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { ListRenderer } from "@web/views/list/list_renderer";
import { listView } from "@web/views/list/list_view";

const plain = (text) => (text || "").trim().toLowerCase();

/** Pindai nomor seri, ketik hasilnya, tekan Enter: kursor kembali ke kotak pindai untuk unit berikutnya. */
export class UnitListRenderer extends ListRenderer {
    static template = "clickerp_quality.UnitListRenderer";

    setup() {
        super.setup();
        this.scanRef = signal.ref();
        this.scanning = false;
        this.unitNotification = useService("notification");
    }

    async onScanKeydown(ev) {
        if (ev.key !== "Enter" && ev.key !== "Tab") {
            return;
        }
        const typed = plain(ev.target.value);
        if (!typed) {
            return;
        }
        ev.preventDefault();
        ev.stopPropagation();
        const same = this.props.list.records.filter((r) => plain(r.data.serial) === typed);
        const record = same.find((r) => r.data.quality_state === "none" && r.data.test_type === "measure") || same.find((r) => r.data.quality_state === "none") || same[0];
        if (!record) {
            this.unitNotification.add(_t("Nomor seri %s tidak ada di daftar ini.", ev.target.value.trim()), { type: "warning" });
            ev.target.select();
            return;
        }
        if (record.data.quality_state !== "none") {
            this.unitNotification.add(_t("%s sudah punya hasil. Klik “Periksa Ulang” bila perlu diulang.", record.data.serial), { type: "info" });
            ev.target.select();
            return;
        }
        ev.target.value = "";
        this.scanning = record.data.test_type === "measure";
        this.cellToFocus = { column: this.columns.find((c) => c.name === "measure"), record };
        await this.props.list.enterEditMode(record);
    }

    onCellKeydownEditMode(hotkey, cell, group, record) {
        if (hotkey === "enter" && this.scanning) {
            this.scanning = false;
            this.props.list.leaveEditMode({ validate: true }).then((saved) => saved && this.scanRef()?.focus());
            return true;
        }
        return super.onCellKeydownEditMode(hotkey, cell, group, record);
    }
}

registry.category("views").add("clickerp_quality_units", { ...listView, Renderer: UnitListRenderer });
