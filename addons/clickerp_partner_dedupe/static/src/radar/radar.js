import { Component, proxy, t, useEffect, useProps, onWillDestroy } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

/**
 * Duplicate Radar — kartu kandidat duplikat (internal dulu), lalu opsional "Cari di Maps".
 * Logika ada di server (partner.dedupe.service); komponen ini hanya menampilkan & memicu aksi.
 * Dipasang sebagai <widget name="partner_dedupe_radar"/> di form kontak dan lead.
 */
const SOURCES = {
    partner: {
        model: "res.partner",
        map: { name: "name", is_company: "is_company", email: "email", phone: "phone", vat: "vat", street: "street",
               street2: "street2", zip: "zip", city: "city", parent_id: "parent_id", external_place_id: "external_place_id" },
    },
    lead: {
        model: "crm.lead",
        map: { name: "partner_name", email: "email_from", phone: "phone", street: "street", street2: "street2", zip: "zip", city: "city",
               linked_partner_id: "partner_id" },
        personField: "contact_name",   // sama dengan _dedupe_payload di server: lead tanpa perusahaan memakai nama orangnya
    },
    inquiry: {
        model: "pi.inquiry",
        map: { name: "customer_name", email: "email_from", phone: "phone" },
    },
};
const BADGE = { NPWP: "text-bg-danger", NIK: "text-bg-danger", "Maps Pin": "text-bg-danger", Telepon: "text-bg-warning",
    Email: "text-bg-warning", Domain: "text-bg-info", Alamat: "text-bg-warning", "Nama Mirip": "text-bg-secondary",
    Alias: "text-bg-info", Kota: "text-bg-light", "Induk Sama": "text-bg-light", Hierarki: "text-bg-info" };
const REASONS = [
    ["different_legal_entity", "Badan hukum berbeda"], ["shared_office_phone", "Telepon kantor bersama"], ["new_branch", "Cabang baru"],
    ["shared_building", "Gedung/lokasi bersama"], ["different_person_same_name", "Orang berbeda, nama sama"], ["other", "Lainnya"],
];
const DEBOUNCE = 600;

