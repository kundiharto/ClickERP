import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** Pengisian survei. Jawaban hanya ada di layar ini sampai dikirim: tidak ada draf yang tersimpan di server. */
export class PulseForm extends Component {
    static template = "clickerp_hcm_insight.PulseForm";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.pulseId = this.props.action.params?.pulse_id || 0;
        this.state = proxy({ form: null, answers: {}, error: "", busy: false, sent: false });
        onWillStart(async () => {
            this.state.form = await this.orm.call("hcm.pulse", "get_form", [this.pulseId]);
        });
    }

    choose(question, value) {
        this.state.answers[question.id] = value;
    }

    get missing() {
        return this.state.form.questions.filter((q) => q.kind === "scale" && !this.state.answers[q.id]).length;
    }

    async send() {
        this.state.busy = true;
        this.state.error = "";
        try {
            await this.orm.call("hcm.pulse", "submit", [this.pulseId, { ...this.state.answers }]);
            this.state.answers = {};
            this.state.sent = true;
        } catch (e) {
            this.state.error = e?.data?.message || "Belum terkirim. Periksa sambungan, lalu klik Kirim lagi.";
        } finally {
            this.state.busy = false;
        }
    }

    back() {
        this.action.doAction("clickerp_hcm.action_my_space", { clearBreadcrumbs: true });
    }
}

registry.category("actions").add("clickerp_hcm_pulse", PulseForm);
