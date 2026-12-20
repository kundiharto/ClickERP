import { Component, markRaw, onWillStart, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { Model } from "@odoo/o-spreadsheet";
import { SpreadsheetComponent } from "@spreadsheet/actions/spreadsheet_component";
import { OdooDataProvider } from "@spreadsheet/data_sources/odoo_data_provider";
import { createDefaultCurrency } from "@spreadsheet/currency/helpers";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { debounce } from "@web/core/utils/timing";
import { cookie } from "@web/core/browser/cookie";

const DOC = "clickerp.documents.document";
const AUTOSAVE_MS = 1500;

function uuid() {
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
    });
}

/**
 * Kanal komunikasi edit bersama: pesan dikirim lewat RPC ke server, dan pesan dari
 * semua klien (termasuk milik sendiri, sebagai konfirmasi) diterima lewat bus.
 */
class BusTransport {
    constructor(orm, bus, docId, channel) {
        this.orm = orm;
        this.bus = bus;
        this.docId = docId;
        this.channel = channel;
        this.listeners = {};
        this.unsubscribe = null;
    }

    async start() {
        await this.bus.addChannel(this.channel);
        this.unsubscribe = this.bus.subscribe("clickerp_spreadsheet", (payload) => {
            if (payload.doc_id !== this.docId) {
                return;
            }
            for (const callback of Object.values(this.listeners)) {
                callback(payload.message);
            }
        });
    }

    stop() {
        if (this.unsubscribe) {
            this.unsubscribe();
        }
        this.bus.deleteChannel(this.channel);
    }

    async sendMessage(message) {
        return this.orm.call(DOC, "sheet_message", [[this.docId], message]);
    }

    onNewMessage(id, callback) {
        this.listeners[id] = callback;
    }

    leave(id) {
        delete this.listeners[id];
    }
}

export class ClickerpSpreadsheetEditor extends Component {
    static template = "clickerp_spreadsheet.Editor";
    static components = { SpreadsheetComponent };
    static displayName = "Spreadsheet";

    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.bus = useService("bus_service");
        this.state = proxy({
            loading: true,
            error: "",
            name: "",
            canEdit: false,
            lockedBy: "",
            collab: false,
            saveStatus: "saved",
            conflict: false,
            outOfSync: false,
            clients: 0,
        });
        this.docId = (this.props.action.params || this.props.action.context || {}).doc_id;
        this.model = null;
        this.transport = null;
        this.rev = 0;
        this.destroyed = false;
        this.autosave = debounce(() => this.save(), AUTOSAVE_MS);
        onWillStart(() => this.load());
        onWillUnmount(() => this.cleanup());
    }

    async load() {
        try {
            const res = await this.orm.call(DOC, "sheet_load", [[this.docId]]);
            this.rev = res.rev;
            this.state.name = res.name;
            this.state.canEdit = res.can_edit;
            this.state.lockedBy = res.locked_by || "";
            this.state.collab = res.collab;
            const odooDataProvider = new OdooDataProvider(this.env);
            const client = { id: uuid(), name: res.user_name };
            if (res.collab) {
                this.transport = new BusTransport(this.orm, this.bus, this.docId, res.channel);
                await this.transport.start();
            }
            const config = {
                custom: { env: this.env, orm: this.orm, odooDataProvider },
                mode: res.can_edit ? "normal" : "readonly",
                defaultCurrency: createDefaultCurrency(res.default_currency),
                external: { geoJsonService: this.env.services.geo_json_service },
                client,
                transportService: this.transport || undefined,
                colorScheme: cookie.get("color_scheme"),
            };
            const model = new Model(res.data, config, res.revisions || []);
            odooDataProvider.addEventListener("data-source-updated", () => model.dispatch("EVALUATE_CELLS"));
            model.on("update", this, this.onUpdate);
            model.on("unexpected-revision-id", this, () => {
                this.state.outOfSync = true;
            });
            this.model = markRaw(model);
        } catch (error) {
            this.state.error = (error && error.data && error.data.message) || (error && error.message) || String(error);
        } finally {
            this.state.loading = false;
        }
    }

    onUpdate() {
        if (this.destroyed || !this.model) {
            return;
        }
        if (this.state.collab) {
            this.state.clients = this.model.getters.getConnectedClients().size;
            return;
        }
        if (this.state.canEdit && !this.state.conflict) {
            this.state.saveStatus = "dirty";
            this.autosave();
        }
    }

    async save() {
        if (this.destroyed || !this.model || this.state.collab || !this.state.canEdit || this.state.conflict) {
            return;
        }
        this.state.saveStatus = "saving";
        try {
            const result = await this.orm.call(DOC, "sheet_save", [[this.docId], this.model.exportData(), this.rev]);
            if (result.conflict) {
                this.state.conflict = true;
                this.state.saveStatus = "conflict";
                return;
            }
            this.rev = result.rev;
            this.state.saveStatus = "saved";
        } catch (error) {
            this.state.saveStatus = "error";
            throw error;
        }
    }

    async saveNow() {
        if (this.state.saveStatus === "dirty") {
            await this.save();
        }
    }

    async cleanup() {
        this.destroyed = true;
        if (this.model) {
            this.model.off("update", this, this.onUpdate);
            if (!this.state.collab && this.state.saveStatus === "dirty" && this.state.canEdit && !this.state.conflict) {
                try {
                    await this.orm.call(DOC, "sheet_save", [[this.docId], this.model.exportData(), this.rev]);
                } catch {
                    // dibiarkan: pengguna sudah meninggalkan halaman
                }
            }
            if (this.state.collab) {
                await this.model.leaveSession();
            }
        }
        if (this.transport) {
            this.transport.stop();
        }
    }

    get statusLabel() {
        const labels = {
            saved: "Tersimpan",
            dirty: "Belum tersimpan…",
            saving: "Menyimpan…",
            conflict: "Bentrok: diubah di tempat lain",
            error: "Gagal menyimpan",
        };
        return this.state.collab ? "Edit bersama aktif" : labels[this.state.saveStatus];
    }

    async onRename(ev) {
        const name = ev.target.value.trim();
        if (!name || name === this.state.name) {
            ev.target.value = this.state.name;
            return;
        }
        await this.orm.call(DOC, "sheet_rename", [[this.docId], name]);
        this.state.name = name;
    }

    async onSaveVersion() {
        await this.saveNow();
        await this.orm.call(DOC, "sheet_save_version", [[this.docId]]);
        this.notification.add("Versi disimpan.", { type: "success" });
    }

    async openWizard(xmlId) {
        await this.saveNow();
        await this.action.doAction(xmlId, { additionalContext: { default_document_id: this.docId } });
    }

    onInsertData() {
        return this.openWizard("clickerp_spreadsheet.action_insert_wizard");
    }

    onAskAi() {
        return this.openWizard("clickerp_spreadsheet.action_ai_wizard");
    }

    async onDownload() {
        await this.action.doAction({
            type: "ir.actions.client",
            tag: "action_download_spreadsheet",
            params: { name: this.state.name, data: this.model.exportData(), stateUpdateMessages: [] },
        });
    }

    async onBack() {
        await this.saveNow();
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: DOC,
            res_id: this.docId,
            views: [[false, "form"]],
        });
    }

    onReload() {
        return this.action.doAction({
            type: "ir.actions.client",
            tag: "clickerp_spreadsheet_editor",
            params: { doc_id: this.docId },
        });
    }
}

registry.category("actions").add("clickerp_spreadsheet_editor", ClickerpSpreadsheetEditor, { force: true });
