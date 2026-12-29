import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";

/** Beranda ClickPublish. Server menentukan isinya menurut hak pembacanya; layar ini hanya menampilkannya. */
export class PublishHome extends Component {
    static template = "clickerp_publish.Home";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ loading: true, error: "", data: null });
        onMounted(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call("clickerp.publish.home", "get_data", []);
        } catch (e) {
            this.state.error = e?.data?.message || "Beranda gagal dimuat. Periksa koneksi, lalu coba lagi.";
        } finally {
            this.state.loading = false;
        }
    }

    get cards() {
        const d = this.state.data;
        const cards = [
            { code: "turns", title: "Menunggu giliran Anda", icon: "inbox", data: d.turns, empty: "Tidak ada yang menunggu Anda.", more: "clickerp_project.action_my_work" },
            {
                code: "requests", title: d.team ? "Permintaan yang masih berjalan" : "Permintaan Anda", icon: "clipboard-list", data: d.requests,
                empty: d.team ? "Tidak ada permintaan yang berjalan." : "Belum ada permintaan. Klik “Minta Layanan” untuk memulai.",
                more: d.team ? "clickerp_pi_creative.action_pi_creative_request" : "clickerp_publish.action_my_request",
            },
        ];
        if (d.team) {
            cards.push(
                { code: "almost", title: "Produk yang hampir siap tampil", icon: "package-check", data: d.almost, empty: "Belum ada produk yang tinggal kurang satu atau dua syarat.",
                  note: d.almost.all ? `${d.almost.ready} dari ${d.almost.all} produk sudah siap` : "Sedang dihitung", more: "clickerp_publish.action_readiness" },
                { code: "problems", title: "Halaman yang bermasalah", icon: "triangle-alert", data: d.problems, empty: "Tidak ada halaman yang rusak, usang, atau harus ditarik.", more: "clickerp_pi_content.action_pi_publication" },
            );
        }
        return cards;
    }

    open(row) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: row.model, res_id: row.id, views: [[false, "form"]] });
    }

    ask() {
        return this.action.doAction("clickerp_publish.action_service_request", { onClose: () => this.load() });
    }
}

registry.category("actions").add("clickerp_publish_home", PublishHome);
