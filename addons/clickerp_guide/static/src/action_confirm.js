import { onMounted, proxy, signal, t, useProps } from "@odoo/owl";
import { ConfirmationDialog, confirmationDialogProps } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { DynamicList } from "@web/model/relational_model/dynamic_list";
import { ActionMenus } from "@web/search/action_menus/action_menus";
import { FormController } from "@web/views/form/form_controller";
import { KanbanController } from "@web/views/kanban/kanban_controller";
import { ListController } from "@web/views/list/list_controller";
import { ViewButton } from "@web/views/view_button/view_button";

const SERVICE = "clickerp.guide.service";

/**
 * Dialog konfirmasi yang menyebut dokumennya, akibatnya, dan cara mengoreksinya. Pencegah klik ganda, Esc, dan pintasannya
 * dari dialog bawaan. Isinya disusun server (`action_brief`).
 */
export class ActionConfirmDialog extends ConfirmationDialog {
    static template = "clickerp_guide.ActionConfirm";
    props = useProps({ ...confirmationDialogProps, brief: t.object(), onMute: t.function().optional() });

    setup() {
        super.setup();
        this.choice = proxy({ sure: false, mute: false });
        this.cancelRef = signal.ref();
        this.confirmRef = signal.ref();
        onMounted(() => {
            // Enter menjalankan tindakannya, kecuali yang tidak bisa dibatalkan: fokusnya di "Batal"
            (this.brief.risk === "critical" ? this.cancelRef() : this.confirmRef())?.focus();
        });
    }
    get brief() {
        return this.props.brief;
    }
    get recordText() {
        const { count, names, more } = this.brief.records || {};
        if (!count) {
            return "";
        }
        if (count === 1) {
            return names[0] || "";
        }
        // tanpa teks bertingkat (`…${`…`}`): pemampat berkasnya membuang spasi di dalamnya
        return more ? names.join(", ") + ", dan " + more + " lainnya" : names.join(", ");
    }
    get waiting() {
        return this.brief.acknowledge && !this.choice.sure;
    }
    async _confirm() {
        if (this.waiting) {
            return;
        }
        if (this.choice.mute) {
            this.props.onMute?.();
        }
        return super._confirm();
    }
}

/** Isi dialog dari server. `null` bila server tidak bisa menjawab; pemanggilnya memakai dialog bawaan. */
async function loadBrief(orm, model, name, kind, ids, label, clean = true) {
    try {
        return await orm.silent.call(SERVICE, "action_brief", [model, name, kind, ids, label, clean]);
    } catch {
        return null;
    }
}

function dialogProps(brief, label, confirm, orm, model) {
    return {
        title: label || _t("Konfirmasi"),
        brief,
        confirmLabel: brief.confirm,
        confirmClass: brief.risk === "critical" ? "btn-danger" : "btn-primary",
        cancelLabel: _t("Batal"),
        confirm,
        cancel: () => {},
        onMute: () => orm.silent.call(SERVICE, "mute_action", [model, brief.name]).catch(() => {}),
    };
}

/**
 * Untuk komponen layar sendiri (tombol yang memanggil server langsung): tanyakan dulu, lalu jalankan `run` tepat sekali.
 * Dijalankan langsung bila tindakannya memang tidak perlu ditanyakan. Selesai setelah dialognya ditutup.
 *
 * `plain` { purpose, confirm, risk, undo } dipakai bila tindakannya tidak ada di katalog atau server tidak menjawab; tanpa `name` selalu dipakai.
 */
export async function askAction({ orm, dialog }, { model, name, ids = [], label, plain }, run) {
    let brief = name && (await loadBrief(orm, model, name, "object", ids, label));
    if (brief?.skip) {
        return run();
    }
    if (!brief?.known) {
        if (!plain) {
            return run();
        }
        brief = { risk: "high", effects: [], facts: [], undo: "", check: "", ...plain };
    }
    await new Promise((resolve) => {
        dialog.add(ActionConfirmDialog, dialogProps(brief, label, run, orm, model), { onClose: resolve });
    });
}

/** Teks konfirmasi yang ditulis tampilannya sendiri, untuk tindakan yang belum ada penjelasannya. */
function plainBrief(clickParams, label, records) {
    return { risk: "high", purpose: clickParams.confirm, effects: [], facts: [], undo: "", check: "", records, confirm: clickParams["confirm-label"] || `Ya, ${label || _t("Lanjutkan")}` };
}

