import { Component, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/** Data serupa yang sudah ada. Tautannya membuka jendela di atas formulir, supaya isian yang belum disimpan tidak hilang. */
export class DuplicatesField extends Component {
    static template = "clickerp_duplicate_guard.Duplicates";
    props = useProps({ ...standardFieldProps });

    setup() {
        this.action = useService("action");
    }

    get found() {
        return this.props.record.data[this.props.name];
    }

    open(item) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: item.name,
            res_model: this.found.model,
            res_id: item.id,
            views: [[false, "form"]],
            target: "new",
        });
    }
}

registry.category("fields").add("clickerp_duplicates", {
    component: DuplicatesField,
    supportedTypes: ["json"],
});
