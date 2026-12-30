import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { GuideLinks } from "@clickerp_guide/navigation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "pi.presence.map";

/** Peta Kehadiran Digital: matriks produk × website. Data sepenuhnya dari server; komponen tidak menyimpan apa pun. */
export class PresenceMap extends Component {
    static template = "clickerp_pi_content.PresenceMap";
    static components = { GuideLinks };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({ loading: true, data: null, search: "", only: "all", offset: 0, detail: null });
        onMounted(() => this.load());
    }

    async load() {
        this.state.loading = true;
        try {
            this.state.data = await this.orm.call(MODEL, "get_matrix", [], {
                search: this.state.search, only: this.state.only, offset: this.state.offset,
            });
        } catch (e) {
            this.notification.add(e?.data?.message || "Gagal memuat Peta Kehadiran.", { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    onSearch(ev) {
        this.state.search = ev.target.value;
        this.state.offset = 0;
        this.state.detail = null;
        return this.load();
    }

    filter(only) {
        this.state.only = only;
        this.state.offset = 0;
        this.state.detail = null;
        return this.load();
    }

    page(step) {
        this.state.offset = Math.max(0, this.state.offset + step * this.state.data.limit);
        return this.load();
    }

    cell(row, website) {
        return row.cells[website.id] || { status: "none", label: "", badge: "", date: "" };
    }

    async openCell(row, website) {
        this.state.detail = await this.orm.call(MODEL, "get_cell", [], { product_id: row.id, website_id: website.id });
        this.state.detail.productId = row.id;
        this.state.detail.websiteId = website.id;
    }

    openRecord(model, id) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: model, res_id: id, views: [[false, "form"]] });
    }

    newMapping() {
        return this.action.doAction({
            type: "ir.actions.act_window", res_model: "pi.product.website", views: [[false, "form"]],
            context: { default_product_tmpl_id: this.state.detail.productId, default_website_id: this.state.detail.websiteId },
        });
    }
}

registry.category("actions").add("clickerp_pi_presence_map", PresenceMap);
