import { _t } from "@web/core/l10n/translation";
import { useDropzone } from "@web/core/dropzone/dropzone_hook";
import { registry } from "@web/core/registry";
import { checkFileSize, useFileUploader } from "@web/core/utils/files";
import { useService } from "@web/core/utils/hooks";
import { KanbanController } from "@web/views/kanban/kanban_controller";
import { kanbanView } from "@web/views/kanban/kanban_view";
import { ListController } from "@web/views/list/list_controller";
import { listView } from "@web/views/list/list_view";

const WIZARD = "clickerp.documents.upload.wizard";

/** Berkas yang dijatuhkan dibawa ke formulir Unggah; pengguna memeriksa folder dan berkas kembar sebelum menyimpan. */
const withUpload = (Controller) =>
    class extends Controller {
        setup() {
            super.setup();
            this.uploadAction = useService("action");
            this.uploadNotification = useService("notification");
            this.uploadFiles = useFileUploader();
            useDropzone(this.rootRef, (ev) => this.onDropFiles(ev), "o_clickerp_doc_dropzone", () => this.canUpload);
        }
        get canUpload() {
            return !this.env.inDialog;
        }
        /** Folder yang sedang dibuka di panel kiri, dan rekaman asal bila daftar ini dibuka dari sebuah rekaman. */
        get uploadContext() {
            const folder = this.env.searchModel.getSections((s) => s.type === "category" && s.fieldName === "folder_id")[0];
            const { default_res_model, default_res_id } = this.props.context || {};
            return {
                ...(folder && folder.activeValueId ? { default_folder_id: folder.activeValueId } : {}),
                ...(default_res_model && default_res_id ? { default_res_model, default_res_id } : {}),
            };
        }
        openUpload(context = {}) {
            return this.uploadAction.doAction("clickerp_documents.action_upload_wizard", {
                additionalContext: { ...this.uploadContext, ...context },
            });
        }
        async onDropFiles(ev) {
            const files = [...ev.dataTransfer.files].filter((f) => checkFileSize(f.size, this.uploadNotification));
            if (!files.length) {
                return;
            }
            const sent = await this.uploadFiles("/web/binary/upload_attachment", {
                csrf_token: odoo.csrf_token,
                ufile: files,
                model: WIZARD,
                id: 0,
            });
            const failed = (sent || []).filter((f) => f.error);
            const ids = (sent || []).filter((f) => f.id).map((f) => f.id);
            if (failed.length) {
                this.uploadNotification.add(_t("%s berkas gagal diunggah.", failed.length), { type: "danger" });
            }
            if (ids.length) {
                await this.openUpload({ default_attachment_ids: [[6, 0, ids]] });
            }
        }
    };

registry.category("views").add("clickerp_documents_kanban", {
    ...kanbanView,
    Controller: withUpload(KanbanController),
    buttonTemplate: "clickerp_documents.KanbanButtons",
});
registry.category("views").add("clickerp_documents_list", {
    ...listView,
    Controller: withUpload(ListController),
    buttonTemplate: "clickerp_documents.ListButtons",
});
