import { Component, proxy } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { useHotkey } from "@web/core/hotkeys/hotkey_hook";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { AVAILABILITY, getTutorialsForRoute } from "./library";

const OPEN = "CLICKERP_HELP:TOGGLE";

/** Tombol "?" di bilah atas. Hanya mengirim tanda: lacinya hidup di luar bilah atas, karena layar penuh mencopot bilah itu. */
export class HelpButton extends Component {
    static template = "clickerp_help.Button";
    static components = { LucideIcon };

    open() {
        this.env.bus.trigger(OPEN);
    }
}

export class HelpDrawer extends Component {
    static template = "clickerp_help.Drawer";
    static components = { LucideIcon };

    setup() {
        this.action = useService("action");
        this.availability = AVAILABILITY;
        this.state = proxy({ open: false, loading: false, error: "", data: null });
        this.request = 0;
        useBus(this.env.bus, OPEN, () => (this.state.open ? this.close() : this.show()));
        useBus(this.env.bus, "ACTION_MANAGER:UI-UPDATED", ({ detail }) => {
            // jendela dialog ("new") tidak mengganti layar di belakangnya
            if (this.state.open && detail !== "new") {
                this.load();
            }
        });
        useHotkey("escape", () => this.close(), { global: true, isAvailable: () => this.state.open });
    }

    get screen() {
        const action = this.action.currentController?.action;
        return { actionId: typeof action?.id === "number" ? action.id : 0, model: action?.res_model || "", route: action?.path ? `/odoo/${action.path}` : "" };
    }

    show() {
        this.state.open = true;
        return this.load();
    }

    close() {
        this.state.open = false;
    }

    async load() {
        const request = ++this.request;
        Object.assign(this.state, { loading: true, error: "" });
        try {
            const data = await getTutorialsForRoute(this.screen);
            if (request === this.request) {
                this.state.data = data;
            }
        } catch (error) {
            if (request === this.request) {
                Object.assign(this.state, { data: null, error: error.message });
            }
        }
        if (request === this.request) {
            this.state.loading = false;
        }
    }

    /** Kasus yang siap dibaca tampil menurut kedekatannya dengan layar yang sedang dibuka. */
    get groups() {
        const names = { screen: "Untuk layar ini", document: "Untuk dokumen yang sama", module: "Masih satu modul" };
        return Object.entries(names).map(([key, label]) => ({ key, label, items: this.state.data.tutorials.filter((item) => item.match === key) })).filter((group) => group.items.length);
    }

    get allHref() {
        return `/odoo/help${this.state.data?.module ? `?modul=${encodeURIComponent(this.state.data.module)}` : ""}`;
    }

    /** Dibuka di tab ini, sehingga tombol kembali membawa pengguna ke pekerjaannya. */
    async go(ev, params) {
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey) {
            return;
        }
        ev.preventDefault();
        this.close();
        await this.action.doAction("clickerp_help.action_help", { additionalContext: { clickerp_help: params } });
    }
}

registry.category("systray").add("clickerp_help", { Component: HelpButton }, { sequence: 6 });
registry.category("main_components").add("clickerp_help", { Component: HelpDrawer });
