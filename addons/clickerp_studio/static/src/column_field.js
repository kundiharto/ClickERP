import { registry } from "@web/core/registry";
import { FieldSelectorField, fieldSelectorField } from "@web/views/fields/field_selector/field_selector_field";

/** Pemilih satu kolom dari data yang dipilih: hanya kolom tersimpan yang jenisnya cocok untuk kegunaannya. */
export class StudioColumnField extends FieldSelectorField {
    filter(fieldDef) {
        const types = this.constructor.typesOf[this.props.name] || [];
        return super.filter(fieldDef) && fieldDef.store !== false && types.includes(fieldDef.type);
    }
    static typesOf = {
        group_field: ["many2one", "selection", "char", "boolean", "date", "datetime"],
        measure_field: ["integer", "float", "monetary"],
    };
}

registry.category("fields").add("clickerp_studio_column", {
    ...fieldSelectorField,
    component: StudioColumnField,
    extractProps: (info, dynamicInfo) => ({
        ...fieldSelectorField.extractProps(info, dynamicInfo),
        model: "model_name",
        followRelation: false,
        allowProperties: false,
    }),
});
