import { contains, click, defineMailModels, openFormView, patchUiSize, SIZES, start, startServer } from "@mail/../tests/mail_test_helpers";
import { expect, test } from "@odoo/hoot";
import { browser } from "@web/core/browser/browser";
import { defineModels, models } from "@web/../tests/web_test_helpers";

class Insight extends models.Model {
    _name = "clickerp.insight";
}
defineMailModels();
defineModels([Insight]);

async function openPartner(size) {
    await patchUiSize({ size });
    const pyEnv = await startServer();
    const id = pyEnv["res.partner"].create({ name: "Pelanggan Uji" });
    for (const [body, message_type] of [["Mohon dikirim besok", "comment"], ["Status berubah", "notification"]]) {
        pyEnv["mail.message"].create({ body, message_type, model: "res.partner", res_id: id });
    }
    await start();
    await openFormView("res.partner", id);
}

test.tags("desktop");
test("kotak pesan di samping terlipat, dibuka dengan satu klik, dan pilihannya diingat", async () => {
    await openPartner(SIZES.XXL);
    await contains(".o-aside .clickerp_rail_messages:text('1')"); // catatan sistem tidak dihitung
    await contains(".o-mail-Chatter-sendMessage:visible", { count: 0 });
    await click(".clickerp_chatter_rail");
    await contains(".o-mail-Chatter-sendMessage:visible");
    expect(JSON.parse(browser.localStorage.getItem("clickerp.chatter.open"))).toEqual({ "res.partner": true });
    await click(".clickerp_chatter_hide");
    await contains(".clickerp_chatter_rail");
    expect(JSON.parse(browser.localStorage.getItem("clickerp.chatter.open"))).toEqual({ "res.partner": false });
});

test.tags("desktop");
test("kotak pesan di bawah formulir tidak dilipat", async () => {
    await openPartner(SIZES.LG);
    await contains(".o-mail-Form-chatter:not(.o-aside) .o-mail-Chatter-sendMessage:visible");
    await contains(".clickerp_chatter_rail", { count: 0 });
    await contains(".clickerp_chatter_hide", { count: 0 });
});
