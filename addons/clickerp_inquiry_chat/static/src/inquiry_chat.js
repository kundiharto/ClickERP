import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "clickerp.inquiry.chat";

/** Pilih percakapan, centang pesan yang berisi permintaan, periksa bacaannya, lalu buat Inquiry. Isi chat tidak disimpan di sini. */
export class InquiryChat extends Component {
    static template = "clickerp_inquiry_chat.InquiryChat";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ rows: [], search: "", link: "", problem: "", busy: true, current: null, messages: [], chosen: {}, lines: [], exists: null });
        this.asked = 0;
        onWillStart(() => this.load());
    }

    /** Pesan galat tampil di jendela ini, bukan sebagai dialog lain di atasnya. */
    async ask(method, args = []) {
        this.state.busy = true;
        this.state.problem = "";
        try {
            return await this.orm.silent.call(MODEL, method, args);
        } catch (error) {
            this.state.problem = error.data?.message || error.message || "OmniCRM belum bisa dibuka.";
            return null;
        } finally {
            this.state.busy = false;
        }
    }

    async load() {
        this.state.rows = (await this.ask("conversations")) || [];
    }

    get shown() {
        const words = this.state.search.trim().toLowerCase();
        const digits = words.replace(/\D/g, "").replace(/^0/, "");
        return this.state.rows.filter((r) => !words || r.name.toLowerCase().includes(words) || (digits.length > 2 && r.phone.includes(digits)));
    }
    get chosenIds() {
        return this.state.messages.filter((m) => this.state.chosen[m.id]).map((m) => m.id);
    }

    onSearch(ev) {
        this.state.search = ev.target.value;
    }
    async onLink(ev) {
        const link = ev.target.value.trim();
        if (link) {
            await this.open(link);
        }
    }
    async open(link) {
        const found = await this.ask("messages", [link]);
        if (found) {
            Object.assign(this.state, { current: found.conversation, messages: found.messages, chosen: {}, lines: [], exists: null });
        }
    }
    back() {
        Object.assign(this.state, { current: null, messages: [], chosen: {}, lines: [], exists: null, problem: "" });
    }

    async toggle(message) {
        if (message.mine || !message.text) {
            return;
        }
        this.state.chosen[message.id] = !this.state.chosen[message.id];
        this.state.exists = null;
        const turn = ++this.asked;
        const texts = this.state.messages.filter((m) => this.state.chosen[m.id]).map((m) => m.text);
        const lines = texts.length ? await this.ask("preview", [texts]) : [];
        if (turn === this.asked) {
            this.state.lines = lines || []; // centang berikutnya sudah berjalan: jawaban lama dibuang
        }
    }

    async create(again = false) {
        const result = await this.ask("create_inquiry", [this.state.current.id, this.chosenIds, again]);
        if (result?.exists) {
            this.state.exists = result.exists;
        } else if (result) {
            await this.openInquiry(result.id);
        }
    }
    openInquiry(id) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "pi.inquiry", res_id: id, views: [[false, "form"]], target: "current" });
    }
}

registry.category("actions").add("clickerp_inquiry_chat", InquiryChat);
