import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { ProfileBar, Proposals } from "./profile";

const MODEL = "clickerp.setup.guide";
const PROFILE = "clickerp.setup.profile";
const STATES = {
    done: { label: "Beres", icon: "circle-check", pill: "ck-pill-good" },
    blocking: { label: "Menghalangi", icon: "triangle-alert", pill: "ck-pill-bad" },
    open: { label: "Perlu dicek", icon: "circle-alert", pill: "cs-pill-warn" },
    skipped: { label: "Dilewati", icon: "circle-check", pill: "ck-pill-neutral" },
};

/** Pemandu Persiapan. Semua status dihitung server dari data; layar ini hanya menampilkannya dan membuka halaman aslinya. */
export class SetupGuide extends Component {
    static template = "clickerp_setup.Guide";
    static components = { LucideIcon, ProfileBar, Proposals };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.states = STATES;
        this.state = proxy({ loading: true, error: "", page: null, section: "", skipping: "", reason: "", problem: "", profile: null, busy: false, told: null });
        onMounted(() => this.refresh());
    }

    /** Profilnya dibandingkan terpisah, supaya statusnya langsung tampil tanpa menunggu. */
    refresh() {
        return Promise.all([this.run("get_page", []), this.askProfile("page", [])]);
    }
    /** Hasilnya halaman profil yang baru, atau null bila ditolak; sebabnya sudah ditampilkan. */
    async askProfile(method, args) {
        this.state.busy = true;
        this.state.told = null;
        try {
            const answer = await this.orm.call(PROFILE, method, args);
            if (answer?.parts) {
                this.state.profile = answer;
            }
            return answer;
        } catch (e) {
            this.state.told = { kind: "bad", text: e?.data?.message || "Profilnya gagal dimuat. Periksa koneksi, lalu coba lagi." };
            return null;
        } finally {
            this.state.busy = false;
        }
    }
    /** Sesudah ada yang berubah, status langkahnya ikut dihitung ulang. */
    async changeProfile(method, args) {
        const answer = await this.askProfile(method, args);
        if (answer) {
            await this.run("get_page", []);
        }
        return answer;
    }
    tell(kind, text) {
        this.state.told = { kind, text };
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
        if (!this.sections.some((section) => section.key === this.state.section)) {
            const first = page.sections.find((section) => section.blocking) || page.sections.find((section) => section.open) || page.sections[0];
            this.state.section = first.key;
        }
    }

    /** Bagian dari pemeriksa, ditambah bagian yang hanya punya usulan dari profil. */
    get sections() {
        const known = this.state.page.sections;
        const extra = Object.entries(this.state.profile?.sections || {}).filter(([key]) => !known.some((section) => section.key === key));
        return [...known, ...extra.map(([key, part]) => ({ key, ...part, steps: [], blocking: 0, open: 0 }))];
    }
    get section() {
        return this.sections.find((section) => section.key === this.state.section);
    }
    proposals(key) {
        return (this.state.profile?.parts || []).filter((part) => part.section === key);
    }
    /** Berapa bagian profil di kelompok ini yang masih berbeda dari datanya. */
    differing(key) {
        return this.proposals(key).filter((part) => part.changes.length || part.problems.length || part.waits.length).length;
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
