import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, defineModels, fields, models, mountView, onRpc } from "@web/../tests/web_test_helpers";

class Pelanggan extends models.Model {
    _name = "pelanggan";

    name = fields.Char();
    _records = [
        { id: 1, name: "CV Tetangga" },
        { id: 2, name: "PT Lama" },
    ];
}
class Permintaan extends models.Model {
    _name = "permintaan";

    partner_id = fields.Many2one({ string: "Pelanggan", relation: "pelanggan" });
    customer_name = fields.Char({ string: "Nama Pelanggan Baru" });
    phone = fields.Char({ string: "Telepon" });
    _records = [{ id: 1 }, { id: 2, partner_id: 2 }];
}
defineMailModels();
defineModels([Pelanggan, Permintaan]);

const pelanggan = (confidence) => ({ value: 1, source: "lookup", confidence, display: "CV Tetangga" });
const namaBaru = { value: "PT Contoh Latihan", source: "rule", confidence: "medium", alternative: "partner_id" };
const PARTNER = "tr[data-field=partner_id] input";
const NAMA = "tr[data-field=customer_name] input";

/** Buka formulir lalu baca teks; `hasil` adalah isian yang dikembalikan server. */
async function baca(hasil, resId = 1) {
    onRpc("clickerp.smartfill.service", "capabilities", () => ({ ai_enabled: false, profiles: [] }));
    onRpc("clickerp.smartfill.service", "parse_text", () => ({ fields: hasil, rows: [], warnings: [], summary: { rows: 0, low: 0 } }));
    await mountView({
        type: "form",
        resModel: "permintaan",
        resId,
        arch: `<form><widget name="clickerp_paste_zone" profile="uji"/><field name="partner_id"/><field name="customer_name"/><field name="phone"/></form>`,
    });
    await contains(".o_zf_text").edit("pesan pelanggan");
    await contains(".o_zf_read").click();
    await animationFrame();
}

test("pelanggan yang baru dugaan tidak tercentang, nama barunya tercentang", async () => {
    onRpc("permintaan", "smartfill_apply", () => ({ created: 0 }));
    onRpc("permintaan", "web_save", ({ args }) => {
        expect.step(args[1]);
    });
    await baca({ partner_id: pelanggan("low"), customer_name: namaBaru, phone: { value: "+62811", source: "rule", confidence: "low" } });
    expect(PARTNER).not.toBeChecked();
    expect("tr[data-field=partner_id]").toHaveText(/Baru dugaan/);
    expect(NAMA).toBeChecked();
    expect("tr[data-field=phone] input").toBeChecked();

    await contains(".o_zf_apply").click();
    expect.verifySteps([{ customer_name: "PT Contoh Latihan", phone: "+62811" }]);
});

test("pelanggan yang cocok tetap tercentang", async () => {
    await baca({ partner_id: pelanggan("medium") });
    expect(PARTNER).toBeChecked();
    expect("tr[data-field=partner_id]").not.toHaveText(/Baru dugaan/);
});

test("mencentang salah satu melepas yang lain", async () => {
    await baca({ partner_id: pelanggan("low"), customer_name: namaBaru });
    await contains(PARTNER).click();
    expect(PARTNER).toBeChecked();
    expect(NAMA).not.toBeChecked();

    await contains(NAMA).click();
    expect(PARTNER).not.toBeChecked();
    expect(NAMA).toBeChecked();
});

test("nama baru tidak ditawarkan bila pelanggannya sudah dipilih", async () => {
    await baca({ partner_id: pelanggan("low"), customer_name: namaBaru }, 2);
    expect(queryAllTexts(".o_zf_table tbody tr td:nth-child(2)")).toEqual(["Pelanggan"]);
    expect(".o_zf_cb_overwrite").not.toBeChecked();
});
