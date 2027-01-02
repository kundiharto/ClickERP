import { Component, onMounted, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const MODEL = "clickerp.migration";
const REFRESH = 6000;
export const number = (value) => new Intl.NumberFormat("id-ID").format(value || 0);

/** Pemandu pindah dari sistem lama. Urutan dan kuncinya ditentukan server; layar ini hanya menampilkan langkah yang terbuka. */
export class MigrationStart extends Component {
    static template = "clickerp_migration.Start";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.number = number;
        this.state = proxy({ page: null, error: "", busy: false, step: "", choosing: false, told: null, link: { url: "", database: "", login: "", key: "" }, company: null, people: null, roles: [], old: false, sales: 0, purchase: 0, asking: "" });
        onMounted(() => this.load());
        onWillUnmount(() => clearTimeout(this.timer));
    }

    // ------------------------------------------------------------------ muat
    async call(method, args = [], kwargs = {}) {
        this.state.busy = true;
        this.state.told = null;
        try {
            return await this.orm.call(MODEL, method, args, kwargs);
        } catch (e) {
            if (e?.exceptionName?.endsWith("RedirectWarning")) {
                throw e; // galat bertombol ditampilkan dialognya sendiri
            }
            this.state.told = { kind: "bad", text: e?.data?.message || "Gagal tersambung ke server. Coba lagi sebentar lagi." };
            return null;
        } finally {
            this.state.busy = false;
        }
    }
    async load() {
        const page = await this.call("page");
        if (page) {
            this.show(page);
        } else {
            this.state.error = this.state.told.text;
        }
    }
    show(page) {
        const first = !this.state.page;
        this.state.page = page;
        this.state.error = "";
        Object.assign(this.state.link, { url: page.url, database: page.database, login: page.login });
        this.state.sales ||= page.sales_id || 0;
        this.state.purchase ||= page.purchase_id || 0;
        if (first) {
            this.state.choosing = !page.started && !page.busy;
        }
        this.go((page.steps.find((step) => step.state === "now") || page.steps.at(-1)).key);
        this.watch();
    }
    /** Selama data diambil, angkanya menyusul sendiri. */
    watch() {
        clearTimeout(this.timer);
        if (this.state.page.state === "running" && !this.settled) {
            this.timer = setTimeout(async () => {
                if (!document.hidden && this.state.step === "data" && !this.state.busy) {
                    const page = await this.orm.silent.call(MODEL, "page", []).catch(() => null);
                    if (page) {
                        this.state.page = page;
                    }
                }
                this.watch();
            }, REFRESH);
        }
    }
    async go(key) {
        this.state.step = key;
        this.state.asking = "";
        if (key === "company" && !this.state.company) {
            this.state.company = await this.call("company_compare");
        } else if (key === "people" && !this.state.people) {
            this.take(await this.call("people"));
        }
    }
    async forward(method, args) {
        const page = await this.call(method, args);
        if (page) {
            this.show(page);
        }
        return page;
    }

    // ------------------------------------------------------------------ isi
    get step() {
        return this.state.page.steps.find((step) => step.key === this.state.step);
    }
    get settled() {
        const { progress, questions } = this.state.page;
        return progress.length > 0 && progress.every((row) => row.settled) && !questions.open;
    }
    get moving() {
        return this.state.page.progress.some((row) => row.phase !== "done");
    }
    get covered() {
        return Number(this.state.sales) > 0 && Number(this.state.purchase) > 0;
    }
    percent(row) {
        return row.total ? Math.min(100, Math.round(((row.loaded + row.merged + row.skipped) / row.total) * 100)) : row.phase === "done" ? 100 : 0;
    }
    phase(row) {
        if (row.phase === "fetch") {
            return `Membaca, ${number(row.taken)} sudah diambil`;
        }
        if (row.phase !== "done") {
            return row.phase === "extra" ? "Mengambil gambar" : `Memasukkan, ${number(row.waiting)} lagi`;
        }
        if (row.kind === "stock" && row.waiting) {
            return "Menunggu dihitung gudang";
        }
        return row.asking ? `${number(row.asking)} menunggu jawaban` : row.waiting ? `${number(row.waiting)} menunggu datanya dijawab` : row.failed ? `${number(row.failed)} gagal` : row.gap ? `Selisih ${number(Math.abs(row.gap))}` : "Cocok";
    }

    // ------------------------------------------------------------------ tindakan
    async choose(from) {
        if (from === "empty") {
            await this.call("begin");
            return this.action.doAction("clickerp_setup.action_setup");
        }
        this.state.choosing = false;
    }
    openSetup() {
        return this.action.doAction("clickerp_setup.action_setup");
    }
    openDesk(person) {
        return this.action.doAction("clickerp_migration.action_desk", person ? { additionalContext: { desk_for: person } } : {});
    }
    openCount() {
        return this.action.doAction("clickerp_migration.action_count");
    }
    async openPassword() {
        const action = await this.orm.call("res.users", "action_get", []);
        return this.action.doAction(action);
    }
    async connect() {
        const { url, database, login, key } = this.state.link;
        if (await this.forward("connect", [url.trim(), database.trim(), login.trim(), key.trim()])) {
            this.state.link.key = "";
        }
    }
    applyCompany(all) {
        return this.forward("company_apply", [all ? this.state.company.filter((row) => row.take).map((row) => row.key) : []]);
    }
    take(answer) {
        if (answer) {
            this.state.people = answer.rows;
            this.state.roles = answer.roles;
        }
    }
    get shownPeople() {
        return this.state.people.filter((row) => row.recent || row.take || this.state.old);
    }
    get hiddenPeople() {
        return this.state.people.length - this.shownPeople.length;
    }
    day(text) {
        return new Date(text + "T00:00").toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" });
    }
    roleName(id) {
        return this.state.roles.find((role) => role.id === id)?.name || "";
    }
    addRole(row, ev) {
        const id = Number(ev.target.value);
        ev.target.value = "";
        if (id && !row.roles.includes(id)) {
            row.roles.push(id);
        }
    }
    dropRole(row, id) {
        row.roles.splice(row.roles.indexOf(id), 1);
    }
    confirmPeople() {
        return this.forward("people_confirm", [this.state.people.map(({ id, take, roles }) => ({ id, take, roles: take ? [...roles] : [] }))]);
    }
    async invite() {
        const count = await this.call("people_invite");
        if (count !== null) {
            this.state.told = { kind: "good", text: count ? `Undangan dikirim ke ${count} orang.` : "Semua orang sudah pernah masuk." };
        }
        this.state.asking = "";
    }
    start() {
        return this.forward("start", [Number(this.state.sales), Number(this.state.purchase)]);
    }
    async finish() {
        this.state.asking = "";
        await this.forward("finish", []);
    }
}

registry.category("actions").add("clickerp_migration.start", MigrationStart);