patch(ViewButton.prototype, {
    setup() {
        super.setup(...arguments);
        this.guideDialog = useService("dialog");
        this.guideOrm = useService("orm");
        this.guideAsking = false;
        const handle = this.handleViewButton;
        this.handleViewButton = (params) => (params.clickParams.confirm ? this.askBefore(handle, params) : handle(params));
    },
    /** Tombol yang perlu ditanyakan: susun dialognya, lalu jalankan jalur bawaan tepat sekali. */
    async askBefore(handle, params) {
        if (this.guideAsking) {
            return; // klik kedua selagi dialognya disiapkan
        }
        this.guideAsking = true;
        try {
            const { name, type, confirm, ...rest } = params.clickParams;
            const { resModel, resId, resIds } = params.getResParams();
            const many = Array.isArray(resIds) && !this.props.record;
            const ids = many ? resIds : resId ? [resId] : [];
            const clean = !(await this.props.record?.isDirty?.());
            const label = this.buttonLabel || this.props.title || "";
            const brief = await loadBrief(this.guideOrm, resModel, name, type, ids, label, clean);
            const run = () => handle({ ...params, clickParams: { ...rest, name, type } });
            if (brief?.skip) {
                return run();
            }
            const shown = brief?.known ? brief : plainBrief(params.clickParams, label, brief?.records);
            await new Promise((resolve) => {
                this.guideDialog.add(ActionConfirmDialog, dialogProps(shown, label, run, this.guideOrm, resModel), { onClose: resolve });
            });
        } finally {
            this.guideAsking = false;
        }
    },
});

/** Menu Tindakan: tindakan yang mengubah banyak data sekaligus menyebut jumlahnya dulu. */
patch(ActionMenus.prototype, {
    setup() {
        super.setup(...arguments);
        this.guideDialog = useService("dialog");
    },
    async executeAction(action) {
        const execute = () => super.executeAction(action);
        const { resModel, isDomainSelected, domain, context } = this.props;
        const ids = isDomainSelected ? await this.orm.search(resModel, domain, { context }) : this.props.getActiveIds();
        const brief = await loadBrief(this.orm, resModel, String(action.id), "server", ids, action.name);
        if (!brief || brief.skip) {
            return execute();
        }
        this.guideDialog.add(ActionConfirmDialog, dialogProps(brief, action.name, execute, this.orm, resModel));
    },
});

/** Hapus dan arsip: menyebut datanya, yang ikut terhapus, dan apakah bisa dikembalikan. */
async function askRemoval(model, name, ids, label, confirm, fallback) {
    const { resModel } = model.root;
    const brief = await loadBrief(model.orm, resModel, name, "object", ids, label);
    if (!brief) {
        return fallback();
    }
    model.dialog.add(ActionConfirmDialog, dialogProps(brief, label, confirm, model.orm, resModel));
}

function guardDeletion(controller) {
    const original = controller.deleteRecordsWithConfirmation;
    controller.deleteRecordsWithConfirmation = async (props, records) => {
        const { root } = controller.model;
        const list = root instanceof DynamicList;
        const ids = records ? records.map((record) => record.resId).filter(Boolean) : await root.getResIds(true);
        const confirm = props?.confirm || (() => (list ? root.deleteRecords(records) : Promise.all(records.map((record) => record.delete()))));
        return askRemoval(controller.model, "unlink", ids, _t("Hapus"), confirm, () => original(props, records));
    };
}
patch(ListController.prototype, {
    setup() {
        super.setup(...arguments);
        guardDeletion(this);
    },
});
patch(KanbanController.prototype, {
    setup() {
        super.setup(...arguments);
        guardDeletion(this);
    },
});
patch(FormController.prototype, {
    setup() {
        super.setup(...arguments);
        guardDeletion(this);
    },
    getStaticActionMenuItems() {
        const items = super.getStaticActionMenuItems(...arguments);
        if (items.archive) {
            const original = items.archive.callback;
            items.archive.callback = () =>
                askRemoval(this.model, "action_archive", [this.model.root.resId], _t("Arsipkan"), () => this.model.root.archive(), original);
        }
        return items;
    },
});
patch(DynamicList.prototype, {
    async toggleArchiveWithConfirmation(archive, props = {}) {
        const original = () => super.toggleArchiveWithConfirmation(archive, props);
        if (!archive) {
            return original();
        }
        const selected = this.isDomainSelected || this.selection.length > 0;
        const ids = await this.getResIds(selected);
        return askRemoval(this.model, "action_archive", ids, _t("Arsipkan"), props.confirm || (() => this.archive(selected)), original);
    },
});
