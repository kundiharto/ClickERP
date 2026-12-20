import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const SVC = "clickerp.address.service";

export class AddressHygiene extends Component {
    static template = "clickerp_address.Hygiene";
    static displayName = "Address Hygiene";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ summary: null, review: [], dups: [], error: "", msg: "" });
        onWillStart(() => this.load());
    }

    async load() {
        try {
            this.state.summary = await this.orm.call(SVC, "hygiene_summary", []);
            this.state.review = await this.orm.call(SVC, "hygiene_review_list", ["needs_review", 50, 0]);
            this.state.dups = await this.orm.call(SVC, "hygiene_duplicates", [50]);
            this.state.error = "";
        } catch (e) {
            this.state.error = (e && e.data && e.data.message) || String(e);
        }
    }

    get cards() {
        const s = this.state.summary;
        if (!s) {
            return [];
        }
        return [
            { label: "Total alamat", value: s.total },
            { label: "Terverifikasi", value: s.by_status.verified },
            { label: "Perlu ditinjau", value: s.by_status.needs_review },
            { label: "Lama (legacy)", value: s.by_status.legacy },
            { label: "Tanpa kota master", value: s.no_city_master },
            { label: "Tanpa kode pos", value: s.no_zip },
            { label: "Grup duplikat", value: s.duplicate_groups },
            { label: "Kontak belum dipindah", value: s.partners_without_address_row },
        ];
    }

    async autoResolve() {
        const res = await this.orm.call(SVC, "hygiene_auto_resolve", [200]);
        this.state.msg = `${res.resolved} alamat dicocokkan otomatis ke master.`;
        await this.load();
    }

    open(id) {
        return this.action.doAction({
            type: "ir.actions.act_window", res_model: "clickerp.partner.address", res_id: id, views: [[false, "form"]],
        }, { onClose: () => this.load() });
    }
}

registry.category("actions").add("clickerp_address.hygiene", AddressHygiene);
