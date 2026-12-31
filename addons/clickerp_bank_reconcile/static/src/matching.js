import { askAction } from "@clickerp_guide/action_confirm";
import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const ST = "account.bank.statement.line";
const nf = new Intl.NumberFormat("id-ID", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export class BankMatching extends Component {
    static template = "clickerp_bank_reconcile.Matching";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.state = proxy({
            journals: [], journalId: null, onlyOpen: true, lines: [], total: 0, openTotal: 0,
            loading: true, error: "", notice: "", expanded: null, preview: null,
            panel: { combos: [], combosMore: false, combosAmbiguous: false, combo: null, writeoff: null, plan: null, suggestions: [], results: [], batches: [], term: "", selected: [], models: [], accounts: [], accountQuery: "", account: null, label: "", modelId: "" },
        });
        onMounted(() => this.init());
    }

    fmt(v) {
        return nf.format(v || 0);
    }
    fail(e) {
        this.state.error = e.data?.message || e.message || "Terjadi kesalahan.";
    }

    async init() {
        try {
            this.state.journals = await this.orm.call(ST, "clickerp_journals", []);
            const want = this.props.action.context?.journal_id;
            const first = this.state.journals.find((j) => j.id === want) || this.state.journals.find((j) => j.open) || this.state.journals[0];
            if (first) {
                this.state.journalId = first.id;
                await this.loadLines();
                await this.showLine(this.props.action.context?.line_id);
            }
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.loading = false;
        }
    }

    /** Dibuka dari dokumen lain untuk satu mutasi: barisnya ditaruh paling atas dan panelnya langsung terbuka. */
    async showLine(id) {
        if (!id) {
            return;
        }
        const index = this.state.lines.findIndex((l) => l.id === id);
        const info = index >= 0 ? this.state.lines.splice(index, 1)[0] : await this.orm.call(ST, "clickerp_line_info", [[id]]);
        this.state.lines.unshift(info);
        if (!info.is_reconciled) {
            await this.expand(this.state.lines[0]);
        }
    }

    async loadLines() {
        this.state.expanded = null;
        const d = await this.orm.call(ST, "clickerp_get_lines", [this.state.journalId, this.state.onlyOpen, 0, 60]);
        this.state.lines = d.lines;
        this.state.total = d.total;
        this.state.openTotal = d.open_total;
        const j = this.state.journals.find((x) => x.id === this.state.journalId);
        if (j) {
            j.open = d.open_total;
        }
    }
    async pickJournal(id) {
        this.state.journalId = id;
        this.state.preview = null;
        this.state.error = "";
        await this.loadLines();
    }
    async toggleFilter() {
        this.state.onlyOpen = !this.state.onlyOpen;
        await this.loadLines();
    }

    // ---- panel rekonsiliasi
    async expand(line) {
        if (this.state.expanded === line.id) {
            this.state.expanded = null;
            return;
        }
        const p = this.state.panel;
        Object.assign(p, { combos: [], combosMore: false, combosAmbiguous: false, combo: null, writeoff: null, plan: null, suggestions: [], results: [], batches: [], term: "", selected: [], models: [], accounts: [], accountQuery: "", account: null, label: "", modelId: "" });
        this.state.expanded = line.id;
        try {
            let combos;
            [p.suggestions, p.models, p.batches, combos] = await Promise.all([
                this.orm.call(ST, "clickerp_suggest", [[line.id]]),
                this.orm.call(ST, "clickerp_models", [[line.id]]),
                this.orm.call(ST, "clickerp_batches", [[line.id]]),
                this.orm.call(ST, "clickerp_combos", [[line.id]]),
            ]);
            p.combos = combos.combos;
            p.combosMore = combos.more;
            p.combosAmbiguous = combos.ambiguous;
        } catch (e) {
            this.fail(e);
        }
    }
    async search(line) {
        this.state.panel.results = await this.orm.call(ST, "clickerp_search_items", [[line.id], this.state.panel.term]);
    }
    isSelected(item) {
        return this.state.panel.selected.some((s) => s.id === item.id);
    }
    toggleItem(item) {
        const sel = this.state.panel.selected;
        this.dropCombo();
        const i = sel.findIndex((s) => s.id === item.id);
        if (i >= 0) {
            sel.splice(i, 1);
        } else {
            sel.push({ ...item, amount: "", full: false });
        }
        return this.refreshPlan();
    }

    // ---- transfer gabungan
    comboText(c) {
        const parts = [`${c.items.length} dokumen, jumlahnya ${this.fmt(c.total)}`];
        if (c.deduction) {
            parts.push(`${c.gap > 0 ? "dikurangi" : "ditambah"} ${c.deduction.label} ${this.fmt(Math.abs(c.gap))}`);
        }
        parts.push(`= ${this.fmt(c.amount)}`);
        return parts.join(" ");
    }
    /** Mengisi pilihan di panel. Belum membukukan apa pun: pengguna tetap menekan Validasi. */
    pickCombo(c) {
        const p = this.state.panel;
        p.selected = c.items.map((item) => ({ ...item, amount: "", full: true }));
        p.writeoff = c.deduction;
        p.combo = c.key;
        p.account = c.deduction ? { id: c.deduction.account_id } : null;
        p.accountQuery = c.deduction ? c.deduction.account : "";
        p.accounts = [];
        p.label = c.deduction ? c.deduction.label : "";
        p.plan = null;
    }
    /** Pilihannya diubah sendiri: potongan dari saran tidak berlaku lagi. */
    dropCombo() {
        const p = this.state.panel;
        if (p.writeoff) {
            Object.assign(p, { writeoff: null, account: null, accountQuery: "", label: "" });
        }
        p.combo = null;
    }

    // ---- mata uang asing: hitungannya selalu dari server, sama dengan yang dibukukan
    isForeign(line) {
        return line.foreign || this.state.panel.selected.some((s) => s.foreign);
    }
    choice() {
        const p = this.state.panel;
        const matches = p.selected.map((s) => ({ aml_id: s.id, amount: s.amount !== "" ? parseFloat(s.amount) : null, full: s.full }));
        const writeoff = p.account ? { ...(p.writeoff || {}), account_id: p.account.id, label: p.label || null } : null;
        return [matches, writeoff, !p.account && p.modelId ? parseInt(p.modelId, 10) : null];
    }
    async refreshPlan() {
        const p = this.state.panel;
        const line = this.state.lines.find((l) => l.id === this.state.expanded);
        if (!line || !p.selected.length || !this.isForeign(line)) {
            p.plan = null;
            return;
        }
        const ticket = (this.planTicket = (this.planTicket || 0) + 1);
        const plan = await this.orm.call(ST, "clickerp_preview", [[line.id], ...this.choice()]);
        if (ticket === this.planTicket) {
            p.plan = plan;
        }
    }
    setAmount(item, value) {
        item.amount = value;
        this.dropCombo();
        return this.refreshPlan();
    }
    setFull(item, value) {
        item.full = value;
        this.dropCombo();
        return this.refreshPlan();
    }
    setModel(value) {
        this.state.panel.modelId = value;
        return this.refreshPlan();
    }
    fmtRate(v) {
        return new Intl.NumberFormat("id-ID", { maximumFractionDigits: 4 }).format(v || 0);
    }
    remainder(line) {
        let left = line.amount;
        for (const s of this.state.panel.selected) {
            const want = s.amount !== "" ? Math.abs(parseFloat(s.amount) || 0) : Math.abs(s.residual);
            const part = Math.sign(s.residual) * (s.full ? Math.abs(s.residual) : Math.min(Math.abs(s.residual), want));
            left -= part;
        }
        return left;
    }
    /** Nama pemilik kelebihannya, bila transaksinya melebihi dokumen terpilih dan semuanya milik satu mitra. */
    creditTo(line) {
        const p = this.state.panel;
        if (!p.selected.length || p.account || p.modelId || p.writeoff) {
            return "";
        }
        if (p.plan) {
            return p.plan.credit_to || "";
        }
        const left = this.remainder(line);
        const [first] = p.selected;
        const same = first.owner && p.selected.every((s) => s.owner === first.owner && Math.sign(s.residual) === Math.sign(line.amount));
        return !line.foreign && same && Math.abs(left) >= 0.005 && Math.sign(left) === Math.sign(line.amount) ? first.owner_name : "";
    }
    async keepCredit(line) {
        const [matches] = this.choice();
        await this.run(line, () => this.orm.call(ST, "clickerp_reconcile", [[line.id], matches, { keep_credit: true }]));
    }
    onAccountInput(ev) {
        const hadAccount = this.state.panel.account;
        this.state.panel.accountQuery = ev.target.value;
        this.state.panel.account = null;
        this.state.panel.writeoff = null;
        if (hadAccount) {
            this.refreshPlan();
        }
        return this.searchAccounts();
    }
    async searchAccounts() {
        const q = this.state.panel.accountQuery.trim();
        if (!q) {
            this.state.panel.accounts = [];
            return;
        }
        this.state.panel.accounts = await this.orm.searchRead("account.account", ["|", ["code", "=ilike", q + "%"], ["name", "ilike", q]], ["id", "code", "name"], { limit: 8 });
    }
    pickAccount(a) {
        this.state.panel.account = a;
        this.state.panel.accounts = [];
        this.state.panel.accountQuery = `${a.code} ${a.name}`;
        return this.refreshPlan();
    }
    async validate(line) {
        await this.run(line, () => this.orm.call(ST, "clickerp_reconcile", [[line.id], ...this.choice()]));
    }
    async applyModel(line, m) {
        await this.run(line, () => this.orm.call(ST, "clickerp_apply_model", [[line.id], m.id]));
    }
    async applyBatch(line, b) {
        await this.run(line, () => this.orm.call(ST, "clickerp_reconcile_batch", [[line.id], b.id]));
    }
    async undo(line) {
        await this.run(line, () => this.orm.call(ST, "clickerp_undo", [[line.id]]));
    }
    async remove(line) {
        const plain = { risk: "critical", purpose: "Menghapus transaksi bank ini.", undo: "Tidak bisa dikembalikan.", confirm: "Ya, Hapus Transaksi" };
        await askAction(this, { model: ST, name: "unlink", ids: [line.id], label: "Hapus Transaksi Bank", plain }, async () => {
            this.state.error = "";
            try {
                await this.orm.call(ST, "clickerp_delete", [[line.id]]);
                await this.loadLines();
            } catch (e) {
                this.fail(e);
            }
        });
    }
    async run(line, fn) {
        this.state.error = "";
        try {
            const info = await fn();
            const i = this.state.lines.findIndex((l) => l.id === line.id);
            if (i >= 0) {
                if (info.is_reconciled && this.state.onlyOpen) {
                    this.state.lines.splice(i, 1);
                    this.state.openTotal -= 1;
                    const j = this.state.journals.find((x) => x.id === this.state.journalId);
                    if (j) {
                        j.open = Math.max(0, j.open - 1);
                    }
                    this.state.expanded = null;
                } else {
                    this.state.lines[i] = info;
                    if (info.is_reconciled) {
                        this.state.expanded = null;
                    } else {
                        this.state.expanded = null; // expand() menutup baris yang sedang terbuka
                        await this.expand(info);
                    }
                }
            }
        } catch (e) {
            this.fail(e);
        }
    }
    async autoReconcile() {
        this.state.error = "";
        try {
            const rows = await this.orm.call(ST, "clickerp_auto_preview", [this.state.journalId]);
            if (!rows.length) {
                this.state.notice = "Tidak ada transaksi yang cocok untuk direkonsiliasi otomatis.";
                return;
            }
            this.state.preview = rows.map((r) => ({ ...r, selected: r.confidence === "high" }));
        } catch (e) {
            this.fail(e);
        }
    }
    get previewCount() {
        return this.state.preview.filter((r) => r.selected).length;
    }
    togglePreview(row) {
        row.selected = !row.selected;
    }
    cancelPreview() {
        this.state.preview = null;
    }
    async runPreview() {
        const ids = this.state.preview.filter((r) => r.selected).map((r) => r.id);
        this.state.preview = null;
        this.state.error = "";
        try {
            const r = await this.orm.call(ST, "clickerp_auto_reconcile", [this.state.journalId], { line_ids: ids });
            const failed = r.failed ? `, ${r.failed} gagal` : "";
            this.state.notice = `${r.reconciled} transaksi direkonsiliasi otomatis${failed}.`;
            await this.loadLines();
        } catch (e) {
            this.fail(e);
        }
    }
    importFile() {
        this.action.doAction({ type: "ir.actions.act_window", name: "Impor file", res_model: "clickerp.bank.import", views: [[false, "form"]], target: "new", context: { default_journal_id: this.state.journalId } });
    }
    findDuplicates() {
        this.action.doAction("clickerp_bank_import.action_clickerp_bank_duplicate");
    }
    openEntry(line) {
        this.action.doAction({ type: "ir.actions.act_window", res_model: "account.move", res_id: line.move_id, views: [[false, "form"]] });
    }
}

registry.category("actions").add("clickerp_bank_reconcile.matching", BankMatching);
