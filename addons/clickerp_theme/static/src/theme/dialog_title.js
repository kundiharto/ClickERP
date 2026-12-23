import { t } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { ActionDialog } from "@web/webclient/actions/action_dialog";

// Jendela yang dibuka tanpa judul memakai nama aplikasi, bukan nama sistem intinya
for (const component of [Dialog, ActionDialog]) {
    component.propsSchema.title = t.string().optional("ClickERP");
}
