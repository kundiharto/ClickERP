import { Component, useProps } from "@odoo/owl";
import { x2ManyCommands } from "@web/core/orm_plugin";
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const rolesOf = (record) => record.data.view_group_hierarchy?.clickerp_roles || [];

/** Kartu templat peran. Satu orang boleh memegang beberapa peran; hak lain pada pengguna tidak disentuh. */
export class RolePicker extends Component {
    static template = "clickerp_roles.RolePicker";
    props = useProps({ ...standardFieldProps });

    get currentIds() {
        return this.props.record.data[this.props.name].currentIds;
    }
    get areas() {
        const areas = new Map();
        for (const role of rolesOf(this.props.record)) {
            if (!areas.has(role.area)) {
                areas.set(role.area, []);
            }
            areas.get(role.area).push({ ...role, chosen: this.currentIds.includes(role.id) });
        }
        return [...areas].map(([name, roles]) => ({ name, roles }));
    }
    get chosenNames() {
        return rolesOf(this.props.record)
            .filter((role) => this.currentIds.includes(role.id))
            .map((role) => role.name);
    }
    toggle(role) {
        if (this.props.readonly) {
            return;
        }
        const ids = this.currentIds.filter((id) => id !== role.id);
        return this.props.record.update({ [this.props.name]: [x2ManyCommands.set(role.chosen ? ids : [...ids, role.id])] });
    }
}

registry.category("fields").add("clickerp_role_picker", {
    component: RolePicker,
    supportedTypes: ["many2many"],
    fieldDependencies: [{ name: "view_group_hierarchy", type: "json", readonly: true }],
    additionalClasses: ["w-100"],
});

// Komponen inti hanya menyimpan satu grup per kelompok. Peran tidak ditampilkannya, jadi harus ikut dibawa saat hak lain diubah.
patch(registry.category("fields").get("res_user_group_ids").component.prototype, {
    onRecordChanged(record, values) {
        const current = this.props.record.data[this.props.name].currentIds;
        const kept = rolesOf(this.props.record).map((role) => role.id).filter((id) => current.includes(id));
        this.shadowedGroupIds = [...new Set([...this.shadowedGroupIds, ...kept])];
        return super.onRecordChanged(record, values);
    },
});
