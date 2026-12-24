import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import {
    clickSave,
    contains,
    defineModels,
    fields,
    mockOffline,
    mockService,
    models,
    mountView,
    onRpc,
} from "@web/../tests/web_test_helpers";

class Pesanan extends models.Model {
    _name = "pesanan";

    name = fields.Char({ required: true });
    mirip = fields.Json({ string: "Data Serupa" });

    _records = [
        { id: 1, name: "Bersih", mirip: false },
        {
            id: 2,
            name: "Mirip",
            mirip: {
                model: "pesanan",
                hold: false,
                hint: "",
                items: [
                    { id: 1, name: "S0001", info: "nomor PO sama" },
                    { id: false, name: "Data yang tidak bisa Anda buka", info: "dipegang Budi" },
                ],
            },
        },
        {
            id: 3,
            name: "Sama",
            mirip: { model: "pesanan", hold: true, hint: "Tidak bisa disimpan.", items: [{ id: 1, name: "S0001", info: "" }] },
        },
    ];
}

defineMailModels();
defineModels([Pesanan]);

const bukaForm = (resId) =>
    mountView({
        type: "form",
        resModel: "pesanan",
        resId,
        arch: `<form><field name="mirip" widget="clickerp_duplicates" nolabel="1"/><field name="name"/></form>`,
    });

test("tanpa data serupa tidak ada peringatan", async () => {
    await bukaForm(1);
    expect(".o_clickerp_duplicates").toHaveCount(0);
});

test("peringatan menyebut data yang sudah ada dan membukanya tanpa meninggalkan formulir", async () => {
    mockService("action", {
        doAction(action) {
            expect.step([action.res_model, action.res_id, action.target]);
        },
    });
    await bukaForm(2);
    expect(".o_clickerp_duplicates").toHaveClass("alert-warning");
    expect(queryAllTexts(".o_clickerp_duplicates li")).toEqual([
        "S0001 · nomor PO sama",
        "Data yang tidak bisa Anda buka · dipegang Budi",
    ]);
    expect(".o_clickerp_duplicates a").toHaveCount(1);
    await contains(".o_clickerp_duplicates a").click();
    expect.verifySteps([["pesanan", 1, "new"]]);
});

test("nomor yang pasti sama tampil sebagai larangan beserta jalan keluarnya", async () => {
    await bukaForm(3);
    expect(".o_clickerp_duplicates").toHaveClass("alert-danger");
    expect(".o_clickerp_duplicates").toHaveText(/Tidak bisa disimpan\./);
});

test("data baru membawa kunci simpan, data lama tidak", async () => {
    const kunci = [];
    onRpc("pesanan", "web_save", ({ kwargs }) => {
        kunci.push(kwargs.context.clickerp_save_key);
    });
    await bukaForm();
    await contains(".o_field_widget[name=name] input").edit("Baru");
    await clickSave();
    await contains(".o_field_widget[name=name] input").edit("Diubah");
    await clickSave();
    expect(kunci).toHaveLength(2);
    expect(kunci[0]).toMatch(/^[0-9a-f]{16}$/);
    expect(kunci[1]).toBe(undefined);
});

test("simpan ulang setelah gagal memakai kunci yang sama", async () => {
    expect.errors(1);
    const kunci = [];
    onRpc("pesanan", "web_save", ({ kwargs }) => {
        kunci.push(kwargs.context.clickerp_save_key);
        if (kunci.length === 1) {
            throw new Error("gagal");
        }
    });
    await bukaForm();
    await contains(".o_field_widget[name=name] input").edit("Baru");
    await clickSave();
    await animationFrame();
    expect.verifyErrors(["gagal"]);
    await contains(".modal .btn-close, .modal .o_form_button_cancel").click();
    await clickSave();
    expect(kunci).toHaveLength(2);
    expect(kunci[0]).toMatch(/^[0-9a-f]{16}$/);
    expect(kunci[1]).toBe(kunci[0]);
});

test("antrean luring memakai kunci yang sama dengan simpan pertama", async () => {
    const setOffline = mockOffline();
    const kunci = [];
    let putus = true;
    onRpc("/*", async (request) => {
        const route = new URL(request.url).pathname;
        if (/pesanan\/web_save(_offline)?$/.test(route)) {
            const { params } = await request.json();
            expect.step(params.method);
            kunci.push(params.kwargs.context.clickerp_save_key);
        }
        if (putus && route.endsWith("web_save")) {
            return new Response("", { status: 502 });
        }
    });
    await bukaForm();
    await contains(".o_field_widget[name=name] input").edit("Baru");
    await clickSave();
    await expect.waitForSteps(["web_save"]);
    putus = false;
    await setOffline(true);
    await setOffline(false);
    await expect.waitForSteps(["web_save_offline"]);
    expect(kunci[0]).toMatch(/^[0-9a-f]{16}$/);
    expect(kunci[1]).toBe(kunci[0]);
});
