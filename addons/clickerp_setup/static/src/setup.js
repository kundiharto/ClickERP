import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const MODEL = "clickerp.setup.guide";
const STATES = {
    done: { label: "Beres", icon: "circle-check", pill: "ck-pill-good" },
    blocking: { label: "Menghalangi", icon: "triangle-alert", pill: "ck-pill-bad" },
    open: { label: "Perlu dicek", icon: "circle-alert", pill: "cs-pill-warn" },
    skipped: { label: "Dilewati", icon: "circle-check", pill: "ck-pill-neutral" },
};

/** Pemandu Persiapan. Semua status dihitung server dari data; layar ini hanya menampilkannya dan membuka halaman aslinya. */
export class SetupGuide extends Component {
    static template = "clickerp_setup.Guide";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.states = STATES;
        this.state = proxy({ loading: true, error: "", page: null, section: "", skipping: "", reason: "", problem: "" });
        onMounted(() => this.run("get_page", []));
    }

    async run(method, args) {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.show(await this.orm.call(MODEL, method, args));
            return true;
        } catch (e) {
            const message = e?.data?.message || "Pemandunya gagal dimuat. Periksa koneksi, lalu coba lagi.";
            this.state[this.state.page ? "problem" : "error"] = message;
            return false;
        } finally {
            this.state.loading = false;
        }
    }

    /** Pembukaan pertama langsung ke bagian yang paling menghalangi. */
    show(page) {
        this.state.page = page;
        this.state.problem = "";
        if (!page.sections.some((section) => section.key === this.state.section)) {
            const first = page.sections.find((section) => section.blocking) || page.sections.find((section) => section.open) || page.sections[0];
            this.state.section = first.key;
        }
    }

    get section() {
        return this.state.page.sections.find((section) => section.key === this.state.section);
    }
    get percent() {
        const { ready, total } = this.state.page;
        return total ? Math.round((ready / total) * 100) : 0;
    }
    get headline() {
        const { blocking, open } = this.state.page;
        if (blocking) {
            return `${blocking} hal menghalangi mulai pakai`;
        }
        return open ? `Siap dipakai. ${open} hal sebaiknya dicek` : "Semuanya siap";
    }
    mark(section) {
        return section.blocking ? "blocking" : section.open ? "open" : "done";
    }

    pick(key) {
        this.state.section = key;
        this.cancelSkip();
    }
    /** Kembali dari halamannya, statusnya dihitung ulang. */
    open(step) {
        return this.action.doAction(step.target.action, { additionalContext: step.target.context });
    }
    askSkip(step) {
        this.state.skipping = step.key;
        this.state.reason = "";
        this.state.problem = "";
    }
    cancelSkip() {
        this.state.skipping = "";
        this.state.problem = "";
    }
    async skip(step) {
        if (await this.run("skip", [step.key, this.state.reason])) {
            this.state.skipping = "";
        }
    }
    unskip(step) {
        return this.run("unskip", [step.key]);
    }
}

registry.category("actions").add("clickerp_setup", SetupGuide);
