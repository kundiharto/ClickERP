import { registry } from "@web/core/registry";
import { FloatField, floatField } from "@web/views/fields/float/float_field";

/** Unit yang belum diukur tampil kosong, bukan 0. Mengetik 0 tetap tercatat sebagai hasil ukur. */
export class MeasureField extends FloatField {
    get formattedValue() {
        return this.props.record.data.measured || this.value ? super.formattedValue : "";
    }

    parse(text) {
        const typed = text.trim() !== "";
        const value = typed ? super.parse(text) : 0;
        if (typed !== this.props.record.data.measured) {
            this.props.record.update({ measured: typed });
        }
        return value;
    }
}

registry.category("fields").add("clickerp_measure", {
    ...floatField,
    component: MeasureField,
    fieldDependencies: [{ name: "measured", type: "boolean" }],
});
