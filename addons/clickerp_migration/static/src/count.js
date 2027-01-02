import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { number } from "./start";

const MODEL = "clickerp.migration.count";
const PAGE = 60;
const flat = (text) => (text || "").toLowerCase().replace(/[^a-z0-9]/g, "");

/** Lembar Hitung: barang dicari atau dipindai, lalu dijawab ada berapa. Tidak ada yang dianggap ada tanpa dihitung orang. */
export class CountSheet extends Component {
    static template = "clickerp_migration.Count";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.number = number;
        this.state = proxy({ sheet: null, error: "", told: null, busy: false, place: "", find: "", left: true, shown: PAGE, asking: false });
        onMounted(() => this.load());
    }

    async call(method, args = []) {
        this.state.busy = true;
        this.state.told = null;
        try {
            return await this.orm.call(MODEL, method, args);
        } catch (e) {
            this.state.told = { kind: "bad", text: e?.data?.message || "Gagal tersambung ke server. Coba lagi sebentar lagi." };
            return null;
        } finally {
            this.state.busy = false;
        }
    }
    async load() {
        const sheet = await this.call("sheet");
        this.state.error = sheet ? "" : this.state.told.text;
        this.state.sheet = sheet || this.state.sheet;
    }

    get rows() {
        return this.state.sheet.rows;
    }
    get done() {
        return this.rows.filter((row) => row.counted).length;
    }
    get places() {
        return [...new Set(this.rows.map((row) => row.place))].map((name) => {
            const mine = this.rows.filter((row) => row.place === name);
            return { name, left: mine.filter((row) => !row.counted).length };
        });
    }
    get matching() {
        const find = flat(this.state.find);
        return this.rows.filter((row) => (!this.state.place || row.place === this.state.place) && (find ? flat(`${row.serial} ${row.product} ${row.brand} ${row.code}`).includes(find) : !this.state.left || !row.counted));
    }
    get different() {
        return this.rows.filter((row) => row.counted && row.qty !== row.expected);
    }
    /** Nomor seri dijawab dengan satu ketukan; selebihnya diketik jumlahnya. */
    single(row) {
        return Boolean(row.serial) && row.numbered;
    }

    async count(row, qty) {
        const saved = await this.call("count", [row.id, qty]);
        if (saved) {
            Object.assign(row, saved);
        }
        return saved;
    }
    type(row, ev) {
        const text = ev.target.value.trim().replace(",", ".");
        if (text === "" ? row.counted : !row.counted || Number(text) !== row.qty) {
            return this.count(row, text === "" ? null : Number(text));
        }
    }
    /** Pemindai mengetik lalu menekan Enter: bila tepat satu yang cocok, langsung dicatat ada. */
    async scan() {
        const found = this.matching.filter((row) => flat(row.serial) === flat(this.state.find));
        if (found.length !== 1 || !this.single(found[0])) {
            this.state.told = found.length ? null : { kind: "bad", text: "Nomor itu tidak ada di daftar. Bila barangnya ada, tambahkan di Inventaris Fisik setelah stok awal dipasang." };
            return;
        }
        if (await this.count(found[0], 1)) {
            this.state.find = "";
            this.state.told = { kind: "good", text: `${found[0].serial}, ${found[0].product}: ada.` };
        }
    }
    async post() {
        const sheet = await this.call("post");
        this.state.asking = false;
        if (sheet) {
            this.state.sheet = sheet;
        }
    }
    openFree() {
        return this.action.doAction({ type: "ir.actions.act_window", name: "Belum Ada Harga Pokok", res_model: "product.product", views: [[false, "list"], [false, "form"]], domain: [["id", "in", [...this.state.sheet.free]]] });
    }
    openStock() {
        return this.action.doAction("stock.action_view_inventory_tree");
    }
}

registry.category("actions").add("clickerp_migration.count", CountSheet);
