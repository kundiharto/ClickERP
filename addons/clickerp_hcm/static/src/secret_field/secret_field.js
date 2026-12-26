import { Component, proxy, onWillUnmount, onWillUpdateProps, t, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/**
 * Data pribadi: selalu tampil tersamar. Tombol mata meminta isinya ke server, yang memeriksa hak dan mencatatnya,
 * lalu tampilannya tertutup lagi sendiri. Isi yang dibuka tidak pernah masuk ke data form.
 */
export class SecretField extends Component {
    static template = "clickerp_hcm.SecretField";
    props = useProps({ ...standardFieldProps, placeholder: t.string().optional("") });

    setup() {
        this.orm = useService("orm");
        this.state = proxy({ plain: false, asking: false, reason: "" });
        this.timer = null;
        // Ketikan yang belum ditinggalkan fokusnya tetap ikut tersimpan, misalnya saat menyimpan lewat papan ketik.
        this.typing = null;
        const { bus } = this.props.record.model;
        useBus(bus, "NEED_LOCAL_CHANGES", ({ detail }) => detail.proms.push(this.commit()));
        useBus(bus, "WILL_SAVE_URGENTLY", () => this.commit());
        onWillUpdateProps((next) => {
            if (next.record.resId !== this.props.record.resId) {
                this.hide();
            }
        });
        onWillUnmount(() => clearTimeout(this.timer));
    }
    get value() {
        return this.props.record.data[this.props.name] || "";
    }
    get canReveal() {
        return Boolean(this.props.record.resId && this.value && this.value.includes("•"));
    }
    hide() {
        clearTimeout(this.timer);
        Object.assign(this.state, { plain: false, asking: false, reason: "" });
    }
    async reveal() {
        const { resModel, resId, context } = this.props.record;
        const res = await this.orm.call(resModel, "hcm_reveal", [[resId], this.props.name, this.state.reason], { context });
        if (res.need_reason) {
            this.state.asking = true;
            return;
        }
        Object.assign(this.state, { plain: res.value, asking: false, reason: "" });
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.hide(), res.seconds * 1000);
    }
    onInput(ev) {
        this.typing = ev.target.value;
        const { record, name } = this.props;
        record.model.bus.trigger("FIELD_IS_DIRTY", true);
        if (!record.isValid) {
            record.resetFieldValidity(name);
        }
    }
    async commit() {
        if (this.typing === null) {
            return;
        }
        const value = this.typing.trim();
        this.typing = null;
        if (value !== this.value) {
            this.hide();
            await this.props.record.update({ [this.props.name]: value || false });
        }
        this.props.record.model.bus.trigger("FIELD_IS_DIRTY", false);
    }
}

export const secretField = {
    component: SecretField,
    displayName: "Data Pribadi",
    supportedTypes: ["char"],
    extractProps: ({ attrs }) => ({ placeholder: attrs.placeholder || "" }),
};
registry.category("fields").add("hcm_secret", secretField);
