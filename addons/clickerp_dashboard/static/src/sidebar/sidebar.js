import { Component, onMounted, onWillUnmount, onWillStart, proxy, useListener } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useBus, useService } from "@web/core/utils/hooks";
import { WebClient } from "@web/webclient/webclient";
import { NavBar } from "@web/webclient/navbar/navbar";
import { patch } from "@web/core/utils/patch";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { FALLBACK_ICON, FOOTER, GROUPS } from "./menu_map";

const STORAGE_MODE = "clickerp.sidebar.mode";
const STORAGE_CLOSED = "clickerp.sidebar.closed";
const BADGE_INTERVAL = 5 * 60 * 1000;
const DRAWER = "(max-width: 991.98px)";
const NARROW = "(max-width: 1279.98px)";

function firstAction(menuService, menu) {
    if (menu.actionID) {
        return menu;
    }
    for (const child of menu.children || []) {
        const found = firstAction(menuService, menuService.getMenu(child));
        if (found) {
            return found;
        }
    }
}

export class ClickSidebar extends Component {
    static template = "clickerp_dashboard.Sidebar";
    static components = { LucideIcon };

    setup() {
        this.menuService = useService("menu");
        this.orm = useService("orm");
        this.pwa = useService("pwa");
        this.logoutItem = registry.category("user_menuitems").get("log_out")(this.env);
        this.drawerQuery = browser.matchMedia(DRAWER);
        this.narrowQuery = browser.matchMedia(NARROW);
        let closed = null;
        try {
            closed = JSON.parse(browser.localStorage.getItem(STORAGE_CLOSED));
        } catch {
            // simpanan rusak: pakai bawaan
        }
        this.state = proxy({
            mode: browser.localStorage.getItem(STORAGE_MODE) || "auto",
            closed: Array.isArray(closed) ? closed : ["system"],
            drawer: this.drawerQuery.matches,
            narrow: this.narrowQuery.matches,
            open: false,
            badges: {},
            version: 0,
        });
        useListener(this.drawerQuery, "change", () => {
            this.state.drawer = this.drawerQuery.matches;
            this.state.open = false;
            this.sync();
        });
        useListener(this.narrowQuery, "change", () => {
            this.state.narrow = this.narrowQuery.matches;
            this.sync();
        });
        useListener(window, "keydown", (ev) => ev.key === "Escape" && this.state.open && this.closeDrawer());
        useBus(this.env.bus, "MENUS:APP-CHANGED", () => this.state.version++);
        useBus(this.env.bus, "CLICKERP:SIDEBAR-OPEN", () => (this.state.open = true));
        useBus(this.env.bus, "CLICKERP:BADGES", () => this.loadBadges());
        onWillStart(() => this.sync());
        onMounted(() => {
            this.sync();
            this.loadBadges();
            this.timer = browser.setInterval(() => !document.hidden && this.loadBadges(), BADGE_INTERVAL);
        });
        onWillUnmount(() => {
            browser.clearInterval(this.timer);
            document.body.classList.remove("ck-sidebar-on", "ck-sidebar-rail");
        });
    }

    // ---- bentuk
    get rail() {
        return !this.state.drawer && (this.state.mode === "rail" || (this.state.mode === "auto" && this.state.narrow));
    }
    sync() {
        document.body.classList.toggle("ck-sidebar-on", !this.state.drawer);
        document.body.classList.toggle("ck-sidebar-rail", this.rail);
    }
    toggle() {
        this.state.mode = this.rail ? "open" : "rail";
        browser.localStorage.setItem(STORAGE_MODE, this.state.mode);
        this.sync();
        // tabel dan grafik di halaman lain menghitung ulang lebarnya setelah animasi selesai
        browser.setTimeout(() => window.dispatchEvent(new Event("resize")), 260);
    }
    toggleGroup(id) {
        this.state.closed = this.state.closed.includes(id) ? this.state.closed.filter((g) => g !== id) : [...this.state.closed, id];
        browser.localStorage.setItem(STORAGE_CLOSED, JSON.stringify(this.state.closed));
    }
    closeDrawer() {
        this.state.open = false;
    }

    // ---- isi
    entry(menu, [icon, label] = [FALLBACK_ICON]) {
        const target = firstAction(this.menuService, menu);
        return target && {
            id: menu.id, xmlid: menu.xmlid, target, icon, label: label || menu.name,
            href: `/odoo/${target.actionPath || "action-" + target.actionID}`,
            badge: this.state.badges[menu.xmlid] || 0,
        };
    }
    get menus() {
        this.state.version; // menu dimuat ulang (mis. modul baru dipasang)
        const all = this.menuService.getAll();
        const byXmlid = Object.fromEntries(all.map((m) => [m.xmlid, m]));
        const known = new Set(Object.keys(FOOTER));
        const groups = GROUPS.map((group) => {
            const items = Object.entries(group.items).map(([xmlid, look]) => {
                known.add(xmlid);
                return byXmlid[xmlid] && this.entry(byXmlid[xmlid], look);
            });
            return { ...group, items: items.filter(Boolean) };
        });
        const others = this.menuService.getApps().filter((m) => !known.has(m.xmlid)).map((m) => this.entry(m)).filter(Boolean);
        groups.push({ id: "other", label: "Lainnya", items: others });
        return groups.filter((g) => g.items.length);
    }
    get footer() {
        return this.menuService.getApps().filter((m) => m.xmlid in FOOTER).map((m) => this.entry(m, FOOTER[m.xmlid])).filter(Boolean);
    }
    isActive(item) {
        return this.menuService.getCurrentApp()?.id === item.id;
    }
    isClosed(group) {
        return this.state.closed.includes(group.id) && !group.items.some((i) => this.isActive(i));
    }
    async open(ev, item) {
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey) {
            return; // biarkan peramban membuka tab baru
        }
        ev.preventDefault();
        this.closeDrawer();
        await this.menuService.selectMenu(item.target);
    }
    async loadBadges() {
        if (!user.userId) {
            return;
        }
        try {
            this.state.badges = await this.orm.silent.call("clickerp.dashboard", "get_badges", []);
        } catch {
            // lencana hanya pelengkap: kegagalannya tidak boleh mengganggu navigasi
        }
    }
}

Object.assign(WebClient.components, { ClickSidebar });

patch(NavBar.prototype, {
    setup() {
        super.setup(...arguments);
        onMounted(() => this.env.bus.trigger("CLICKERP:NAVBAR-READY"));
    },
    openClickSidebar() {
        this.env.bus.trigger("CLICKERP:SIDEBAR-OPEN");
    },
});
