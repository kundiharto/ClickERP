import { expect, test } from "@odoo/hoot";
import { click } from "@odoo/hoot-dom";
import { animationFrame } from "@odoo/hoot-mock";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, fields, models, mountView, onRpc } from "@web/../tests/web_test_helpers";

class Kontak extends models.Model {
    _name = "kontak";

    street = fields.Char();
    city = fields.Char();
    zip = fields.Char();
    street2 = fields.Char();
    country_id = fields.Many2one({ relation: "res.country" });
    state_id = fields.Many2one({ relation: "res.country" });
    city_id = fields.Many2one({ relation: "res.country" });
    clickerp_district_id = fields.Many2one({ relation: "res.country" });
    clickerp_subdistrict_id = fields.Many2one({ relation: "res.country" });
    clickerp_rt = fields.Char();
    clickerp_rw = fields.Char();
    clickerp_address_status = fields.Selection({ selection: [["verified", "Terverifikasi"], ["needs_review", "Perlu ditinjau"]] });
    clickerp_address_raw = fields.Text();
    _records = [{ id: 1, street: "Jl. Uji No. 1", city: "" }];
}
defineMailModels();
defineModels([Kontak]);

async function bukaKota(hits) {
    onRpc("res.country", "search_read", () => [{ id: 1, name: "Indonesia", code: "ID" }]);
    onRpc("/clickerp/address/config", () => ({ country: null, global: { external_parser: false } }));
    onRpc("/clickerp/address/validate", () => ({ ok: true, complete: false, errors: [], warnings: [], duplicates: [], formatted: "" }));
    onRpc("/clickerp/address/lookup", () => hits);
    await mountView({
        type: "form", resModel: "kontak", resId: 1,
        arch: `<form><field name="city" invisible="1"/><field name="street" widget="clickerp_address_input"/></form>`,
    });
    const isian = [...document.querySelectorAll(".o_field_widget .position-relative")].find((x) => x.textContent.includes("Kota")).querySelector("input");
    await click(isian);
    await animationFrame();
}

test("daftar kota yang belum dimuat disebutkan, bukan dibiarkan kosong", async () => {
    await bukaKota([]);
    expect(".o_clickerp_addr_unloaded").toHaveCount(1);
});

test("daftar kota yang sudah ada tampil biasa", async () => {
    await bukaKota([{ id: 7, name: "Kota Malang", display_name: "Kota Malang", matched_by: "list" }]);
    expect(".o_clickerp_addr_unloaded").toHaveCount(0);
    expect(".o_clickerp_addr_dropdown li:first").toHaveText("Kota Malang");
});
