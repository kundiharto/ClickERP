import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "hcm.my.space";

/** Kepegawaian Saya: semua milik karyawan yang sedang masuk. Isi, hak, dan tombolnya ditentukan server. */
export class MySpace extends Component {
    static template = "clickerp_hcm.MySpace";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ data: null, error: "", busy: false });
        // Modul lain mengubah datanya di luar layar ini (mis. absen dari bilah atas): kartunya ikut berubah tanpa Muat Ulang.
        useBus(this.env.bus, "HCM:RELOAD", () => this.load());
        onWillStart(() => this.load());
    }

    async load(method = "get_data", args = []) {
        this.state.busy = true;
        try {
            this.state.data = await this.orm.call(MODEL, method, args);
            this.state.error = "";
        } catch (e) {
            this.state.error = e?.data?.message || "Data gagal dimuat. Klik Muat Ulang untuk mencoba lagi.";
            if (method !== "get_data") {
                // Tindakannya ditolak karena keadaannya sudah berubah: tampilkan yang sekarang, alasannya tetap terbaca di atas.
                this.state.data = await this.orm.call(MODEL, "get_data", []).catch(() => this.state.data);
            }
        } finally {
            this.state.busy = false;
        }
    }

    run(button) {
        if (button.event) {
            return this.env.bus.trigger(button.event, button.detail || {});
        }
        if (button.method) {
            return this.load(button.method, button.args || []);
        }
        return this.action.doAction(button.action, { onClose: () => this.load() });
    }
}

registry.category("actions").add("clickerp_hcm_my_space", MySpace);
