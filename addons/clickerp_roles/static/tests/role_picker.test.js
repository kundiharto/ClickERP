import { expect, test } from "@odoo/hoot";
import { queryAllTexts } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { MockServer, contains, defineModels, editSelectMenu, fields, models, mountView } from "@web/../tests/web_test_helpers";
import "@clickerp_roles/role_picker/role_picker";

const group = (id, name, privilege_id) => ({ id, name, privilege_id, comment: false, all_implied_by_ids: [id], all_implied_ids: [id], implied_ids: [], disjoint_ids: [] });

const HIERARCHY = {
    groups: { 11: group(11, "Staf Pembelian", 5), 12: group(12, "Staf Gudang", 5), 21: group(21, "Pemakai", 6), 22: group(22, "Pengelola", 6) },
    privileges: {
        5: { id: 5, name: "Peran", category_id: 1, description: false, placeholder: false, group_ids: [11, 12] },
        6: { id: 6, name: "Dokumen", category_id: 2, description: false, placeholder: "Tidak ada", group_ids: [21, 22] },
    },
    categories: [{ id: 2, name: "Lainnya", privilege_ids: [6] }],
    clickerp_roles: [
        { id: 11, name: "Staf Pembelian", area: "Pembelian & Gudang", allow: "Membeli.", deny: "Mengirim barang." },
        { id: 12, name: "Staf Gudang", area: "Pembelian & Gudang", allow: "Mengirim barang.", deny: "Melihat harga beli." },
    ],
};

class Grup extends models.Model {
    _name = "grup";
    name = fields.Char();
    _records = [11, 12, 21, 22].map((id) => ({ id, name: `Grup ${id}` }));
}

class Pemakai extends models.Model {
    _name = "pemakai";
    name = fields.Char();
    group_ids = fields.Many2many({ relation: "grup" });
    view_group_hierarchy = fields.Json();
    _records = [{ id: 1, name: "Orang", group_ids: [], view_group_hierarchy: HIERARCHY }];
}

defineMailModels();
defineModels([Grup, Pemakai]);

function prepare(group_ids) {
    Pemakai._records = [{ id: 1, name: "Orang", group_ids, view_group_hierarchy: HIERARCHY }];
}

const open = () =>
    mountView({
        type: "form",
        resModel: "pemakai",
        resId: 1,
        arch: `<form><sheet><field name="group_ids" widget="clickerp_role_picker"/><field name="group_ids" widget="res_user_group_ids"/></sheet></form>`,
    });

const saved = () => [...MockServer.env["pemakai"].browse(1)[0].group_ids].sort();

test("dua peran bisa dipilih bersama dan dilepas satu per satu", async () => {
    prepare([11]);
    await open();
    expect(queryAllTexts(".o_role_chosen strong")).toEqual(["Staf Pembelian"]);
    expect(".o_role_card:last").toHaveText(/Tidak: Melihat harga beli\./);
    await contains(".o_role_card:last input").click();
    expect(".o_role_chosen").toHaveCount(2);
    await contains(".o_form_button_save").click();
    expect(saved()).toEqual([11, 12]);
    await contains(".o_role_card:first input").click();
    await contains(".o_form_button_save").click();
    expect(saved()).toEqual([12]);
});

test("mengubah hak lain tidak melepas peran", async () => {
    prepare([11, 12]);
    await open();
    await editSelectMenu(".o_field_widget[name=field_6] input", { value: "Pengelola" });
    expect(".o_role_chosen").toHaveCount(2);
    await contains(".o_form_button_save").click();
    expect(saved()).toEqual([11, 12, 22]);
});

test("tanpa peran ada peringatan", async () => {
    prepare([21]);
    await open();
    expect(".o_role_picker .alert-warning").toHaveCount(1);
    await contains(".o_role_card:first input").click();
    expect(".o_role_picker .alert-warning").toHaveCount(0);
});
