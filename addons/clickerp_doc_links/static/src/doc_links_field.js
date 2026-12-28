import { onWillDestroy, signal, useEffect } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { CharField, charField } from "@web/views/fields/char/char_field";

/** Kolom teks yang menyebut dokumen lain. Nomornya bisa diklik; selebihnya tetap teks. */
export class DocLinksField extends CharField {
    static template = "clickerp_doc_links.Field";

    setup() {
        super.setup();
        this.links = useService("clickerp_doc_links");
        this.action = useService("action");
        this.answer = signal(null);
        this.editing = signal(false);
        let alive = true;
        let turn = 0;
        onWillDestroy(() => (alive = false));
        useEffect(() => {
            const { record, name } = this.props;
            const text = record.data[name];
            const item = { text, model: record.resModel, id: record.resId || false, field: name };
            const mine = ++turn;
            this.answer.set(null);
            this.editing.set(false);
            if (text && (/\d/.test(text) || (item.id && !this.props.readonly))) {
                this.links.resolve(item).then((answer) => alive && mine === turn && this.answer.set(answer));
            }
        });
    }

    get parts() {
        return this.answer()?.parts || [{ text: this.formattedValue }];
    }
    get hasLinks() {
        return this.parts.some((part) => part.id);
    }
    get locked() {
        return Boolean(this.answer()?.locked) && !this.props.readonly;
    }
    get showText() {
        return this.props.readonly || this.locked || (this.hasLinks && !this.editing());
    }
    get canEdit() {
        return !this.props.readonly && !this.locked;
    }
    get lockTitle() {
        return this.hasLinks
            ? _t("Terkunci. Klik nomornya untuk membuka dokumen asalnya.")
            : _t("Terkunci karena dokumennya sudah berjalan.");
    }

    url(part) {
        return `/odoo/${part.model}/${part.id}`;
    }

    open(ev, part) {
        ev.stopPropagation();
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button) {
            return; // tab baru, seperti tautan biasa
        }
        ev.preventDefault();
        if (this.env.inDialog) {
            window.open(this.url(part), "_blank"); // jendela yang sedang diisi tidak tertutup
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: part.model,
            res_id: part.id,
            views: [[false, "form"]],
        });
    }

    edit(ev) {
        ev.stopPropagation();
        this.editing.set(true);
        setTimeout(() => this.input()?.focus());
    }
}

registry.category("fields").add("clickerp_doc_links", {
    ...charField,
    component: DocLinksField,
    displayName: _t("Tautan Dokumen"),
    supportedTypes: ["char"],
});
