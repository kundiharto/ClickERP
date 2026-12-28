import { expect, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, defineModels, makeServerError, models, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { MySpace } from "@clickerp_hcm/my_space/my_space";

class Space extends models.Model {
    _name = "hcm.my.space";
}
defineMailModels();
defineModels([Space]);

const take = (id) => ({ label: "Saya Ambil", method: "take_shift", args: [id], primary: true });
const card = (rows) => ({
    employee: { id: 1, name: "Karyawan Uji", place: "", manager: "", image: "" }, message: false,
    sections: [{ key: "shift", title: "Jadwal Saya", icon: "calendar_today", status: "available", note: false, facts: [], buttons: [], rows }],
});

test("tombol di baris memanggil tindakannya untuk baris itu saja", async () => {
    onRpc("hcm.my.space", "get_data", () => card([{ name: "Kamis", badge: "terbuka", buttons: [take(7)] }, { name: "Jumat", badge: "terbuka", buttons: [take(8)] }, { name: "Sabtu" }]));
    onRpc("hcm.my.space", "take_shift", ({ args }) => {
        expect.step(args);
        return card([{ name: "Jumat" }]);
    });
    await mountWithCleanup(MySpace, { props: { action: {}, actionId: 1 } });
    expect("[data-section=shift] button").toHaveCount(2);
    await contains("[data-section=shift] button:last").click();
    expect.verifySteps([[8]]);
    expect("[data-section=shift] button").toHaveCount(0);
});

test("yang sudah diambil orang lain: alasannya terbaca dan daftarnya terbaru", async () => {
    let taken = false;
    onRpc("hcm.my.space", "get_data", () => card(taken ? [] : [{ name: "Kamis", buttons: [take(7)] }]));
    onRpc("hcm.my.space", "take_shift", () => {
        taken = true;
        throw makeServerError({ type: "UserError", message: "Shift ini tidak lagi tersedia bagi Anda." });
    });
    await mountWithCleanup(MySpace, { props: { action: {}, actionId: 1 } });
    await contains("[data-section=shift] button").click();
    await animationFrame();
    expect(".alert-warning").toHaveText(/tidak lagi tersedia/);
    expect("[data-section=shift] button").toHaveCount(0);
});
