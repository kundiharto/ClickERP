import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, defineModels, getService, models, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { WebClient } from "@web/webclient/webclient";

class Insight extends models.Model {
    _name = "clickerp.insight";
}
defineMailModels();
defineModels([Insight]);
const ROW = { id: "p1", name: "Toko Sinar", phone: "+6281234567890", inbox: "WA Rina", preview: "Halo", at: "27 Des 10:00", unread: 1, inquiry: false };
const MESSAGES = [
    { id: "m1", text: "Anemometer 2 unit", mine: false, at: "10:00", files: 0 },
    { id: "m2", text: "Baik, saya cek", mine: true, at: "10:01", files: 0 },
];

async function show() {
    onRpc("clickerp.dashboard", "get_layout", () => new Promise(() => {}));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], count: 0, counts: {} }));
    await mountWithCleanup(WebClient);
    await getService("action").doAction({ type: "ir.actions.client", tag: "clickerp_inquiry_chat", target: "new" });
    await animationFrame();
}

async function open() {
    onRpc("clickerp.inquiry.chat", "conversations", () => [ROW, { ...ROW, id: "p2", name: "Ibu Laras", phone: "+62812999" }]);
    onRpc("clickerp.inquiry.chat", "messages", () => ({ conversation: ROW, messages: MESSAGES }));
    onRpc("clickerp.inquiry.chat", "preview", ({ args }) => {
        expect.step(args[0]);
        return [{ name: "Anemometer", qty: 2, uom: "unit", low: false }];
    });
    await show();
}

test.tags("desktop");
test("cari, pilih pesan, lalu peringatan percakapan yang sama", async () => {
    onRpc("clickerp.inquiry.chat", "create_inquiry", ({ args }) => {
        expect.step(args);
        return { exists: { id: 7, name: "INQ/7", owner: "Rina", mine: true } };
    });
    await open();
    expect(".o_chat_row").toHaveCount(2);
    await contains(".o_chat_search").edit("0812345", { confirm: false });
    await animationFrame();
    expect(".o_chat_row").toHaveCount(1);
    await contains(".o_chat_row").click();
    expect(".o_chat_message input").toHaveCount(1);
    expect(".o_chat_create").not.toBeEnabled();
    await contains(".o_chat_message input").click();
    await animationFrame();
    expect(queryAllTexts(".o_chat_lines td")).toEqual(["Anemometer", "2 unit"]);
    await contains(".o_chat_create").click();
    await animationFrame();
    expect(".alert-warning").toHaveText(/INQ\/7/);
    expect(".o_chat_existing").toHaveCount(1);
    await contains(".o_chat_again").click();
    expect.verifySteps([["Anemometer 2 unit"], ["p1", ["m1"], false], ["p1", ["m1"], true]]);
});

test.tags("desktop");
test("galat OmniCRM tampil di jendela", async () => {
    onRpc("clickerp.inquiry.chat", "conversations", () => {
        throw new Error("mati");
    });
    await show();
    expect(".o_inquiry_chat .alert-warning").toHaveCount(1);
});
