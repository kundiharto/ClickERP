import { Component, proxy, onMounted, signal, t, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Dialog } from "@web/core/dialog/dialog";
import { GuideLinks } from "@clickerp_guide/navigation";

const TOOL_LABELS = {
    list_models: "Melihat daftar data",
    describe_model: "Memeriksa struktur data",
    search_records: "Mencari data",
    get_record: "Membaca rekaman",
    aggregate: "Menghitung agregat",
    propose_create: "Mengusulkan data baru",
    propose_update: "Mengusulkan perubahan",
    propose_action: "Mengusulkan tindakan",
    preview_report: "Menguji laporan",
    create_report: "Mengusulkan laporan",
    list_studio_items: "Melihat isi Studio",
    propose_automation: "Mengusulkan otomasi",
    update_report: "Mengusulkan perubahan laporan",
    pause_automation: "Mengusulkan jeda otomasi",
    propose_automation_update: "Mengusulkan perubahan otomasi",
    propose_custom_field: "Mengusulkan kolom kustom",
};
const STATE_LABELS = {
    pending: "Menunggu persetujuan",
    running: "Berjalan",
    done: "Terlaksana",
    rejected: "Ditolak",
    failed: "Gagal",
};

export class AiChatDialog extends Component {
    static template = "clickerp_ai.ChatDialog";
    static components = { Dialog, GuideLinks };
    props = useProps({ close: t.function(), prompt: t.string().optional() });
    list = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.state = proxy({ conv: null, input: "", busy: false, error: "", openDetail: {} });
        this.suggestions = [
            "Ringkas penjualan bulan ini",
            "Faktur mana yang sudah jatuh tempo?",
            "Produk apa yang stoknya menipis?",
            "Apa yang perlu saya setujui hari ini?",
        ];
        onMounted(async () => {
            await this._load(this.orm.call("clickerp.ai.conversation", "get_or_create", []));
            if (this.props.prompt) {
                this.useSuggestion(this.props.prompt);
            }
        });
    }

    toolLabel(name) {
        return TOOL_LABELS[name] || name;
    }
    stateLabel(state) {
        return STATE_LABELS[state] || state;
    }

    async _load(promise) {
        try {
            this.state.conv = await promise;
            this.state.error = "";
        } catch (e) {
            this.state.error = e.data?.message || e.message || "Terjadi kesalahan.";
        }
        this.scrollSoon();
    }

    scrollSoon() {
        requestAnimationFrame(() => {
            const el = this.list();
            if (el) {
                el.scrollTop = el.scrollHeight;
            }
        });
    }

    onInput(ev) {
        this.state.input = ev.target.value;
    }
    onKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.send();
        }
    }
    useSuggestion(text) {
        this.state.input = text;
        this.send();
    }

    async send() {
        const text = this.state.input.trim();
        if (!text || this.state.busy || !this.state.conv) {
            return;
        }
        this.state.busy = true;
        this.state.input = "";
        this.state.conv.messages.push({ id: -Date.now(), role: "user", text });
        this.scrollSoon();
        try {
            await this._load(
                this.orm.call("clickerp.ai.conversation", "send_message", [[this.state.conv.id], text])
            );
        } finally {
            this.state.busy = false;
        }
    }

    async newChat() {
        await this._load(this.orm.call("clickerp.ai.conversation", "new_conversation", []));
    }

    async decide(action, method) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        try {
            await this._load(this.orm.call("clickerp.ai.action", method, [[action.id]]));
        } finally {
            this.state.busy = false;
        }
    }
    approve(action) {
        return this.decide(action, "action_approve");
    }
    reject(action) {
        return this.decide(action, "action_reject");
    }
    toggleDetail(id) {
        this.state.openDetail[id] = !this.state.openDetail[id];
    }
}

export class AiSystray extends Component {
    static template = "clickerp_ai.Systray";

    setup() {
        this.dialog = useService("dialog");
    }
    open() {
        this.dialog.add(AiChatDialog, {});
    }
}

registry.category("systray").add("clickerp_ai.systray", { Component: AiSystray }, { sequence: 5 });
