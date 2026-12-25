import { expect, test } from "@odoo/hoot";
import { advanceTime, animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import {
    MockServer,
    clickSave,
    contains,
    defineModels,
    fields,
    mockService,
    models,
    mountView,
    onRpc,
    pagerNext,
} from "@web/../tests/web_test_helpers";

class Usulan extends models.Model {
    _name = "usulan";

    name = fields.Char();
    state = fields.Selection({
        default: "pending",
        selection: [
            ["pending", "Menunggu"],
            ["done", "Terlaksana"],
        ],
    });

    _records = [
        { id: 1, name: "Pertama", state: "pending" },
        { id: 2, name: "Kedua", state: "done" },
    ];
}

defineMailModels();
defineModels([Usulan]);

const JUDUL = { pending: "Menunggu keputusan Anda", done: "Sudah dijalankan" };

/** Buka form usulan; setiap permintaan panduan ke server dicatat sebagai langkah. */
async function bukaForm(resId = 1) {
    localStorage.removeItem("clickerp_guide.off");
    const panduan = (code, title) => [
        { code, title, level: "action", body: "", steps: [], buttons: ["action_approve"], fields: [], hints: {}, ai_prompt: "" },
    ];
    onRpc("clickerp.guide.service", "for_record", ({ args: [, id] }) => {
        const [{ state }] = MockServer.env["usulan"].browse(id);
        expect.step(`panduan ${id} ${state}`);
        return panduan(state, JUDUL[state]);
    });
    onRpc("clickerp.guide.service", "for_new", () => {
        expect.step("panduan baru");
        return panduan("baru", "Rekaman baru");
    });
    await mountView({
        type: "form",
        resModel: "usulan",
        resId,
        resIds: resId ? [1, 2] : [],
        arch: `<form>
            <header><button name="action_approve" type="object" string="Setujui" invisible="state != 'pending'"/></header>
            <field name="name"/><field name="state"/>
        </form>`,
    });
    await tunggu();
}

/** Lewati jeda permintaan panduan dan jeda penyorotan; cukup lama agar panggilan berulang ikut ketahuan. */
async function tunggu() {
    for (let i = 0; i < 5; i++) {
        await advanceTime(500);
        await animationFrame();
    }
}
const judul = () => queryAllTexts(".o_clickerp_card_title");

test("banner berganti setelah tombol objek mengubah status", async () => {
    mockService("action", {
        async doActionButton(params) {
            MockServer.env["usulan"].write([1], { state: "done" });
            await params.onClose();
        },
    });
    await bukaForm();
    expect(judul()).toEqual([JUDUL.pending]);
    expect("button[name=action_approve]").toHaveClass("o_clickerp_pulse");
    expect.verifySteps(["panduan 1 pending"]);

    await contains("button[name=action_approve]").click();
    await tunggu();
    expect(judul()).toEqual([JUDUL.done]);
    expect.verifySteps(["panduan 1 done"]);
});

test("banner berganti saat pindah rekaman", async () => {
    await bukaForm();
    expect.verifySteps(["panduan 1 pending"]);
    await pagerNext();
    await tunggu();
    expect(judul()).toEqual([JUDUL.done]);
    expect.verifySteps(["panduan 2 done"]);
});

test("mengetik tidak meminta panduan; menyimpan meminta sekali", async () => {
    await bukaForm();
    expect.verifySteps(["panduan 1 pending"]);
    await contains(".o_field_widget[name=name] input").edit("Diubah");
    await tunggu();
    expect.verifySteps([]);
    await clickSave();
    await tunggu();
    expect.verifySteps(["panduan 1 pending"]);
});

test("simpan pertama mengganti panduan rekaman baru", async () => {
    await bukaForm(false);
    expect(judul()).toEqual(["Rekaman baru"]);
    expect.verifySteps(["panduan baru"]);
    await contains(".o_field_widget[name=name] input").edit("Ketiga");
    await clickSave();
    await tunggu();
    expect(judul()).toEqual([JUDUL.pending]);
    expect.verifySteps(["panduan 3 pending"]);
});

test("yang hanya melihat membaca siapa yang mengerjakan, tanpa tombol disorot", async () => {
    localStorage.removeItem("clickerp_guide.off");
    onRpc("clickerp.guide.service", "for_record", ({ args }) => {
        expect(args.length).toBe(3);   // formulir yang dibuka ikut dikirim
        return [{ code: "baca", title: "Masih draf", level: "info", body: "Belum berlaku.", steps: [], buttons: [], fields: [], hints: {}, ai_prompt: "", waiting: "Dikerjakan oleh Akuntan.", reader: true }];
    });
    await mountView({
        type: "form",
        resModel: "usulan",
        resId: 1,
        arch: `<form><header><button name="action_approve" type="object" string="Setujui"/></header><field name="name"/></form>`,
    });
    await tunggu();
    expect(".o_clickerp_card_waiting").toHaveText("Dikerjakan oleh Akuntan.");
    expect(".o_clickerp_card_label").toHaveText(/info/i);
    expect(".o_clickerp_card_steps").toHaveCount(0);
    expect("button[name=action_approve]").not.toHaveClass("o_clickerp_pulse");
});
