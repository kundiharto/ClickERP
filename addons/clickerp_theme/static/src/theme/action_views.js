import { patch } from "@web/core/utils/patch";
import { ActionPlugin } from "@web/webclient/actions/action_plugin";

/**
 * Tombol formulir melewati server yang melengkapi `views` dari `view_mode`. Layar khusus (Product 360°, Lantai Produksi, dan lainnya)
 * membuka aksi dari layanannya sendiri tanpa pelengkap itu, lalu berakhir "action.views is undefined". Di sini aturannya disamakan.
 */
function withViews(action) {
    if (typeof action !== "object" || action?.type !== "ir.actions.act_window" || action.views?.length) {
        return action;
    }
    const modes = (action.view_mode || (action.res_id ? "form" : "list,form")).split(",").map((mode) => mode.trim());
    const viewId = Array.isArray(action.view_id) ? action.view_id[0] : action.view_id;
    return { ...action, views: modes.map((mode) => [(modes.length === 1 && viewId) || false, mode]) };
}

patch(ActionPlugin.prototype, {
    setup() {
        super.setup(...arguments);
        const { doAction, loadAction } = this;
        this.doAction = (action, options) => doAction(withViews(action), options);
        this.loadAction = (action, context) => loadAction(withViews(action), context);
    },
});
