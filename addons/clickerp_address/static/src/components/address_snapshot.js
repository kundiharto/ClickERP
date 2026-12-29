import { Component, t, useProps } from "@odoo/owl";
import { deserializeDateTime } from "@web/core/l10n/dates";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const TITLES = { invoice: "Alamat penagihan", delivery: "Alamat pengiriman", partner: "Alamat" };

/** Waktu disimpan dalam UTC; yang dibaca pengguna adalah jam setempat. */
function localTime(at) {
    const when = deserializeDateTime(at);
    return when.isValid ? when.setLocale("id").toFormat("d LLLL yyyy, HH.mm") : at;
}

/** Tampilan read-only snapshot alamat yang dibekukan saat dokumen dikonfirmasi. */
export class AddressSnapshot extends Component {
    static template = "clickerp_address.AddressSnapshot";
    props = useProps({ ...standardFieldProps });

    get blocks() {
        const raw = this.props.record.data[this.props.name];
        if (!raw) {
            return [];
        }
        try {
            const snap = JSON.parse(raw);
            return Object.entries(snap.addresses || {}).map(([role, a]) => ({
                role,
                title: `${TITLES[role] || role} — ${a.partner_name}`,
                formatted: a.formatted,
                captured: snap.captured_at ? localTime(snap.captured_at) : "",
            }));
        } catch {
            return [];
        }
    }
}

registry.category("fields").add("clickerp_address_snapshot", {
    component: AddressSnapshot,
    displayName: _t("Snapshot alamat"),
    supportedTypes: ["text", "char"],
});
