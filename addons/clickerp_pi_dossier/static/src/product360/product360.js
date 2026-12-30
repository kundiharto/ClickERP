import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { GuideLinks } from "@clickerp_guide/navigation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const SERVICE = "pi.product.360";

/**
 * Product 360° — tampilan BACA-SAJA. Semua data datang dari layanan agregasi server (pi.product.360);
 * komponen ini tidak menyimpan atau menghitung apa pun. Tab dimuat malas: hanya saat dibuka.
 */
export class Product360 extends Component {
    static template = "clickerp_pi_dossier.Product360";
    static components = { GuideLinks };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        const params = this.props.action.params || {};
        this.templateId = params.template_id || this.props.action.context?.active_id;
        this.state = proxy({ loading: true, header: null, tab: "summary", sections: {}, tabLoading: false, error: null });
        onMounted(() => this.init());
    }

    async init() {
        try {
            this.state.header = await this.orm.call(SERVICE, "get_header", [], { template_id: this.templateId });
            await this.openTab(this.state.tab);
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.loading = false;
        }
    }

    fail(e) {
        const message = e?.data?.message || e?.message || "Terjadi kesalahan.";
        this.state.error = message;
        this.notification.add(message, { type: "danger" });
    }

    async openTab(tab) {
        this.state.tab = tab;
        if (this.state.sections[tab]) {
            return;
        }
        this.state.tabLoading = true;
        try {
            const data = await this.orm.call(SERVICE, "get_tab", [], { template_id: this.templateId, tab });
            this.state.sections[tab] = data.sections;
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.tabLoading = false;
        }
    }

    async reload() {
        this.state.sections = {};
        this.state.loading = true;
        await this.init();
    }

    get sections() {
        return this.state.sections[this.state.tab] || [];
    }

    badgeClass(badge) {
        return "text-bg-" + (badge || "secondary");
    }

    cellOf(value) {
        return typeof value === "object" && value !== null ? value : { text: value ?? "" };
    }

    openRecord(cell) {
        if (cell?.open) {
            this.action.doAction({
                type: "ir.actions.act_window",
                res_model: cell.open.model,
                res_id: cell.open.id,
                views: [[false, "form"]],
                target: "current",
            });
        }
    }

    runAction(button) {
        return this.action.doAction(button.action);
    }
}

registry.category("actions").add("clickerp_pi_product360", Product360);
