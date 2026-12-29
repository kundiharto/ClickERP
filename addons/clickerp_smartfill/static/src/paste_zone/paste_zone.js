import { Component, proxy, t, useProps } from "@odoo/owl";
import { deserializeDate, serializeDate } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";

const SOURCE_LABELS = { rule: "Aturan", lookup: "Data internal", ai: "AI (cadangan)" };
const CONF_LABELS = { high: "Yakin", medium: "Cukup yakin", low: "Perlu dicek" };

function readFile(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve({ name: file.name, mimetype: file.type, data: String(reader.result).split(",")[1] || "" });
        reader.onerror = reject;
        reader.readAsDataURL(file);
    });
}

/**
 * PasteOrDropZone — jalur cepat isian: tempel teks WhatsApp/email, tempel baris Excel, atau jatuhkan berkas PDF/gambar.
 * Server (clickerp.smartfill.service) menguraikan dengan aturan dulu; AI hanya bila admin mengizinkan dan Anda memintanya.
 * Hasil tampil sebagai pratinjau: isian keyakinan rendah disorot kuning, dan isian yang sudah Anda isi TIDAK ditimpa
 * kecuali Anda mencentang "Timpa". Tidak ada yang tersimpan sebelum Anda klik "Terapkan".
 */
export class PasteOrDropZone extends Component {
    static template = "clickerp_smartfill.PasteOrDropZone";
    props = useProps({
        ...standardWidgetProps,
        profile: t.string(),
        hint: t.string().optional(),
        columns: t.string().optional(),
    });

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = proxy({ text: "", dragging: false, busy: false, plan: null, files: [], aiEnabled: false, open: false });
        this.loadCaps();
    }

    async loadCaps() {
        try {
            const caps = await this.orm.call("clickerp.smartfill.service", "capabilities", []);
            this.state.aiEnabled = !!caps.ai_enabled;
        } catch {
            this.state.aiEnabled = false;
        }
    }

    sourceLabel(src) {
        return SOURCE_LABELS[src] || src;
    }
    confLabel(conf) {
        return CONF_LABELS[conf] || conf;
    }
    get columnList() {
        const spec = this.props.columns || "name:Kebutuhan,qty:Jumlah,uom_text:Satuan";
        return spec.split(",").map((c) => {
            const [key, label] = c.split(":");
            return { key: key.trim(), label: (label || key).trim() };
        });
    }
    get hintText() {
        return this.props.hint || "Tempel (Ctrl+V) pesan WhatsApp/email atau baris dari Excel di sini, atau seret berkas PDF/gambar ke kotak ini.";
    }

    // ---- masukan
    onDragOver(ev) {
        ev.preventDefault();
        this.state.dragging = true;
    }
    onDragLeave() {
        this.state.dragging = false;
    }
    async onDrop(ev) {
        ev.preventDefault();
        this.state.dragging = false;
        const files = [...(ev.dataTransfer?.files || [])];
        const text = ev.dataTransfer?.getData("text/plain") || "";
        await this.ingest(text, files);
    }
    async onPaste(ev) {
        const cd = ev.clipboardData;
        if (!cd) {
            return;
        }
        ev.preventDefault();
        await this.ingest(cd.getData("text/plain") || "", [...(cd.files || [])]);
    }
    async onPickFiles(ev) {
        const files = [...ev.target.files];
        ev.target.value = "";
        await this.ingest("", files);
    }
    toggle(item, key, ev) {
        item[key] = ev.target.checked;
    }
    /** Dua isian yang saling menggantikan (pelanggan lama atau nama baru): mencentang yang satu melepas yang lain. */
    toggleField(field, key, ev) {
        this.toggle(field, key, ev);
        if (!field[key]) {
            return;
        }
        for (const other of this.state.plan.fields) {
            if (other.item.alternative === field.name || field.item.alternative === other.name) {
                other.apply = false;
                other.overwrite = false;
            }
        }
    }
    onTextInput(ev) {
        this.state.text = ev.target.value;
    }
    async onReadText() {
        await this.ingest(this.state.text, []);
    }
    async onRetryAi() {
        await this.ingest(this.state.text || this.state.plan?.sourceText || "", this.state.files, true);
    }

    async ingest(text, files, useAi = false) {
        if (!text.trim() && !files.length) {
            this.notification.add("Tidak ada teks atau berkas yang bisa dibaca. Tempel teksnya atau seret berkasnya.", { type: "warning" });
            return;
        }
        this.state.busy = true;
        try {
            const encoded = await Promise.all(files.map(readFile));
            this.state.files = encoded;
            let res;
            if (encoded.length) {
                res = await this.orm.call("clickerp.smartfill.service", "parse_files", [this.props.profile, encoded, useAi]);
                if (text.trim()) {
                    const more = await this.orm.call("clickerp.smartfill.service", "parse_text", [this.props.profile, text, useAi]);
                    res.fields = { ...res.fields, ...more.fields };
                    res.rows = [...res.rows, ...more.rows];
                    res.summary.rows = res.rows.length;
                    res.summary.low += more.summary.low;
                }
            } else {
                res = await this.orm.call("clickerp.smartfill.service", "parse_text", [this.props.profile, text, useAi]);
            }
            this.state.text = text;
            this.state.plan = this.buildPlan(res, text);
            this.state.open = true;
        } catch (error) {
            this.notification.add("Teks belum bisa dibaca. Periksa isinya lalu coba lagi.", { type: "danger" });
            throw error;
        } finally {
            this.state.busy = false;
        }
    }

    // ---- pratinjau
    buildPlan(res, text) {
        const record = this.props.record;
        const fields = Object.entries(res.fields || {})
            .filter(([name, item]) => record.fields[name] && !(item.alternative && record.data[item.alternative]))
            .map(([name, item]) => {
                const current = record.data[name];
                // bawaan yang disebut `replaceable` (mis. mata uang perusahaan) dianggap belum dipilih pengguna
                const isEmpty = !current || (Array.isArray(current) && !current.length) || !!item.replaceable?.includes(current.id ?? current[0]);
                const same = !!current && this.sameValue(name, current, item);
                // rekaman lain yang hanya mirip: salah pilih berarti salah pelanggan, jadi pengguna yang mencentang
                const guess = isEmpty && record.fields[name].type === "many2one" && item.confidence === "low";
                return {
                    name,
                    label: record.fields[name].string,
                    item,
                    shown: item.display || item.value,
                    current: this.displayCurrent(name, current),
                    conflict: !isEmpty && !same,
                    same,
                    guess,
                    apply: isEmpty && !guess,
                    overwrite: false,
                };
            })
            .filter((f) => !f.same);
        const rows = (res.rows || []).map((row, idx) => ({ ...row, idx, include: !row.skip }));
        return { fields, rows, warnings: res.warnings || [], unreadable: res.unreadable || [], aiUsed: !!res.ai_used, sourceText: text, low: res.summary?.low || 0 };
    }
    sameValue(name, current, item) {
        const type = this.props.record.fields[name].type;
        if (type === "many2one") {
            return (current.id ?? current[0]) === item.value;
        }
        if (type === "date") {
            return !!current && serializeDate(current) === item.value;
        }
        return current === item.value;
    }
    displayCurrent(name, current) {
        if (!current) {
            return "";
        }
        if (this.props.record.fields[name].type === "many2one") {
            return current.display_name ?? current[1] ?? "";
        }
        if (this.props.record.fields[name].type === "date") {
            return serializeDate(current);
        }
        return String(current);
    }
    rowNote(row) {
        return Object.values(row.cells).map((c) => c.note).filter(Boolean).join("; ");
    }
    cellText(row, key) {
        const c = row.cells[key];
        return c ? c.display || c.value : "";
    }
    get hasPlan() {
        return !!this.state.plan;
    }
    get canApply() {
        const plan = this.state.plan;
        return plan && (plan.fields.some((f) => f.apply || f.overwrite) || plan.rows.some((r) => r.include) || this.state.files.length);
    }
    cancel() {
        this.state.plan = null;
        this.state.files = [];
        this.state.open = false;
    }

    // ---- penerapan
    async apply() {
        const plan = this.state.plan;
        const record = this.props.record;
        const updates = {};
        const applied = {};
        for (const f of plan.fields) {
            if (!(f.apply || f.overwrite) || (f.conflict && !f.overwrite)) {
                continue;
            }
            const type = record.fields[f.name].type;
            updates[f.name] =
                type === "many2one" ? { id: f.item.value, display_name: f.item.display || "" }
                : type === "date" ? deserializeDate(f.item.value)
                : f.item.value;
            applied[f.name] = { source: f.item.source, confidence: f.item.confidence };
        }
        if (Object.keys(updates).length) {
            await record.update(updates);
        }
        const rows = plan.rows.filter((r) => r.include);
        if (rows.length || this.state.files.length || Object.keys(applied).length) {
            // formulir hanya-baca (`always_editable`): tidak ada yang perlu disimpan; hak menulis baris diperiksa server
            const saved = record.isInEdition ? await record.save() : true;
            if (saved === false || !record.resId) {
                this.notification.add("Lengkapi dulu isian wajib dokumen ini, lalu klik “Terapkan” lagi. Hasil bacaan Anda masih tersimpan di sini.", { type: "warning" });
                return;
            }
            const out = await this.orm.call(record.resModel, "smartfill_apply", [[record.resId], this.props.profile, {
                rows: rows.map((r) => ({ cells: r.cells, raw: r.raw })),
                source_text: plan.sourceText,
                attachments: this.state.files,
                applied_meta: applied,
            }]);
            const created = out.created || 0;
            const parts = [];
            if (created) {
                const low = out.low ? `, ${out.low} perlu dicek (disorot kuning)` : "";
                parts.push(`${created} baris ditambahkan${low}`);
            }
            if (Object.keys(applied).length) {
                parts.push(`${Object.keys(applied).length} isian terisi`);
            }
            this.notification.add(parts.join("; ") + ".", { type: "success" });
            await record.load();
        }
        this.cancel();
        this.state.text = "";
    }
}

export const pasteOrDropZone = {
    component: PasteOrDropZone,
    extractProps: ({ attrs, options }) => ({
        profile: attrs.profile,
        hint: attrs.hint,
        columns: attrs.columns,
        // options="{'always_editable': true}": profil ini hanya menambah baris di model lain, jadi tetap bisa dipakai oleh
        // peran yang boleh menulis baris itu walau formulir induknya hanya-baca
        ...(options?.always_editable ? { readonly: false } : {}),
    }),
};
registry.category("view_widgets").add("clickerp_paste_zone", pasteOrDropZone);
