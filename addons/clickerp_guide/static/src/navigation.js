import { Component, onMounted, proxy, signal, t, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { RedirectWarningDialog, WarningDialog, odooExceptionTitleMap } from "@web/core/errors/error_dialogs";
import { Notification } from "@web/core/notifications/notification";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { SettingsFormController } from "@web/webclient/settings_form_view/settings_form_controller";

const SERVICE = "clickerp.guide.service";
const MENU_PATH = /\s[▸›‣]\s/;
// Hanya nomor aksi, ID XML aksi, atau aksi yang disusun server. Alamat apa pun ditolak.
const XMLID = /^\w+\.[\w.]+$/;
const TYPES = ["ir.actions.act_window", "ir.actions.client", "ir.actions.server"];

export function isGuideTarget(action) {
    return Number.isInteger(action) || (typeof action === "string" && XMLID.test(action)) || TYPES.includes(action?.type);
}

/** Ada isian yang belum disimpan: formulir yang diubah, atau jendela isian yang sedang terbuka. */
function hasUnsavedWork() {
    return Boolean(
        document.querySelector(".o_form_status_indicator_buttons:not(.invisible)") || document.querySelector(".modal .o_form_view")
    );
}

/** Buka tujuan petunjuk. Isian yang belum disimpan tidak ditinggalkan: tujuannya dibuka di tab baru. */
export async function openGuideTarget(actionService, action, context) {
    if (!isGuideTarget(action)) {
        return false;
    }
    const newWindow = hasUnsavedWork();
    await actionService.doAction(action, { additionalContext: context || {}, newWindow, forceLeave: !newWindow });
    return true;
}

/** Tombol tujuan dan "Minta Bantuan" di dialog galat. */
const guideDialog = {
    setup() {
        super.setup(...arguments);
        this.guideAction = useService("action");
        this.guideNotification = useService("notification");
        this.guideOrm = useService("orm");
        const extra = this.props.data?.context?.clickerp_guide || {};
        this.guide = proxy({ links: extra.links || [], who: "", help: extra.help || null });
        this.findGuideLinks(); // tidak ditunggu: galatnya tampil dulu, tombolnya menyusul
    },
    /** Pesan yang menyebut jalur menu mendapat tombolnya sendiri, dari modul mana pun galatnya. */
    async findGuideLinks() {
        if (this.guide.links.length || this.guide.help || !MENU_PATH.test(this.message || "")) {
            return;
        }
        try {
            const links = await this.guideOrm.silent.call(SERVICE, "links_for", [this.message]);
            this.guide.links = links.filter((link) => link.xmlid).map((link) => ({ ...link, action: link.xmlid }));
            this.guide.who = this.guide.links.length ? "" : links.find((link) => link.who)?.who || "";
        } catch {
            // galat aslinya tetap tampil
        }
    },
    async openGuideLink(link) {
        if (await openGuideTarget(this.guideAction, link.action, link.context)) {
            this.props.close();
        }
    },
    async askForHelp() {
        const message = await this.guideOrm.call(SERVICE, "request_help", [this.guide.help]);
        this.guideNotification.add(message, { type: "success" });
        this.props.close();
    },
};
patch(WarningDialog.prototype, guideDialog);

/** RedirectWarning milik ClickERP: tombolnya sama, tetapi isian yang belum disimpan tidak hilang. */
export class GuideWarningDialog extends RedirectWarningDialog {
    setup() {
        super.setup();
        const name = this.props.exceptionName?.endsWith("GuideValidationWarning") ? "ValidationError" : "UserError";
        this.title = odooExceptionTitleMap.get(`odoo.exceptions.${name}`).toString();
    }
    async onClick() {
        if (await openGuideTarget(this.actionService, this.actionId, this.additionalContext)) {
            this.props.close();
        }
    }
}
registry
    .category("error_dialogs")
    .add("odoo.addons.clickerp_guide.navigation.GuideWarning", GuideWarningDialog)
    .add("odoo.addons.clickerp_guide.navigation.GuideValidationWarning", GuideWarningDialog)
    .add("odoo.addons.clickerp_guide.navigation.GuideAccessError", WarningDialog);
odooExceptionTitleMap.set("odoo.addons.clickerp_guide.navigation.GuideAccessError", odooExceptionTitleMap.get("odoo.exceptions.AccessError"));

patch(SettingsFormController.prototype, {
    setup() {
        // Pengaturan membaca bagian yang disorot dari tanda # di alamatnya
        const setting = this.props.context.clickerp_setting;
        if (typeof setting === "string" && /^[\w-]+$/.test(setting)) {
            browser.history.replaceState(browser.history.state, "", `#${setting}`);
            // Inti menyorot bagiannya, tetapi tidak menggulir ke sana. Ditunda sampai halamannya selesai menata gulirannya sendiri.
            onMounted(() => browser.setTimeout(() => document.getElementById(setting)?.scrollIntoView({ block: "center" }), 0));
        }
        super.setup();
    },
});

/**
 * Tombol bagi jalur menu yang ditulis di kalimat sekitarnya, mis. "… di AI ▸ Pengaturan". Dipasang di dalam banner atau penjelasan:
 * `<widget name="clickerp_guide_links"/>` pada tampilan XML, `<GuideLinks/>` pada komponen. Yang tidak berhak tidak melihat apa pun.
 */
export class GuideLinks extends Component {
    static template = "clickerp_guide.Links";
    props = useProps({ text: t.string().optional() });
    root = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ links: [] });
        onMounted(() => this.load(this.props.text ?? this.sentence()));
    }
    /** Kalimat di sekitarnya. Pada formulir ada pembungkus kosong di antaranya, jadi dicari paling jauh tiga tingkat ke luar. */
    sentence() {
        let element = this.root()?.parentElement;
        for (let level = 0; element && level < 3; level++, element = element.parentElement) {
            if (MENU_PATH.test(element.textContent)) {
                return element.textContent;
            }
        }
        return "";
    }
    async load(text) {
        if (!MENU_PATH.test(text || "")) {
            return;
        }
        try {
            this.state.links = (await this.orm.silent.call(SERVICE, "links_for", [text])).filter((link) => link.xmlid);
        } catch {
            // kalimatnya sendiri tetap terbaca
        }
    }
    open(link) {
        return openGuideTarget(this.action, link.xmlid, link.context);
    }
}
registry.category("view_widgets").add("clickerp_guide_links", { component: GuideLinks, extractProps: ({ options }) => ({ text: options.text }) });

// Pemberitahuan singkat di pojok layar yang menyebut jalur menu
patch(Notification, { components: { ...Notification.components, GuideLinks } });
