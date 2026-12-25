import { expect, test } from "@odoo/hoot";
import { Component, xml } from "@odoo/owl";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { mountWithCleanup } from "@web/../tests/web_test_helpers";
import { registry } from "@web/core/registry";

defineMailModels();

class Kosong extends Component {
    static template = xml`<div/>`;
}

test("menu pengguna tidak menawarkan langganan yang tidak dipakai ClickERP", async () => {
    // modul langganan tidak ikut dimuat di uji ini, jadi butir menunya didaftarkan sendiri
    registry.category("user_menuitems").add("mysubscription_user_menu", () => ({}), { force: true });
    await mountWithCleanup(Kosong);
    expect(registry.category("user_menuitems").contains("mysubscription_user_menu")).toBe(false);
    expect(registry.category("user_menuitems").contains("log_out")).toBe(true);
});
