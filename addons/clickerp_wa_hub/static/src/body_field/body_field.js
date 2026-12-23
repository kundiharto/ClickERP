import { proxy, useEffect } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { TextField, textField } from "@web/views/fields/text/text_field";

/** Isi pesan dengan pratinjau gelembung yang mengikuti ketikan. Penyimpanan tetap memakai TextField bawaan. */
export class WaBodyField extends TextField {
    static template = "clickerp_wa_hub.WaBodyField";

    setup() {
        super.setup();
        this.live = proxy({ text: this.value });
        useEffect(() => {
            this.live.text = this.value;
        });
    }

    onInput(ev) {
        this.live.text = ev.target.value;
    }

    /** Potongan teks: tebal (*…*), tautan aman, atau biasa. Tidak pernah dirender sebagai HTML. */
    get parts() {
        return this.live.text
            .split(/(\*[^*\n]+\*|\{\{tautan\}\})/)
            .filter(Boolean)
            .map((value, id) => {
                if (value === "{{tautan}}") {
                    return { id, value: "tautan aman", kind: "link" };
                }
                const bold = /^\*[^*\n]+\*$/.test(value);
                return { id, value: bold ? value.slice(1, -1) : value, kind: bold ? "bold" : "text" };
            });
    }
}

registry.category("fields").add("wa_body", { ...textField, component: WaBodyField });
