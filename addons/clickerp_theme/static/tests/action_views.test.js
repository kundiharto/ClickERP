import { expect, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-mock";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, fields, getService, models, mountWithCleanup } from "@web/../tests/web_test_helpers";
import { WebClient } from "@web/webclient/webclient";

class Aset extends models.Model {
    _name = "aset";

    name = fields.Char();

    _records = [{ id: 1, name: "Foto depan" }];
    _views = {
        list: `<list><field name="name"/></list>`,
        form: `<form><field name="name"/></form>`,
        "form,77": `<form><div class="o_khusus"/><field name="name"/></form>`,
        search: `<search/>`,
    };
}

defineMailModels();
defineModels([Aset]);

/** Aksi seperti yang dikirim layanan server ke layar khusus: hanya view_mode, tanpa views. */
async function buka(aksi) {
    await mountWithCleanup(WebClient);
    await getService("action").doAction({ type: "ir.actions.act_window", name: "Aset", res_model: "aset", ...aksi });
    await animationFrame();
}

test("aksi server tanpa daftar tampilan terbuka menurut view_mode", async () => {
    const aksi = { view_mode: "list,form", domain: [["id", "=", 1]] };
    await buka(aksi);
    expect(".o_list_view .o_data_row").toHaveCount(1);
    expect(Object.keys(aksi)).toEqual(["view_mode", "domain"]);
});

test("view_id dipakai untuk satu mode", async () => {
    await buka({ view_mode: "form", view_id: [77, "aset khusus"], res_id: 1 });
    expect(".o_form_view .o_khusus").toHaveCount(1);
});

test("tanpa view_mode, rekaman tertentu terbuka sebagai formulir", async () => {
    await buka({ res_id: 1 });
    expect(".o_form_view").toHaveCount(1);
});

test("daftar tampilan yang sudah ada tidak diubah", async () => {
    await buka({ view_mode: "list,form", views: [[false, "form"]], res_id: 1 });
    expect(".o_form_view").toHaveCount(1);
    expect(".o_list_view").toHaveCount(0);
});
