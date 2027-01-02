import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const MODEL = "clickerp.migration.question";

/** Meja Konfirmasi: satu pertanyaan di layar, dengan bukti dan usulan jawabannya. */
export class ConfirmationDesk extends Component {
    static template = "clickerp_migration.Desk";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.state = proxy({ choices: {}, one: false, desk: null, error: "", told: "", busy: false, same: {}, passing: false, person: 0, later: [], whose: Number(this.props.action?.context?.desk_for) || 0 });
        onMounted(() => this.run("desk", []));
    }

    async run(method, args) {
        this.state.busy = true;
        this.state.told = "";
        try {
            this.show(await this.orm.call(MODEL, method, args, this.state.whose ? { context: { desk_for: this.state.whose } } : {}));
            return true;
        } catch (e) {
            if (e?.exceptionName?.endsWith("RedirectWarning")) {
                throw e; // galat bertombol ditampilkan dialognya sendiri
            }
            const text = e?.data?.message || "Gagal tersambung ke server. Coba lagi sebentar lagi.";
            this.state[this.state.desk ? "told" : "error"] = text;
            return false;
        } finally {
            this.state.busy = false;
        }
    }
    /** Administrator berpindah ke meja orang lain. */
    open(person) {
        this.state.whose = Number(person);
        this.state.later = [];
        return this.run("desk", []);
    }
    get borrowed() {
        return this.state.desk.for && this.state.desk.for.id !== this.state.desk.me;
    }
    show(desk) {
        this.state.desk = desk;
        this.state.error = "";
        this.state.passing = false;
        this.state.person = 0;
        this.offer();
    }
    /** Centangnya mengikuti usulan: nama yang sama dianggap perusahaan yang sama. */
    offer() {
        this.state.same = Object.fromEntries((this.question?.rows || []).slice(1).map((row) => [row.id, row.same]));
        this.state.choices = Object.fromEntries((this.question?.rows || []).map((row) => [row.id, row.choice]));
        this.state.one = false;
    }
    /** Pesanan atau pembelian yang di sistem lama belum selesai. */
    get unfinished() {
        return ["sale", "purchase"].includes(this.question.kind);
    }
    get words() {
        return this.question.kind === "purchase"
            ? { doc: "order pembelian", done: "Sudah diterima", cancel: "Sisanya batal", open: "Masih ditunggu", left: "belum diterima", bill: "belum ditagih pemasok" }
            : { doc: "pesanan", done: "Sudah selesai", cancel: "Sisanya batal", open: "Masih berjalan", left: "belum dikirim", bill: "belum ditagih penuh" };
    }
    money(row) {
        return new Intl.NumberFormat("id-ID", { style: "currency", currency: row.currency || "IDR", maximumFractionDigits: 0 }).format(row.total);
    }
    day(text) {
        return new Date(text + "T00:00").toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" });
    }
    settle(choice) {
        const rows = this.question.rows.map((row) => [row.id, choice || this.state.choices[row.id]]);
        return this.run("answer_rest", [[this.question.id], Object.fromEntries(rows)]);
    }
    told(row) {
        if (!["sale", "purchase"].includes(row.kind)) {
            return row.answer.length ? "Digabung" : "Berbeda";
        }
        return `${row.rows.length} dokumen dijawab`;
    }

    /** Yang dilewati tetap ada, hanya pindah ke belakang. */
    get question() {
        const { waiting } = this.state.desk;
        return waiting.find((question) => !this.state.later.includes(question.id)) || waiting[0];
    }
    get picked() {
        return this.question.rows.slice(1).filter((row) => this.state.same[row.id]).map((row) => row.id);
    }
    get pair() {
        return this.question.rows.length === 2;
    }
    /** Kata-katanya mengikuti jenis data yang ditanyakan. */
    get thing() {
        return this.question.kind === "product" ? "barang" : "perusahaan";
    }
    get proposal() {
        if (this.question.kind === "product") {
            return this.pair ? "Usulannya: barang yang sama." : "Semuanya sudah dicentang sebagai barang yang sama.";
        }
        const same = this.question.rows.slice(1).filter((row) => row.same).length;
        if (!same) {
            return "Namanya berbeda, jadi usulannya: perusahaan yang berbeda.";
        }
        return this.pair ? "Namanya sama, jadi usulannya: perusahaan yang sama." : `${same} nama sama dengan yang pertama, jadi sudah dicentang.`;
    }
    get chosen() {
        return Number(this.state.person);
    }
    used(row) {
        const parts = [[row.sold, "pesanan"], [row.bought, "pembelian"], [row.offered, "penawaran"]].filter(([count]) => count).map(([count, label]) => `${count} ${label}`);
        return parts.join(", ") || "Belum ada transaksi";
    }

    price(row) {
        return new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 }).format(row.price);
    }

    answer(same) {
        return this.run("answer_same", [[this.question.id], same]);
    }
    later() {
        const { id } = this.question;
        const later = [...this.state.later.filter((other) => other !== id), id];
        this.state.later = this.state.desk.waiting.every((question) => later.includes(question.id)) ? [id] : later;
        this.state.passing = false;
        this.offer();
    }
    pass() {
        return this.run("pass_on", [[this.question.id], Number(this.state.person)]);
    }
    reopen(question) {
        return this.run("reopen", [[question.id]]);
    }
}

registry.category("actions").add("clickerp_migration.desk", ConfirmationDesk);
