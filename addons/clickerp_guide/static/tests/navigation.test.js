import { expect, test } from "@odoo/hoot";
import { animationFrame, click, queryAllTexts } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { assignDialogTestEnv, contains, defineModels, fields, getService, mockService, models, mountView, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { WarningDialog } from "@web/core/errors/error_dialogs";
import { GuideWarningDialog, isGuideTarget, openGuideTarget } from "@clickerp_guide/navigation";

class Kotak extends models.Model {
    _name = "kotak";
    name = fields.Char();
    _records = [{ id: 1, name: "Satu" }];
}
defineMailModels();
defineModels([Kotak]);

const LINK = { label: "Buka Jurnal", xmlid: "account.action_jurnal", context: { search_default_x: 1 }, who: "" };
const galat = (message, extra = {}) => (assignDialogTestEnv(), { data: { arguments: [message], context: extra }, message, exceptionName: "odoo.exceptions.UserError", close: () => expect.step("tutup") });

test("hanya aksi yang terdaftar yang bisa menjadi tujuan", async () => {
    for (const action of [12, "a.b_c", { type: "ir.actions.act_window" }]) {
        expect(isGuideTarget(action)).toBe(true);
    }
    for (const action of ["https://jahat.example.com", "//jahat.example.com", "javascript:alert(1)", "/web", "", null, undefined, { type: "ir.actions.act_url", url: "https://jahat.example.com" }]) {
        expect(isGuideTarget(action)).toBe(false);
    }
    const buka = await openGuideTarget({ doAction: () => expect.step("terbuka") }, "https://jahat.example.com");
    expect(buka).toBe(false);
    expect.verifySteps([]);
});

test("galat yang menyebut jalur menu mendapat tombolnya", async () => {
    onRpc("clickerp.guide.service", "links_for", ({ args }) => {
        expect.step(args[0]);
        return [LINK];
    });
    mockService("action", { doAction: (action, options) => expect.step([action, options.additionalContext]) });
    await mountWithCleanup(WarningDialog, { props: galat("Isi di Konfigurasi ▸ Jurnal.") });
    await animationFrame();
    expect(".modal-footer button:contains(Buka Jurnal)").toHaveCount(1);
    await contains(".modal-footer button:contains(Buka Jurnal)").click();
    expect.verifySteps(["Isi di Konfigurasi ▸ Jurnal.", ["account.action_jurnal", { search_default_x: 1 }], "tutup"]);
});

test("galat biasa tidak bertanya ke server, dan yang tidak berhak membaca nama perannya", async () => {
    onRpc("clickerp.guide.service", "links_for", () => {
        expect.step("tanya");
        return [{ label: "", xmlid: "", context: {}, who: "Manajer Keuangan" }];
    });
    await mountWithCleanup(WarningDialog, { props: galat("Jumlahnya harus lebih dari nol.") });
    await animationFrame();
    expect.verifySteps([]);
    await mountWithCleanup(WarningDialog, { props: galat("Isi di Konfigurasi ▸ Jurnal.") });
    await animationFrame();
    expect.verifySteps(["tanya"]);
    expect(queryAllTexts(".modal-body").at(-1)).toMatch(/dikerjakan oleh Manajer Keuangan/);
    expect(".modal-footer .btn-primary:contains(Buka)").toHaveCount(0);
});

test("teks galat tidak pernah dijalankan sebagai HTML", async () => {
    onRpc("clickerp.guide.service", "links_for", () => [{ ...LINK, label: "<img src=x>" }]);
    await mountWithCleanup(WarningDialog, { props: galat("<img src=x> di A ▸ B") });
    await animationFrame();
    expect(".modal img").toHaveCount(0);
});

test("minta bantuan mengirim token dari server", async () => {
    onRpc("clickerp.guide.service", "request_help", ({ args }) => {
        expect.step(args[0].sign);
        return "Dikirim ke Rina.";
    });
    await mountWithCleanup(WarningDialog, { props: galat("Belum ada.", { clickerp_guide: { help: { payload: "[]", sign: "abc" } } }) });
    await click("button:contains(Minta Bantuan)");
    await animationFrame();
    expect.verifySteps(["abc", "tutup"]);
});

test("isian yang belum disimpan tidak ditinggalkan", async () => {
    mockService("action", { doAction: (action, options) => expect.step([action, options.newWindow, options.forceLeave]) });
    await mountView({ type: "form", resModel: "kotak", resId: 1, arch: `<form><field name="name"/></form>` });
    await openGuideTarget(getService("action"), 7);
    expect.verifySteps([[7, false, true]]);
    await contains(".o_field_widget[name=name] input").edit("Diubah", { confirm: false });
    await animationFrame();
    await openGuideTarget(getService("action"), 7);
    expect.verifySteps([[7, true, false]]);
});

test("galat bertombol membuka tujuannya lalu tertutup", async () => {
    mockService("action", { doAction: (action, options) => expect.step([action, options.additionalContext]) });
    const props = { ...galat("Belum ada."), exceptionName: "odoo.addons.clickerp_guide.navigation.GuideWarning" };
    props.data = { arguments: ["Belum ada.", 7, "Buka Jurnal", { default_type: "bank" }], context: {} };
    await mountWithCleanup(GuideWarningDialog, { props });
    expect(".modal-footer .btn-primary").toHaveText("Buka Jurnal");
    await contains(".modal-footer .btn-primary").click();
    expect.verifySteps([[7, { default_type: "bank" }], "tutup"]);
});

test("kalimat di formulir mendapat tombol dari jalur di sekitarnya", async () => {
    onRpc("clickerp.guide.service", "links_for", ({ args }) => {
        expect.step(args[0].trim());
        return [LINK, { label: "", xmlid: "", context: {}, who: "Administrator" }];
    });
    await mountView({ type: "form", resModel: "kotak", resId: 1, arch: `<form><div class="alert">Isi di Konfigurasi ▸ Jurnal.<widget name="clickerp_guide_links"/></div></form>` });
    await animationFrame();
    expect.verifySteps(["Isi di Konfigurasi ▸ Jurnal."]);
    expect(".alert .o_clickerp_guide_links button").toHaveText("Buka Jurnal");
});
