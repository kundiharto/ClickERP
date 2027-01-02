import { Component, onWillStart, proxy, t, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/**
 * AddressInput — komponen alamat terpusat ClickERP (satu sumber kebenaran: AddressService di server).
 * Dipasang sebagai widget field `clickerp_address_input` pada satu field apa pun dari rekaman induk;
 * seluruh field alamat lain dipetakan lewat `options.map` (bawaan: nama kolom res.partner + clickerp_*).
 */
const DEFAULT_MAP = {
    street: "street", street2: "street2", zip: "zip", city: "city", state_text: "", district_text: "", subdistrict_text: "",
    country_id: "country_id", state_id: "state_id", city_id: "city_id",
    district_id: "clickerp_district_id", subdistrict_id: "clickerp_subdistrict_id",
    rt: "clickerp_rt", rw: "clickerp_rw", status: "clickerp_address_status", raw: "clickerp_address_raw",
};
const M2O = { country_id: "res.country", state_id: "res.country.state", city_id: "res.city",
    district_id: "clickerp.address.district", subdistrict_id: "clickerp.address.subdistrict" };
const LEVELS = ["state", "city", "district", "subdistrict"];
const STATUS_LABEL = { verified: "Terverifikasi", needs_review: "Perlu ditinjau", legacy: "Lama" };
const STATUS_CLASS = { verified: "text-bg-success", needs_review: "text-bg-warning", legacy: "text-bg-secondary" };

let countriesPromise = null;
function loadCountries(orm) {
    if (!countriesPromise) {
        countriesPromise = orm.searchRead("res.country", [], ["name", "code"], { order: "name", limit: 400 });
    }
    return countriesPromise;
}

export function addressMapFrom(options) {
    return { ...DEFAULT_MAP, ...(options.map || {}) };
}

export class AddressInput extends Component {
    static template = "clickerp_address.AddressInput";
    static displayName = "Alamat (Mesin Alamat)";
    props = useProps({
        ...standardFieldProps,
        map: t.object().optional({}),
        partial: t.boolean().optional(false),
        cityOnly: t.boolean().optional(false),
    });

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.timer = null;
        this.state = proxy({
            countries: [], cfg: null, global: { external_parser: false }, pasteOpen: false, pasteText: "", parsing: false,
            parsed: null, rows: [], undo: null, issues: {}, duplicates: [], preview: "", errors: [], busy: false, manual: {}, unloaded: "",
            open: "", query: "", hits: [],
        });
        onWillStart(async () => {
            this.state.countries = this.props.cityOnly ? [] : await loadCountries(this.orm);
            if (!this.props.cityOnly) {
                await this.loadConfig();
                await this.refreshPreview();
            }
        });
    }

    // ----------------------------------------------------------------- akses record
    get map() {
        return addressMapFrom({ map: this.props.map });
    }
    has(key) {
        const name = this.map[key];
        return Boolean(name) && name in this.props.record.fields;
    }
    val(key) {
        if (!this.has(key)) {
            return this.state.manual[key] || "";
        }
        const v = this.props.record.data[this.map[key]];
        return v === undefined ? "" : v;
    }
    m2o(key) {
        const v = this.val(key);
        return v && v.id ? v : null;
    }
    get readonly() {
        return this.props.readonly;
    }
    async set(vals) {
        const upd = {};
        for (const [key, value] of Object.entries(vals)) {
            if (this.has(key)) {
                upd[this.map[key]] = value;
            }
        }
        await this.props.record.update(upd);
        this.scheduleRefresh();
    }
    get countryId() {
        const c = this.m2o("country_id");
        return c ? c.id : false;
    }

    // ----------------------------------------------------------------- konfigurasi per negara
    async loadConfig() {
        const res = await rpc("/clickerp/address/config", { country_id: this.countryId || false });
        this.state.cfg = res.country;
        this.state.global = res.global;
    }
    get labels() {
        return (this.state.cfg && this.state.cfg.labels) || { state: "Provinsi", city: "Kota", district: "Kecamatan", subdistrict: "Kelurahan", zip: "Kode Pos" };
    }
    get levels() {
        if (this.props.cityOnly) { return [{ key: "city", label: "", idKey: "city_id", textKey: "city" }]; }
        const cfg = this.state.cfg || {};
        return LEVELS.filter((lv) => {
            if (lv === "district") {
                return cfg.has_districts && (this.has("district_id"));
            }
            if (lv === "subdistrict") {
                return cfg.has_subdistricts && (this.has("subdistrict_id"));
            }
            if (lv === "state") {
                return cfg.has_states !== false;
            }
            return true;
        }).map((key) => ({ key, label: this.labels[key], idKey: `${key}_id`, textKey: key === "city" ? "city" : `${key}_text` }));
    }
    get showRtRw() {
        return Boolean(this.state.cfg && this.state.cfg.has_districts && (this.has("rt") || this.has("rw")));
    }

    async onCountryChange(ev) {
        const id = parseInt(ev.target.value) || false;
        const c = this.state.countries.find((x) => x.id === id);
        await this.set({
            country_id: id ? { id, display_name: c.name } : false,
            state_id: false, city_id: false, district_id: false, subdistrict_id: false, city: "",
        });
        this.state.manual = {};
        await this.loadConfig();
    }

    // ----------------------------------------------------------------- cascade bertingkat
    parentParams(level) {
        const p = { country_id: this.countryId || false };
        const st = this.m2o("state_id"), ct = this.m2o("city_id"), dt = this.m2o("district_id");
        if (level !== "state" && st) { p.state_id = st.id; }
        if ((level === "district" || level === "subdistrict") && ct) { p.city_id = ct.id; }
        if (level === "subdistrict" && dt) { p.district_id = dt.id; }
        return p;
    }
    displayOf(lv) {
        const rec = this.m2o(lv.idKey);
        if (rec) { return rec.display_name; }
        return lv.key === "city" ? this.val("city") : (this.state.manual[lv.key] || (this.has(lv.textKey) ? this.val(lv.textKey) : ""));
    }
    isManual(lv) {
        return !this.props.cityOnly && !this.m2o(lv.idKey) && Boolean(this.displayOf(lv));
    }
    onFocusLevel(lv) {
        this.state.open = lv.key;
        this.state.query = "";
        this.runLookup(lv, "");
    }
    onInputLevel(lv, ev) {
        this.state.query = ev.target.value;
        this.state.open = lv.key;
        clearTimeout(this.lookupTimer);
        this.lookupTimer = setTimeout(() => this.runLookup(lv, this.state.query), 200);
    }
    async runLookup(lv, q) {
        const res = await rpc("/clickerp/address/lookup", { level: lv.key, q, limit: 12, ...this.parentParams(lv.key) });
        if (this.state.open === lv.key) {
            this.state.hits = res;
            if (!q) { this.state.unloaded = res.length ? "" : lv.key; }
        }
    }
    onBlurLevel(lv) {
        setTimeout(() => {
            if (this.state.open !== lv.key) { return; }
            if (this.props.cityOnly && this.state.query.trim()) { this.fillManual(lv); return; }     // yang diketik tidak hilang walau tidak dipilih dari daftar
            this.state.open = "";
        }, 180);
    }
    async pick(lv, hit) {
        const vals = { [lv.idKey]: { id: hit.id, display_name: hit.name } };
        if (lv.key === "state") { Object.assign(vals, { city_id: false, district_id: false, subdistrict_id: false }); }
        if (lv.key === "city") {
            Object.assign(vals, { district_id: false, subdistrict_id: false, city: hit.name });
            if (hit.state_id && !this.m2o("state_id")) { vals.state_id = { id: hit.state_id, display_name: hit.state_name }; }
        }
        if (lv.key === "district") {
            Object.assign(vals, { subdistrict_id: false });
            if (hit.city_id && !this.m2o("city_id")) { vals.city_id = { id: hit.city_id, display_name: hit.city_name }; }
        }
        if (lv.key === "subdistrict") {
            if (hit.zip) { vals.zip = hit.zip; }  // kode pos otomatis dari kelurahan terpilih
            if (hit.district_id && !this.m2o("district_id")) {
                vals.district_id = { id: hit.district_id, display_name: hit.name };
            }
        }
        delete this.state.manual[lv.key];
        this.state.open = "";
        await this.set(vals);
    }
    async fillManual(lv) {
        const text = (this.state.query || "").trim();
        if (!text) { return; }
        const vals = { [lv.idKey]: false };
        if (lv.key === "city") { vals.city = text; }
        if (lv.textKey !== lv.key && this.has(lv.textKey)) { vals[lv.textKey] = text; }
        this.state.manual[lv.key] = text;
        this.state.open = "";
        await this.set(vals);
        await this.markReview();
    }
    async clearLevel(lv) {
        const vals = { [lv.idKey]: false };
        if (lv.key === "city") { vals.city = ""; }
        delete this.state.manual[lv.key];
        await this.set(vals);
    }

    // ----------------------------------------------------------------- teks biasa & kode pos
    async onText(key, ev) {
        await this.set({ [key]: ev.target.value });
    }
    async onZip(ev) {
        const zip = ev.target.value.trim();
        await this.set({ zip });
        if (!zip || !this.countryId) { return; }
        const rev = await rpc("/clickerp/address/reverse_zip", { country_id: this.countryId, zip });
        if (!rev.found) { return; }
        const vals = {};
        if (rev.state && !this.m2o("state_id")) { vals.state_id = { id: rev.state.id, display_name: rev.state.name }; }
        if (rev.city && !this.m2o("city_id")) { vals.city_id = { id: rev.city.id, display_name: rev.city.name }; vals.city = rev.city.name; }
        if (rev.district && !this.m2o("district_id")) { vals.district_id = { id: rev.district.id, display_name: rev.district.name }; }
        if (rev.subdistrict && !this.m2o("subdistrict_id")) { vals.subdistrict_id = { id: rev.subdistrict.id, display_name: rev.subdistrict.name }; }
        if (Object.keys(vals).length) { await this.set(vals); }
    }

    // ----------------------------------------------------------------- validasi, status, pratinjau
    collect() {
        const v = {};
        for (const k of ["street", "street2", "zip", "city", "rt", "rw"]) { v[k] = this.val(k) || ""; }
        for (const k of Object.keys(M2O)) { const r = this.m2o(k); v[k] = r ? r.id : false; }
        for (const lv of ["state", "district", "subdistrict"]) {
            const tk = `${lv}_text`;
            v[tk] = this.has(tk) ? this.val(tk) : (this.state.manual[lv] || "");
        }
        return v;
    }
    scheduleRefresh() {
        clearTimeout(this.timer);
        if (this.props.cityOnly) { return; }
        this.timer = setTimeout(() => this.refreshPreview(true), 400);
    }
    async refreshPreview(writeStatus = false) {
        const values = this.collect();
        const res = await rpc("/clickerp/address/validate", { values, partial: this.props.partial });
        this.state.preview = res.formatted;
        this.state.errors = res.errors.concat(res.warnings);
        this.state.duplicates = res.duplicates;
        const issues = {};
        for (const e of res.errors) { issues[e.field] = true; }
        this.state.issues = issues;
        if (writeStatus && this.has("status") && !this.readonly) {
            const manual = this.levels.some((lv) => this.isManual(lv));
            const status = res.ok && res.complete && !manual ? "verified" : "needs_review";
            if (this.val("status") !== status) {
                await this.props.record.update({ [this.map.status]: status });
            }
        }
    }
    async markReview() {
        if (this.has("status") && this.val("status") !== "needs_review") {
            await this.props.record.update({ [this.map.status]: "needs_review" });
        }
    }
    get status() {
        return this.val("status") || "";
    }
    get statusLabel() { return STATUS_LABEL[this.status] || "Belum dinilai"; }
    get statusClass() { return STATUS_CLASS[this.status] || "text-bg-light border"; }
    get previewText() { return this.state.preview || ""; }
    get readonlyText() {
        return this.props.cityOnly ? this.val("city") : this.state.preview || this.val("street") || "";
    }

    // ----------------------------------------------------------------- Smart Paste
    togglePaste() {
        this.state.pasteOpen = !this.state.pasteOpen;
        if (this.state.pasteOpen && !this.state.pasteText) { this.state.pasteText = this.val("raw") || ""; }
    }
    onPasteInput(ev) { this.state.pasteText = ev.target.value; }
    async parsePaste() {
        const raw = this.state.pasteText.trim();
        if (!raw) { return; }
        this.state.parsing = true;
        try {
            const parsed = await rpc("/clickerp/address/parse", { raw, country_id: this.countryId || false });
            this.state.rows = this.buildRows(parsed);
            this.state.parsed = parsed;
        } finally {
            this.state.parsing = false;
        }
    }
    async parseExternal() {
        const raw = this.state.pasteText.trim();
        if (!raw) { return; }
        this.state.parsing = true;
        try {
            const res = await rpc("/clickerp/address/external_parse", { raw, country_id: this.countryId || false });
            if (res.enabled) {
                this.state.rows = this.buildRows(res.result);
                this.state.parsed = res.result;
            } else {
                this.notification.add(res.message, { type: "warning" });
            }
        } finally {
            this.state.parsing = false;
        }
    }
    // Satu baris per bagian alamat: nilai sekarang, nilai hasil urai, dan pilihan dipakai atau tidak.
    buildRows(p) {
        const v = p.values, labels = p.labels || {}, conf = p.fields || {};
        const rows = [];
        const add = (key, label, now, next, vals, confidence) => {
            if (next === now || (!next && !now)) { return; }
            rows.push({ key, label, now, next, vals, confidence, use: !now || confidence !== "low" });
        };
        const level = (key, label, textKey) => {
            const idKey = `${key}_id`;
            const next = labels[idKey] || v[textKey] || "";
            const cur = this.m2o(idKey);
            const now = cur ? cur.display_name : (this.val(textKey) || this.state.manual[key] || "");
            const vals = { [idKey]: v[idKey] ? { id: v[idKey], display_name: labels[idKey] || "" } : false, [textKey]: next };
            add(key, label, now, next, vals, (conf[idKey] || conf[textKey] || {}).confidence || "medium");
        };
        const text = (key, label) => {
            if (v[key] !== undefined) { add(key, label, this.val(key) || "", v[key], { [key]: v[key] }, (conf[key] || {}).confidence); }
        };
        level("country", _t("Negara"), "country_text");
        text("street", _t("Jalan"));
        text("rt", "RT");
        text("rw", "RW");
        level("subdistrict", this.labels.subdistrict, "subdistrict_text");
        level("district", this.labels.district, "district_text");
        level("city", this.labels.city, "city");
        level("state", this.labels.state, "state_text");
        text("zip", this.labels.zip);
        return rows;
    }
    get confidenceClass() {
        const lv = this.state.parsed && this.state.parsed.level;
        return lv === "high" ? "bg-success" : lv === "medium" ? "bg-warning" : "bg-danger";
    }
    async applyParsed() {
        const p = this.state.parsed;
        const rows = this.state.rows.filter((r) => r.use);
        if (!p || !rows.length) { return; }
        const before = { manual: { ...this.state.manual }, vals: { raw: this.val("raw") || "" } };
        const vals = { raw: this.state.pasteText };
        for (const row of rows) {
            for (const [key, value] of Object.entries(row.vals)) {
                if (!this.has(key)) { continue; }
                before.vals[key] = this.val(key) || (key.endsWith("_id") ? false : "");
                vals[key] = value;
            }
            if (LEVELS.includes(row.key)) {
                if (row.next && !row.vals[`${row.key}_id`]) { this.state.manual[row.key] = row.next; } else { delete this.state.manual[row.key]; }
            }
        }
        this.state.undo = before;
        await this.set(vals);
        await this.loadConfig();
        // bagian yang tidak cocok disorot saat keyakinan rendah → pengguna dipaksa meninjau
        if (p.level !== "high" || p.unmatched.length) { await this.markReview(); }
        this.state.pasteOpen = false;
    }
    async undoParsed() {
        const { vals, manual } = this.state.undo;
        this.state.undo = null;
        this.state.parsed = null;
        this.state.manual = manual;
        await this.set(vals);
        await this.loadConfig();
    }
    isUnmatched(lv) {
        const p = this.state.parsed;
        return Boolean(p && p.level !== "high" && p.unmatched.includes(lv.key)) || Boolean(this.state.issues[lv.idKey]);
    }
}

export const addressInputField = {
    component: AddressInput,
    displayName: _t("Alamat (Mesin Alamat)"),
    supportedTypes: ["char", "text"],
    fieldDependencies: ({ options }) => {
        const map = addressMapFrom(options || {});
        const types = { country_id: "many2one", state_id: "many2one", city_id: "many2one", district_id: "many2one",
            subdistrict_id: "many2one", street: "char", street2: "char", zip: "char", city: "char", rt: "char", rw: "char",
            status: "selection", raw: "text" };
        return Object.entries(types).filter(([k]) => map[k]).map(([k, type]) => ({ name: map[k], type }));
    },
    extractProps: ({ options }) => ({ map: options.map || {}, partial: Boolean(options.partial), cityOnly: Boolean(options.city_only) }),
};
registry.category("fields").add("clickerp_address_input", addressInputField);
