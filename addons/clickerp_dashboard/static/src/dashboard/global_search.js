import { Component, onMounted, onWillUnmount, proxy, signal, useListener } from "@odoo/owl";
import { isMacOS } from "@web/core/browser/feature_detection";
import { useService } from "@web/core/utils/hooks";
import { normalize } from "@web/core/l10n/utils";
import { useDebounced } from "@web/core/utils/timing";
import { computeAppsAndMenuItems } from "@web/webclient/menus/menu_helpers";
import { LucideIcon } from "@clickerp_theme/icons/icon";

/** Pencarian lintas modul: dokumen (lewat server, sesuai hak pengguna) dan menu. Pintasan: "/" */
export class GlobalSearch extends Component {
    static template = "clickerp_dashboard.GlobalSearch";
    static components = { LucideIcon };
    input = signal.ref();
    root = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.menuService = useService("menu");
        this.mac = isMacOS();
        this.state = proxy({ term: "", open: false, loading: false, error: false, records: [], menus: [], index: 0 });
        this.request = 0;
        this.search = useDebounced(() => this.run(), 220);
        useListener(window, "pointerdown", (ev) => {
            if (this.state.open && !this.root()?.contains(ev.target)) {
                this.state.open = false;
            }
        });
        const focus = (ev) => {
            const typing = ev.target.closest?.("input, textarea, select, [contenteditable='true']");
            if (ev.key === "/" && !typing && !ev.ctrlKey && !ev.metaKey && !document.querySelector(".modal")) {
                ev.preventDefault();
                this.input()?.focus();
            }
        };
        onMounted(() => window.addEventListener("keydown", focus));
        onWillUnmount(() => window.removeEventListener("keydown", focus));
    }

    get results() {
        return [...this.state.records, ...this.state.menus];
    }
    onInput(ev) {
        this.state.term = ev.target.value;
        this.state.open = true;
        this.state.loading = this.state.term.trim().length >= 2;
        this.state.index = 0;
        this.search();
    }
    async run() {
        const term = this.state.term.trim();
        const request = ++this.request;
        if (term.length < 2) {
            Object.assign(this.state, { records: [], menus: [], loading: false, error: false });
            return;
        }
        const { apps, menuItems } = computeAppsAndMenuItems(this.menuService.getMenuAsTree("root"));
        const all = [...apps.map((m) => ({ ...m, path: m.label })), ...menuItems.map((m) => ({ ...m, path: `${m.parents} / ${m.label}` }))];
        const words = normalize(term).split(/\s+/);
        this.state.menus = all
            .map((m) => ({ ...m, plain: ` ${normalize(m.path)}` }))
            .filter((m) => words.every((w) => m.plain.includes(` ${w}`)))
            .sort((a, b) => a.path.length - b.path.length)
            .slice(0, 5)
            .map((m) => ({ key: `menu-${m.id}`, name: m.path, kind: "Menu", icon: "arrow-up-right", menu: m }));
        try {
            const found = await this.orm.silent.call("clickerp.dashboard", "search_records", [term]);
            if (request === this.request) {
                this.state.records = found.map((r) => ({ ...r, key: `${r.model}-${r.id}` }));
                this.state.error = false;
            }
        } catch {
            if (request === this.request) {
                this.state.records = [];
                this.state.error = true;
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }
    onKeydown(ev) {
        const n = this.results.length;
        if (ev.key === "Escape") {
            this.state.open = false;
            this.input().blur();
        } else if (ev.key === "Enter" && n) {
            ev.preventDefault();
            this.select(this.results[this.state.index]);
        } else if (["ArrowDown", "ArrowUp"].includes(ev.key) && n) {
            ev.preventDefault();
            this.state.index = (this.state.index + (ev.key === "ArrowDown" ? 1 : n - 1)) % n;
        }
    }
    select(result) {
        this.state.open = false;
        if (result.menu) {
            return this.menuService.selectMenu(result.menu);
        }
        return this.action.doAction({ type: "ir.actions.act_window", res_model: result.model, res_id: result.id, views: [[false, "form"]] });
    }
}
