import { Chatter } from "@mail/chatter/web_portal_project/chatter";
import "@mail/chatter/web/chatter_patch";
import { proxy } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { patch } from "@web/core/utils/patch";

const KEY = "clickerp.chatter.open";
/** Dokumen yang isinya memang percakapan: kotak pesannya terbuka sejak awal. */
const CONVERSATIONS = ["clickerp.helpdesk.ticket"];
const HUMAN = ["comment", "email", "email_outgoing"];

function remembered() {
    try {
        return JSON.parse(browser.localStorage.getItem(KEY)) || {};
    } catch {
        return {};
    }
}

/** Kotak pesan di samping formulir dilipat jadi bilah sempit; pilihan pengguna diingat per jenis dokumen. */
patch(Chatter.prototype, {
    setup() {
        super.setup(...arguments);
        const model = this.threadModel();
        // Datang dari notifikasi atau tautan pesan: pesannya harus langsung terlihat
        this.fold = proxy({ open: Boolean(this.highlightMessage) || (remembered()[model] ?? CONVERSATIONS.includes(model)) });
    },
    get isFolded() {
        return this.webChatterProps.isChatterAside && !this.fold.open;
    },
    toggleFold() {
        this.fold.open = !this.fold.open;
        browser.localStorage.setItem(KEY, JSON.stringify({ ...remembered(), [this.threadModel()]: this.fold.open }));
    },
    get foldCounts() {
        const thread = this.state.thread;
        const messages = thread.messages.filter((m) => HUMAN.includes(m.message_type)).length;
        return {
            messages: messages && thread.loadOlder ? `${messages}+` : messages,
            activities: this.activities.length,
            late: this.activities.some((a) => a.state === "overdue"),
            attachments: this.attachments.length,
        };
    },
});
