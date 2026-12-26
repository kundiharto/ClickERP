import { Component, onPatched, proxy, signal, t, useProps } from "@odoo/owl";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { useService } from "@web/core/utils/hooks";
import { post } from "./library";

/** Isian singkat "Laporkan Ribet". Satu kolom; server membersihkan teksnya dan membatasi lajunya. */
export class HelpFeedback extends Component {
    static template = "clickerp_help.Feedback";
    static components = { LucideIcon };
    props = useProps({ code: t.string() });
    input = signal.ref();

    setup() {
        this.notification = useService("notification");
        this.state = proxy({ open: false, note: "", busy: false, error: "" });
        let opened = false;
        onPatched(() => {
            if (this.state.open && !opened) {
                this.input()?.focus(); // langsung bisa mengetik, tanpa klik tambahan
            }
            opened = this.state.open;
        });
    }

    toggle() {
        this.state.open = !this.state.open;
        this.state.error = "";
    }

    onInput(ev) {
        this.state.note = ev.target.value;
    }

    async send() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const { message } = await post("feedback", { tutorial_id: this.props.code, note: this.state.note });
            this.notification.add(message, { type: "success" });
            Object.assign(this.state, { open: false, note: "" });
        } catch (error) {
            this.state.error = error.message;
        } finally {
            this.state.busy = false;
        }
    }
}