export class PartnerDedupeRadar extends Component {
    static template = "clickerp_partner_dedupe.Radar";
    props = useProps({
        record: t.object(),
        readonly: t.boolean().optional(false),
        source: t.string().optional("partner"),
    });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.timer = null;
        this.mapsTimer = null;
        this.seq = 0;
        this.state = proxy({
            candidates: [], loaded: false, busy: false, place: { enabled: false }, overrideFor: false, reason: "", note: "",
            mapsOpen: false, mapsQuery: "", mapsResults: [], mapsMsg: "", mapsBusy: false, draftNote: "",
        });
        useEffect(() => this.schedule(), () => [this.payloadKey]);
        onWillDestroy(() => {
            clearTimeout(this.timer);
            clearTimeout(this.mapsTimer);
        });
    }

    get cfg() {
        return SOURCES[this.props.source] || SOURCES.partner;
    }
    has(key) {
        return Boolean(this.cfg.map[key]) && this.cfg.map[key] in this.props.record.fields;
    }
    val(key) {
        if (!this.has(key)) {
            return "";
        }
        const v = this.props.record.data[this.cfg.map[key]];
        return v === undefined || v === null ? "" : v;
    }
    get payload() {
        const p = {};
        for (const key of Object.keys(this.cfg.map)) {
            let v = this.val(key);
            if (v && typeof v === "object" && "id" in v) {
                v = v.id;
            }
            p[key] = v === false ? "" : v;
        }
        if (this.props.source !== "partner") {
            p.is_company = Boolean(p.name);
            if (!p.name && this.cfg.personField) {
                p.name = this.props.record.data[this.cfg.personField] || "";
            }
        }
        return p;
    }
    get payloadKey() {
        return JSON.stringify(this.payload);
    }
    get excludeId() {
        return (this.isPartner && this.props.record.resId) || null; // id lead/inquiry bukan id kontak
    }
    get isPartner() {
        return this.props.source === "partner";
    }

    schedule() {
        clearTimeout(this.timer);
        const p = this.payload;
        if (this.props.readonly || String(p.name || "").trim().length < 3) {
            this.state.candidates = [];
            this.state.loaded = false;
            return;
        }
        this.timer = setTimeout(() => this.refresh(), DEBOUNCE);
    }

    async refresh() {
        const seq = ++this.seq;
        this.state.busy = true;
        try {
            const res = await rpc("/clickerp_dedupe/candidates", { payload: this.payload, exclude_id: this.excludeId });
            if (seq === this.seq) {
                this.state.candidates = res.candidates;
                this.state.place = res.place;
                this.state.loaded = true;
            }
        } catch {
            // Radar tidak boleh menghalangi input manual
        } finally {
            if (seq === this.seq) {
                this.state.busy = false;
            }
        }
    }

    badgeClass(label) {
        return BADGE[label] || "text-bg-secondary";
    }
    confidenceClass(c) {
        return { high: "text-bg-danger", medium: "text-bg-warning" }[c.confidence] || "text-bg-light border";
    }
    confidenceLabel(c) {
        return { high: "Sangat mirip", medium: "Mungkin sama" }[c.confidence] || "Sedikit mirip";
    }
    levelClass(c) {
        return { exact: "border-danger", high: "border-warning", warn: "border-warning", low: "border-secondary", hierarchy: "border-info" }[c.match_level] || "";
    }
    get hasMatches() {
        return this.state.candidates.length > 0;
    }
    get reasons() {
        return REASONS;
    }

    // ------------------------------------------------------------------ aksi kartu
    async useExisting(c) {
        if (this.isPartner) {
            // draf kembar ini dibatalkan; tanpa ini, meninggalkan formulir menyimpannya otomatis dan ditolak gerbang duplikat
            await this.props.record.discard();
            await this.action.doAction({ type: "ir.actions.act_window", res_model: "res.partner", res_id: c.partner_id,
                views: [[false, "form"]], target: "current" });
        } else {
            await this.props.record.update({ partner_id: { id: c.partner_id, display_name: c.name } });
        }
    }
    async addAsChild(c) {
        if (!this.isPartner || !this.has("parent_id")) {
            return;
        }
        const upd = { parent_id: { id: c.partner_id, display_name: c.name } };
        if (c.suggestion === "contact" && "is_company" in this.props.record.fields) {
            upd.is_company = false;
        }
        await this.props.record.update(upd);
    }
    askOverride(c) {
        this.state.overrideFor = c.partner_id;
    }
    async confirmOverride() {
        if (!this.state.reason) {
            return;
        }
        if (this.isPartner) {
            await this.props.record.update({ duplicate_override_reason: this.state.reason, duplicate_override_note: this.state.note });
        }
        this.state.overrideFor = false;
    }

    // ------------------------------------------------------------------ Maps (opsional, hanya bila provider aktif)
    openMaps() {
        this.state.mapsOpen = true;
        this.state.mapsQuery = String(this.val("name") || "");
        this.state.mapsResults = [];
        this.state.mapsMsg = "";
    }
    onMapsInput(ev) {
        this.state.mapsQuery = ev.target.value;
        clearTimeout(this.mapsTimer);
        if (this.state.mapsQuery.trim().length < 3) {
            this.state.mapsResults = [];
            return;
        }
        this.mapsTimer = setTimeout(() => this.searchMaps(), DEBOUNCE);
    }
    async searchMaps() {
        this.state.mapsBusy = true;
        try {
            const res = await rpc("/clickerp_dedupe/place/autocomplete", { query: this.state.mapsQuery });
            this.state.mapsResults = res.results || [];
            this.state.mapsMsg = res.ok ? (this.state.mapsResults.length ? "" : _t("Tidak ada hasil di Maps.")) : res.message;
        } catch {
            this.state.mapsMsg = _t("Layanan peta tidak tersedia. Isi data secara manual.");
        } finally {
            this.state.mapsBusy = false;
        }
    }
    async pickPlace(r) {
        this.state.mapsBusy = true;
        try {
            const res = await rpc("/clickerp_dedupe/place/details", { place_id: r.place_id });
            if (!res.ok) {
                this.state.mapsMsg = res.message;
                return;
            }
            await this.applyDraft(res.draft);
            this.state.draftNote = res.disclaimer;
            this.state.mapsOpen = false;
            this.state.mapsResults = [];
            this.schedule(); // jalankan ulang Radar sebelum user menyimpan
        } catch {
            this.state.mapsMsg = _t("Layanan peta tidak tersedia. Isi data secara manual.");
        } finally {
            this.state.mapsBusy = false;
        }
    }
    async applyDraft(d) {
        const rec = this.props.record;
        const upd = {};
        const set = (field, value) => {
            if (field in rec.fields && value !== undefined && value !== null && value !== "") {
                upd[field] = value;
            }
        };
        set(this.cfg.map.name, d.name);
        set(this.cfg.map.street, d.street);
        set(this.cfg.map.zip, d.zip);
        set(this.cfg.map.city, d.city);
        set(this.cfg.map.phone, d.phone);
        if (this.isPartner) {
            set("external_place_id", d.external_place_id);
            set("external_place_provider", d.external_place_provider);
            for (const [key, model] of [["country_id", "res.country"], ["state_id", "res.country.state"], ["city_id", "res.city"],
                ["clickerp_district_id", "clickerp.address.district"], ["clickerp_subdistrict_id", "clickerp.address.subdistrict"]]) {
                if (d[key] && key in rec.fields) {
                    const [row] = await this.orm.read(model, [d[key]], ["display_name"]);
                    upd[key] = { id: d[key], display_name: row.display_name };
                }
            }
            set("clickerp_rt", d.clickerp_rt);
            set("clickerp_rw", d.clickerp_rw);
            set("clickerp_address_status", "needs_review");
        }
        await rec.update(upd);
    }
}

export const partnerDedupeRadar = {
    component: PartnerDedupeRadar,
    fieldDependencies: ({ options }) => {
        const src = SOURCES[(options || {}).source || "partner"] || SOURCES.partner;
        const types = { name: "char", is_company: "boolean", email: "char", phone: "char", vat: "char", street: "char",
            street2: "char", zip: "char", city: "char", parent_id: "many2one", linked_partner_id: "many2one",
            external_place_id: "char" };
        const deps = Object.entries(src.map).map(([k, f]) => ({ name: f, type: types[k] || "char" }));
        if (!(options || {}).source || options.source === "partner") {
            deps.push({ name: "duplicate_override_reason", type: "selection" }, { name: "duplicate_override_note", type: "text" },
                { name: "external_place_provider", type: "selection" });
        }
        return deps;
    },
    extractProps: ({ options }) => ({ source: (options || {}).source || "partner" }),
};
registry.category("view_widgets").add("partner_dedupe_radar", partnerDedupeRadar);
