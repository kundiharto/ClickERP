import { registry } from "@web/core/registry";
import { user } from "@web/core/user";

const DEBOUNCE = 300;

export const STATUS = {
    ready: { label: "Siap", cls: "text-bg-success", icon: "check_circle" },
    check_cost: { label: "Cek HPP", cls: "text-bg-warning", icon: "warning" },
    pending_sourcing: { label: "Menunggu Sourcing", cls: "text-bg-secondary", icon: "schedule" },
    below_floor_pending_approval: { label: "Perlu Persetujuan", cls: "text-bg-danger", icon: "block" },
    approved_override: { label: "Override Disetujui", cls: "text-bg-info", icon: "check" },
    config_error: { label: "Periksa Aturan Harga", cls: "text-bg-danger", icon: "error" },
};
export const SOURCES = { catalog: "Katalog", recommended: "Rekomendasi", list: "Daftar", floor: "Lantai", manual: "Manual", approved: "Harga Disetujui" };
export const CONFIDENCE = {
    high: { label: "Yakin", cls: "text-bg-success" },
    medium: { label: "Cukup yakin", cls: "text-bg-warning" },
    low: { label: "Perlu dicek", cls: "text-bg-danger" },
};

/** Masukan perhitungan dari baris (belum tentu tersimpan) dan inquiry induknya. */
export function pricingPayload(record) {
    const line = record.evalContext;
    const parent = line.parent || {};
    const payload = {
        line_id: record.resId || false,
        product_tmpl_id: line.product_tmpl_id || false,
        qty: line.qty || 0,
        uom_id: line.uom_id || false,
        addon_ids: [...(line.pricing_addon_ids || [])],
        selected_price: line.selected_unit_price || 0,
        price_source: line.price_source || false,
    };
    if ("payment_term_id" in parent) {
        Object.assign(payload, {
            inquiry_id: record.model.root.resId || false,
            partner_id: parent.partner_id || false,
            payment_term_id: parent.payment_term_id || false,
            priority: parent.priority || "0",
        });
    }
    return payload;
}

/** Menggabungkan permintaan pratinjau dari semua baris dalam 300 ms menjadi satu panggilan server. */
export const pricingPreviewService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        let queue = [];
        let timer = null;
        async function flush() {
            const jobs = queue;
            queue = [];
            try {
                const results = await orm.silent.call("pi.pricing.service", "preview", [jobs.map((j) => j.payload)]);
                jobs.forEach((job, i) => job.resolve(results[i]));
            } catch (error) {
                jobs.forEach((job) => job.reject(error));
            }
        }
        return {
            preview(payload) {
                clearTimeout(timer);
                timer = setTimeout(flush, DEBOUNCE);
                return new Promise((resolve, reject) => queue.push({ payload, resolve, reject }));
            },
            async access() {
                const [sales, cost] = await Promise.all([
                    user.hasGroup("clickerp_pi_core.group_pi_sales"),
                    user.hasGroup("clickerp_pi_core.group_pi_cost"),
                ]);
                return { sales, cost };
            },
        };
    },
};
registry.category("services").add("clickerp_pricing_preview", pricingPreviewService);
