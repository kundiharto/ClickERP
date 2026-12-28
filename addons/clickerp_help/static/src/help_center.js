import { Component, markup, onMounted, onPatched, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { router } from "@web/core/browser/router";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { HelpFeedback } from "./feedback";
import { EFFORTS, NO_FILTER, SORTS, STATUS_TABS, countByStatus, isFinished, pageOf, pickFriction } from "./friction_list";
import { AVAILABILITY, FREQUENCY, FRICTION_STATUS, LEVELS, PERMISSION_MODES, SOLUTIONS, formatDate, get, search } from "./library";

const TABS = { mine: "saya", roles: "peran", chain: "rantai", friction: "peluang" };
const EMPTY = { query: "", role: "", level: "", module: "", availability: "" };

export class HelpCenter extends Component {
    static template = "clickerp_help.HelpCenter";
    static components = { LucideIcon, HelpFeedback };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.notification = useService("notification");
        this.action = useService("action");
        this.menu = useService("menu");
        this.levels = LEVELS;
        this.levelKeys = Object.keys(LEVELS);
        this.solutionKeys = Object.keys(SOLUTIONS);
        this.availability = AVAILABILITY;
        this.solutions = SOLUTIONS;
        this.modes = PERMISSION_MODES;
        this.frictionStatus = FRICTION_STATUS;
        this.frictionTabs = STATUS_TABS;
        this.efforts = EFFORTS;
        this.sorts = SORTS;
        this.isFinished = isFinished;
        this.frequency = FREQUENCY;
        this.formatDate = formatDate;
        const start = { ...router.current, ...(this.props.action.context?.clickerp_help || {}) };
        const tab = Object.keys(TABS).find((key) => TABS[key] === start.tab);
        this.state = proxy({
            loading: true, error: "", catalog: null,
            tab: tab || (start.modul || start.peran ? "roles" : "mine"),
            filters: { ...EMPTY, module: start.modul || "", role: start.peran || "" },
            code: start.kasus ? String(start.kasus) : "", detail: null, detailError: "",
            friction: null, frictionError: "", frictionFilters: { ...NO_FILTER, status: STATUS_TABS.some(([key]) => key === start.status) ? start.status : NO_FILTER.status }, frictionPage: Number(start.hal) || 1, open: "",
        });
        this.request = 0;
        useBus(this.env.bus, "CLICKERP_HELP:SHOW", ({ detail }) => this.show(detail));
        onMounted(() => this.load());
        onPatched(() => this.revealTab());
        onWillUnmount(() => (this.gone = true));
    }

    // ---- memuat
    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.catalog = await get("catalog");
            if (!this.state.catalog.my_roles.length && this.state.tab === "mine" && !this.state.filters.module) {
                this.state.tab = "roles";
            }
        } catch (error) {
            this.state.error = error.message;
        }
        this.state.loading = false;
        if (this.state.code) {
            await this.openCase(this.state.code);
            return;
        }
        this.sync();
        if (this.state.tab === "friction") {
            await this.loadFriction();
        }
    }

    async loadFriction() {
        this.state.frictionError = "";
        try {
            this.state.friction = await get("friction");
        } catch (error) {
            this.state.frictionError = error.message;
        }
    }

    async openCase(code) {
        const request = ++this.request;
        Object.assign(this.state, { code, detail: null, detailError: "" });
        this.sync();
        try {
            const detail = await get(`case/${encodeURIComponent(code)}`);
            if (request === this.request) {
                this.state.detail = detail;
                this.env.config?.setDisplayName?.(detail.title);
            }
        } catch (error) {
            if (request === this.request) {
                this.state.detailError = error.status === 404 || error.status === 400 ? "Kasus ini tidak ada di katalog." : error.message;
            }
        }
        this.scrollTop();
    }

    // ---- berpindah
    /** Alamat mengikuti yang tampil, supaya tombol kembali di peramban dan tautan yang disalin membuka halaman yang sama. */
    sync() {
        if (this.gone) {
            return;
        }
        const { code, tab, filters, frictionFilters, frictionPage } = this.state;
        const listing = !code && tab === "friction";
        router.pushState({
            kasus: code || undefined, tab: code || tab === "mine" ? undefined : TABS[tab],
            modul: (!code && filters.module) || undefined, peran: (!code && filters.role) || undefined,
            status: listing && frictionFilters.status !== NO_FILTER.status ? frictionFilters.status : undefined, hal: listing && frictionPage > 1 ? frictionPage : undefined,
        });
    }

    show({ code = "", module = "" } = {}) {
        if (code) {
            return this.openCase(code);
        }
        Object.assign(this.state, { code: "", detail: null, tab: "roles", filters: { ...EMPTY, module } });
        this.sync();
    }

    setTab(tab) {
        Object.assign(this.state, { tab, code: "", detail: null, detailError: "", filters: { ...EMPTY } });
        this.env.config?.setDisplayName?.("Pusat Panduan");
        this.sync();
        this.scrollTop();
        if (tab === "friction" && !this.state.friction) {
            return this.loadFriction();
        }
    }

    back() {
        Object.assign(this.state, { code: "", detail: null, detailError: "" });
        this.env.config?.setDisplayName?.("Pusat Panduan");
        this.sync();
        this.scrollTop();
    }

    /** Di layar sempit deretan tab bisa digeser; tab yang aktif selalu dibuat terlihat. */
    revealTab() {
        const active = document.querySelector(".ch-tabs .active");
        if (active && active.textContent !== this.revealed) {
            this.revealed = active.textContent;
            active.scrollIntoView({ block: "nearest", inline: "nearest" });
        }
    }

    scrollTop() {
        document.querySelector(".ch-page .ck-scroll")?.scrollTo?.({ top: 0 });
    }

    setFilter(name, value) {
        this.state.filters = { ...this.state.filters, [name]: value };
        this.sync();
    }

    setQuery(ev) {
        this.state.filters = { ...this.state.filters, query: ev.target.value };
    }

    clearFilters() {
        this.state.filters = { ...EMPTY };
        this.sync();
    }

    setFrictionFilter(name, value) {
        Object.assign(this.state, { frictionFilters: { ...this.state.frictionFilters, [name]: value }, frictionPage: 1, open: "" });
        this.sync();
    }

    /** Status dan urutannya dipertahankan; yang dihapus hanya yang menyempitkan. */
    clearFrictionFilters() {
        const { status, sort } = this.state.frictionFilters;
        Object.assign(this.state, { frictionFilters: { ...NO_FILTER, status, sort }, frictionPage: 1, open: "" });
        this.sync();
    }

    turnFriction(step) {
        Object.assign(this.state, { frictionPage: this.frictionPage.page + step, open: "" });
        this.sync();
        this.scrollTop();
    }

    // ---- isi tab
    get tabs() {
        const tabs = [["mine", "Untuk Peran Saya"], ["roles", "Semua Peran"], ["chain", "Rantai Lintas Peran"]];
        if (this.state.catalog?.can_see_friction) {
            tabs.push(["friction", "PR Otomasi & Friction"]);
        }
        return tabs;
    }

    get filtering() {
        return Object.values(this.state.filters).some(Boolean);
    }

    get scope() {
        const { catalog, tab } = this.state;
        if (tab === "chain") {
            return catalog.tutorials.filter((item) => item.primary_role === "end-to-end");
        }
        if (tab === "mine") {
            const mine = new Set(catalog.my_roles);
            return catalog.tutorials.filter((item) => mine.has(item.primary_role) || (item.primary_role === "end-to-end" && item.related_roles.some((role) => mine.has(role))));
        }
        return catalog.tutorials;
    }

    get results() {
        const found = search(this.scope, this.state.filters);
        // yang siap dibaca lebih dulu; urutan lainnya tetap
        const order = Object.keys(AVAILABILITY);
        return found.map((item, index) => ({ item, index })).sort((a, b) => order.indexOf(a.item.availability) - order.indexOf(b.item.availability) || a.index - b.index).map((x) => x.item);
    }

    get showRoleCards() {
        return this.state.tab === "roles" && !this.filtering;
    }

    /** Peran yang semua kasusnya di luar hak pembaca tidak ditampilkan sebagai kartu kosong. */
    get roleCards() {
        return this.state.catalog.roles.filter((role) => role.total);
    }

    get options() {
        const { catalog } = this.state;
        const used = new Set(this.scope.flatMap((item) => item.modules));
        return {
            roles: this.roleCards,
            modules: Object.entries(catalog.modules).filter(([key]) => used.has(key)).sort((a, b) => a[1].localeCompare(b[1])),
        };
    }

    roleName(slug) {
        return this.state.catalog?.roles.find((role) => role.slug === slug)?.name || slug;
    }

    moduleName(key) {
        return this.state.catalog?.modules[key] || key;
    }

    percent(role) {
        return `width:${role.total ? Math.round((100 * role.ready) / role.total) : 0}%`;
    }

    get frictionPage() {
        const { items, modules } = this.state.friction;
        return pageOf(pickFriction(items, this.state.frictionFilters, modules), this.state.frictionPage);
    }

    get frictionCounts() {
        return countByStatus(this.state.friction.items, this.state.frictionFilters, this.state.friction.modules);
    }

    get frictionNarrowed() {
        return ["query", "priority", "module", "effort", "solution"].some((name) => this.state.frictionFilters[name]);
    }

    get frictionModules() {
        const { items, modules } = this.state.friction;
        return [...new Set(items.map((item) => item.module_key))].map((key) => [key, modules[key] || key]).sort((a, b) => a[1].localeCompare(b[1]));
    }

    toggle(id) {
        this.state.open = this.state.open === id ? "" : id;
    }

    // ---- rincian kasus
    /** Isinya disusun server oleh parser dengan daftar izin lalu disaring lagi oleh pembersih HTML bawaan. */
    html(text) {
        return markup(text || "");
    }

    /** Tautan di isi artikel: kasus lain dibuka di halaman ini, layar kerja dibuka lewat `onOpenScreen`. */
    onContentClick(ev) {
        const link = ev.target.closest?.("a[href^='/help/'], a[href^='/odoo/']");
        const href = link?.getAttribute("href");
        if (href?.startsWith("/odoo/")) {
            this.onOpenScreen(ev, href);
        } else if (href) {
            this.onOpenCase(ev, href.split("/")[2]);
        }
    }

    /** Layar dibuka seperti dari menu. Lewat alamatnya, sebagian layar memunculkan jendela konfirmasi berbahasa Inggris. */
    async onOpenScreen(ev, url) {
        const action = /^\/odoo\/(?:action-)?([\w.-]+)$/.exec(url)?.[1];
        if (action && !ev.ctrlKey && !ev.metaKey && !ev.shiftKey) {
            ev.preventDefault();
            const screen = await this.action.loadAction(action);
            const menu = this.menu.getAll().find((item) => item.actionID === screen.id);
            await (menu ? this.menu.selectMenu(menu) : this.action.doAction(screen, { clearBreadcrumbs: true }));
        }
    }

    onOpenCase(ev, code) {
        if (!ev.ctrlKey && !ev.metaKey && !ev.shiftKey) {
            ev.preventDefault();
            this.openCase(code);
        }
    }

    async copyLink() {
        try {
            await browser.navigator.clipboard.writeText(`${browser.location.origin}/help/${this.state.code}`);
            this.notification.add("Tautan kasus sudah disalin.", { type: "success" });
        } catch {
            this.notification.add("Tautan tidak bisa disalin otomatis. Salin dari bilah alamat peramban.", { type: "warning" });
        }
    }
}

registry.category("actions").add("clickerp_help", HelpCenter);
