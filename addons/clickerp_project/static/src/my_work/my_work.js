import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const KINDS = [
    { code: "all", label: "Semua" },
    { code: "document", label: "Dokumen", icon: "file-text", tone: "mint" },
    { code: "task", label: "Tugas", icon: "circle-check", tone: "violet" },
    { code: "activity", label: "Aktivitas", icon: "clock", tone: "blue" },
    { code: "approval", label: "Persetujuan", icon: "stamp", tone: "amber" },
];

/** Satu daftar untuk dokumen, tugas, aktivitas, dan persetujuan. Server menentukan isi, urutan, dan tenggatnya. */
export class MyWork extends Component {
    static template = "clickerp_project.MyWork";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.kinds = KINDS;
        this.state = proxy({ loading: true, error: "", data: null, kind: "all", search: "", draft: "", busy: "" });
        this.request = 0;
        onMounted(() => this.load());
    }

    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("clickerp.my.work", "get_items", []);
            if (request === this.request) {
                this.state.data = data;
            }
        } catch (e) {
            if (request === this.request) {
                this.state.error = e?.data?.message || "Daftar gagal dimuat. Periksa koneksi, lalu coba lagi.";
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }

    kindOf(item) {
        return KINDS.find((kind) => kind.code === item.kind);
    }

    count(code) {
        const items = this.state.data?.items || [];
        return code === "all" ? items.length : items.filter((item) => item.kind === code).length;
    }

    get summary() {
        const items = this.state.data?.items || [];
        const late = items.filter((item) => item.bucket === "late").length;
        const today = items.filter((item) => item.bucket === "today").length;
        if (!items.length) {
            return "Semua beres.";
        }
        return [late && `${late} terlambat`, today && `${today} jatuh tempo hari ini`, `${items.length} pekerjaan terbuka`].filter(Boolean).join(" · ");
    }

    get groups() {
        const words = this.state.search.trim().toLowerCase().split(/\s+/).filter(Boolean);
        const shown = (this.state.data?.items || []).filter((item) => {
            const text = `${item.title} ${item.sub} ${item.origin} ${item.chip}`.toLowerCase();
            return (this.state.kind === "all" || item.kind === this.state.kind) && words.every((word) => text.includes(word));
        });
        return (this.state.data?.buckets || []).map((bucket) => ({ ...bucket, items: shown.filter((item) => item.bucket === bucket.code) })).filter((bucket) => bucket.items.length);
    }

    open(item) {
        return this.action.doAction(item.action || { type: "ir.actions.act_window", res_model: item.model, res_id: item.res_id, views: [[false, "form"]] });
    }

    /** Satu pekerjaan diproses pada satu waktu, supaya klik ganda tidak menandai dua kali. */
    async run(key, job) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = key;
        try {
            await job();
        } catch (e) {
            this.notification.add(e?.data?.message || "Gagal menyimpan. Coba lagi.", { type: "danger" });
        }
        await this.load();
        this.state.busy = "";
    }

    done(item) {
        return this.run(item.key, async () => {
            const { undo } = await this.orm.call("clickerp.my.work", "mark_done", [item.kind, item.id]);
            const close = this.notification.add(`Selesai: ${item.title}`, {
                type: "success",
                buttons: undo ? [{ name: "Urungkan", onClick: () => { close(); return this.run(item.key, () => this.orm.call("clickerp.my.work", "reopen", [item.id, undo])); } }] : [],
            });
        });
    }

    snooze(item, days) {
        return this.run(item.key, () => this.orm.call("clickerp.my.work", "snooze", [item.kind, item.id, days]));
    }

    add(ev) {
        ev.preventDefault();
        const name = this.state.draft.trim();
        if (!name) {
            return;
        }
        return this.run("draft", async () => {
            await this.orm.call("clickerp.my.work", "add_private", [name]);
            this.state.draft = "";
        });
    }
}

registry.category("actions").add("clickerp_my_work", MyWork);
