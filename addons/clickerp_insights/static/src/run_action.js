import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";

const TYPES = { blocked: "warning", failed: "danger" };

/** Jalankan satu tindakan lewat gerbang server. Dipakai layar Insights dan lampu, supaya pertanyaan, penolakan, dan layar kirimnya sama.
 *
 * `services`: {orm, action, dialog, notification}. `closed` dipanggil setelah tindakan selesai atau layar kirimnya ditutup, saat hasilnya mungkin sudah berubah. */
export async function runAction(services, { id, code, values = {}, key, confirmed = false }, closed) {
    const { orm, action, dialog, notification } = services;
    const result = await orm.call("clickerp.insight.action.run", "execute", [id, code, values, key, confirmed]);
    if (result.state === "ask") {
        const agreed = await new Promise((resolve) => {
            dialog.add(
                ConfirmationDialog,
                { title: "Periksa dulu", body: result.message, confirmLabel: "Lanjutkan", cancelLabel: "Batal", confirm: () => resolve(true), cancel: () => resolve(false) },
                { onClose: () => resolve(false) }
            );
        });
        return agreed ? runAction(services, { id, code, values, key, confirmed: true }, closed) : result;
    }
    if (result.message && !result.open) {
        notification.add(result.message, { type: TYPES[result.state] || "success" });
    }
    if (result.open) {
        await action.doAction(result.open, { onClose: () => closed(result) });
        if (result.open.target === "new") {
            return result;
        }
    }
    await closed(result);
    return result;
}
