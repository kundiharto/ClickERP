import { Component, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const NUMBER = /^[+-]?(\d{1,3}(\.\d{3})+(,\d+)?|\d+([.,]\d+)?)$/;
const FEW = 4;

/** Isian ditumpuk ke bawah dengan alat isi sesuai jenisnya, supaya nyaman dengan satu tangan di ponsel. */
export class FsmWorksheet extends Component {
    static template = "clickerp_field_service.Worksheet";
    props = useProps({ ...standardFieldProps });

    get lines() {
        return this.props.record.data[this.props.name].records.map((record) => {
            const { name, kind, options, required, value } = record.data;
            const choices = kind === "checkbox" ? ["Ya", "Tidak"] : kind === "select" ? (options || "").split(",").map((o) => o.trim()).filter(Boolean) : [];
            const text = value || "";
            return {
                id: record.id, record, name, kind, required, text, choices,
                buttons: kind === "checkbox" || (kind === "select" && choices.length <= FEW),
                invalid: kind === "number" && text.trim() !== "" && !NUMBER.test(text.trim()),
                shown: kind === "date" && text ? text.split("-").reverse().join("/") : text,
            };
        });
    }

    get progress() {
        const required = this.lines.filter((l) => l.required);
        const filled = required.filter((l) => l.text.trim() && !l.invalid).length;
        return { total: required.length, filled, done: filled === required.length };
    }

    set(line, value) {
        return line.record.update({ value: value || false });
    }

    /** Menekan jawaban yang sama sekali lagi mengosongkannya, bila salah pencet. */
    choose(line, choice) {
        return this.set(line, line.text === choice ? "" : choice);
    }
}

registry.category("fields").add("clickerp_fsm_worksheet", {
    component: FsmWorksheet,
    displayName: _t("Lembar kerja teknisi"),
    supportedTypes: ["one2many"],
    relatedFields: [
        { name: "name", type: "char", readonly: true },
        { name: "kind", type: "selection", selection: [], readonly: true },
        { name: "options", type: "char", readonly: true },
        { name: "required", type: "boolean", readonly: true },
        { name: "value", type: "text", readonly: false }, // tanpa ini kerangka menganggapnya hanya-baca dan isian teknisi tidak ikut tersimpan
    ],
});
