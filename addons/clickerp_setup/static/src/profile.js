import { Component, proxy, t, useProps } from "@odoo/owl";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const PREVIEW = 6;

function save(name, text) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    link.download = name;
    link.click();
    URL.revokeObjectURL(link.href);
}

/** Berkas profilnya: dimuat, dibuang, disimpan, dan diterapkan sekaligus. Hanya administrator yang memegang berkasnya. */
export class ProfileBar extends Component {
    static template = "clickerp_setup.ProfileBar";
    static components = { LucideIcon };
    props = useProps({ page: t.object(), busy: t.boolean(), told: t.any(), ask: t.function(), tell: t.function() });

    setup() {
        this.state = proxy({ asking: "", failed: [] });
    }

    get status() {
        const { different } = this.props.page;
        return different ? `${different} bagian berbeda dari data sekarang.` : "Semuanya sudah sama dengan data sekarang.";
    }

    async load(ev) {
        const [file] = ev.target.files;
        ev.target.value = "";
        if (file) {
            this.state.failed = [];
            await this.props.ask("load", [await file.text()]);
        }
    }
    async download(method) {
        const file = await this.props.ask(method, []);
        if (file) {
            save(file.name, file.text);
            if (file.left?.length) {
                this.props.tell("info", `Tidak ikut tersimpan karena bukan hak Anda: ${file.left.join(", ")}.`);
            }
        }
    }
    async applyAll() {
        const answer = await this.props.ask("apply_all", [this.props.page.mark]);
        this.state.asking = "";
        if (answer) {
            this.state.failed = answer.failed;
            this.props.tell(answer.failed.length ? "info" : "good", answer.done + " bagian diterapkan." + (answer.failed.length ? " " + answer.failed.length + " belum:" : ""));
        }
    }
    async remove() {
        await this.props.ask("remove", []);
        this.state.asking = "";
        this.state.failed = [];
    }
}

/** Usulan profil untuk satu kelompok, sebagai sekarang → menjadi. Tidak ada yang berubah sebelum Terapkan ditekan. */
export class Proposals extends Component {
    static template = "clickerp_setup.Proposals";
    static components = { LucideIcon };
    props = useProps({ parts: t.array(), busy: t.boolean(), ask: t.function(), tell: t.function() });

    setup() {
        this.state = proxy({ open: {}, all: {} });
    }

    status(part) {
        if (part.problems.length) {
            return { label: "Perlu dibetulkan", pill: "ck-pill-bad" };
        }
        if (part.waits.length) {
            return { label: "Menunggu bagian lain", pill: "ck-pill-neutral" };
        }
        if (part.changes.length) {
            return { label: part.changes.length > 1 ? part.changes.length + " data" : "Ada usulan", pill: "cs-pill-warn" };
        }
        return { label: "Sudah sama", pill: "ck-pill-good" };
    }
    isOpen(part) {
        return this.state.open[part.key] ?? Boolean(part.problems.length || part.changes.length === 1);
    }
    toggle(part) {
        this.state.open[part.key] = !this.isOpen(part);
    }
    shown(part) {
        return this.state.all[part.key] ? part.changes : part.changes.slice(0, PREVIEW);
    }
    hidden(part) {
        return part.changes.length - this.shown(part).length;
    }
    kind(change) {
        return { create: "Baru", wake: "Diaktifkan lagi" }[change.kind] || "";
    }

    async apply(part) {
        if (await this.props.ask("apply", [part.key, part.mark])) {
            this.props.tell("good", `${part.title} diterapkan.`);
        }
    }
    async undo(part) {
        const answer = await this.props.ask("undo", [part.run.id]);
        if (answer) {
            this.props.tell(answer.kept.length ? "info" : "good", part.title + (answer.kept.length ? " dikembalikan, kecuali: " + answer.kept.join(" ") : " dikembalikan seperti sebelumnya."));
        }
    }
}
