import { Component, proxy, onMounted, onWillUnmount, t, useOnChange, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { FormController } from "@web/views/form/form_controller";
import { openGuideTarget } from "./navigation";

const LS_OFF = "clickerp_guide.off";
const LS_COLLAPSED = "clickerp_guide.collapsed";
const ICONS = { action: "arrow_forward", warning: "warning", success: "check_circle", info: "info" };
const LABELS = { action: "Langkah Anda", warning: "Perhatian", success: "Aman", info: "Info" };

/**
 * Banner "Langkah Anda" di atas form. Isinya dari server (clickerp.guide.service) menurut model, status, dan hak pengguna;
 * juga menyorot tombol/field yang perlu dikerjakan dan menawarkan "Tanya AI".
 */
export class ClickerpGuideBanner extends Component {
    static template = "clickerp_guide.Banner";
    props = useProps({ record: t.object() });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({
            guides: [],
            off: localStorage.getItem(LS_OFF) === "1",
            collapsed: localStorage.getItem(LS_COLLAPSED) === "1",
        });
        this._timer = null;
        this._token = 0;
        // Formulir tidak memicu "update" pada model.bus. Tombol dan pindah rekaman mengganti objek record; simpan, arsip, dan muat ulang
        // di tempat mengganti _values (nilai dari server). Ketikan pengguna hanya mengubah _changes, jadi tidak meminta panduan lagi.
        useOnChange(
            () => [this.props.record, this.props.record._values],
            () => this.schedule(),
            { initialRun: false }
        );
        onMounted(() => this.schedule(0));
        onWillUnmount(() => {
            clearTimeout(this._timer);
            this.clearHighlights();
        });
    }

    get hasAi() {
        return registry.category("actions").contains("clickerp_ai.ask");
    }
    icon(level) {
        return ICONS[level] || ICONS.info;
    }
    label(level) {
        return LABELS[level] || "";
    }

    schedule(delay = 120) {
        clearTimeout(this._timer);
        this._timer = setTimeout(() => this.refresh(), delay);
    }

    async refresh() {
        const rec = this.props.record;
        const token = ++this._token;
        const viewId = this.env.config?.viewId || false;   // formulir yang dibuka menentukan tombol mana yang tampil
        let guides = [];
        try {
            guides = rec.resId
                ? await this.orm.call("clickerp.guide.service", "for_record", [rec.resModel, rec.resId, viewId])
                : await this.orm.call("clickerp.guide.service", "for_new", [rec.resModel, viewId]);
        } catch {
            guides = [];   // panduan tidak boleh mengganggu form
        }
        if (token !== this._token) {
            return;
        }
        this.state.guides = guides;
        setTimeout(() => this.applyHighlights(), 60);
    }

    // ---- penyorotan tombol & field di form
    get root() {
        return document.querySelector(".o_form_view .o_form_renderer") || document.querySelector(".o_form_view");
    }
    clearHighlights() {
        document.querySelectorAll(".o_clickerp_pulse").forEach((el) => el.classList.remove("o_clickerp_pulse"));
        document.querySelectorAll("[data-clickerp-hint]").forEach((el) => {
            el.removeAttribute("data-clickerp-hint");
            el.classList.remove("o_clickerp_hint_field");
        });
    }
    applyHighlights() {
        this.clearHighlights();
        const root = this.root;
        if (!root || this.state.off) {
            return;
        }
        for (const g of this.state.guides) {
            if (g.level !== "action" && g.level !== "warning") {
                continue;
            }
            for (const name of g.buttons || []) {
                root.querySelectorAll(`button[name="${CSS.escape(name)}"]`).forEach((el) => el.classList.add("o_clickerp_pulse"));
            }
            for (const name of g.fields || []) {
                root.querySelectorAll(`.o_field_widget[name="${CSS.escape(name)}"]`).forEach((el) => el.classList.add("o_clickerp_pulse"));
            }
            for (const [name, text] of Object.entries(g.hints || {})) {
                root.querySelectorAll(`.o_field_widget[name="${CSS.escape(name)}"]`).forEach((el) => {
                    el.classList.add("o_clickerp_hint_field");
                    el.setAttribute("data-clickerp-hint", text);
                });
            }
        }
    }

    // ---- interaksi
    toggleCollapsed() {
        this.state.collapsed = !this.state.collapsed;
        localStorage.setItem(LS_COLLAPSED, this.state.collapsed ? "1" : "0");
    }
    setOff(value) {
        this.state.off = value;
        localStorage.setItem(LS_OFF, value ? "1" : "0");
        if (value) {
            this.clearHighlights();
        } else {
            this.schedule(0);
        }
    }
    openLink(link) {
        return openGuideTarget(this.action, link.xmlid, link.context);
    }
    askAi(guide) {
        const rec = this.props.record;
        const reading =
            `Jelaskan dengan bahasa sederhana keadaan ${rec.resModel} id ${rec.resId} dan siapa yang melanjutkannya. ` +
            `Saya hanya melihat dokumen ini, jadi jangan menyuruh saya menekan tombol yang tidak ada di layar saya. ` +
            `Gunakan alat untuk membaca datanya. ${guide.waiting || ""}`;
        const prompt =
            guide.ai_prompt ||
            (guide.reader && reading) ||
            `Jelaskan dengan bahasa sederhana apa yang harus saya lakukan selanjutnya pada ${rec.resModel} id ${rec.resId}. ` +
                `Gunakan alat untuk membaca datanya dan sebutkan langkah berikutnya.`;
        this.action.doAction({ type: "ir.actions.client", tag: "clickerp_ai.ask", target: "new", params: { prompt } });
    }
}

patch(FormController, {
    components: { ...FormController.components, GuideBanner: ClickerpGuideBanner },
});
