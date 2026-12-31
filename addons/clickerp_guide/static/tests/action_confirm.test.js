import { expect, test } from "@odoo/hoot";
import { animationFrame, press, queryAllTexts, queryFirst } from "@odoo/hoot-dom";
import { askAction } from "@clickerp_guide/action_confirm";
import { WebClient } from "@web/webclient/webclient";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, defineModels, getMockEnv, mountWithCleanup, fields, models, mountView, onRpc, toggleActionMenu, toggleMenuItem } from "@web/../tests/web_test_helpers";

class Pesanan extends models.Model {
    _name = "pesanan";
    name = fields.Char();
    active = fields.Boolean({ default: true });
    _records = [
        { id: 1, name: "SO001" },
        { id: 2, name: "SO002" },
        { id: 3, name: "SO003" },
    ];
}
defineMailModels();
defineModels([Pesanan]);

const BRIEF = {
    known: true, name: "konfirmasi", risk: "high", purpose: "Mengonfirmasi pesanan ini.", effects: ["Gudang diberi tahu."], facts: ["2 barang."], undo: "Klik “Batalkan”.",
    check: "Harganya.", confirm: "Ya, Konfirmasi Pesanan", records: { count: 1, names: ["SO001"], more: 0 }, mutable: true, acknowledge: false, skip: false, dirty: false,
};
const FORM = `<form><header><button name="konfirmasi" type="object" string="Konfirmasi" confirm="Cadangan" confirm-label="Ya, Konfirmasi Pesanan"/><button name="lihat" type="object" string="Lihat"/></header><field name="name"/></form>`;

/** Jawaban server untuk dialognya; setiap tindakan yang benar-benar dijalankan dicatat. */
function server(brief) {
    onRpc("clickerp.guide.service", "action_brief", ({ args }) => {
        expect.step(["tanya", args[1], args[3]]);
        return brief && { ...BRIEF, ...brief };
    });
    onRpc("clickerp.guide.service", "mute_action", ({ args }) => {
        expect.step(["matikan", ...args]);
        return true;
    });
    for (const method of ["konfirmasi", "lihat"]) {
        onRpc("pesanan", method, ({ args }) => {
            expect.step([method, args[0]]);
            return false;
        });
    }
}
const buka = () => mountView({ type: "form", resModel: "pesanan", resId: 1, arch: FORM });

test("dialog menyebut dokumen, akibat, dan cara mengoreksinya, lalu berjalan sekali", async () => {
    server({});
    await buka();
    await contains("button[name=konfirmasi]").click();
    expect(".modal-title").toHaveText("Konfirmasi");
    const isi = queryFirst(".o_clickerp_confirm").textContent;
    for (const teks of ["SO001", "Mengonfirmasi pesanan ini.", "Gudang diberi tahu.", "2 barang.", "Klik “Batalkan”.", "Harganya."]) {
        expect(isi).toInclude(teks);
    }
    expect(queryAllTexts(".modal-footer button")).toEqual(["Ya, Konfirmasi Pesanan", "Batal"]);
    expect(".modal-footer .btn-primary").toBeFocused();
    await press("Enter");
    await animationFrame();
    await animationFrame();
    expect(".modal").toHaveCount(0);
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["konfirmasi", [1]]]);
});

test("tombol yang hanya melihat tidak ditanyakan", async () => {
    server({});
    await buka();
    await contains("button[name=lihat]").click();
    expect(".modal").toHaveCount(0);
    expect.verifySteps([["lihat", [1]]]);
});

test("klik ganda tidak menjalankan dua kali", async () => {
    server({});
    const jawab = Promise.withResolvers();
    onRpc("pesanan", "konfirmasi", async ({ args }) => {
        expect.step(["konfirmasi", args[0]]);
        await jawab.promise;
        return false;
    });
    await buka();
    const tombol = queryFirst("button[name=konfirmasi]");
    tombol.click();
    tombol.click();
    await animationFrame();
    await animationFrame();
    expect(".modal").toHaveCount(1);
    const ya = queryFirst(".modal-footer .btn-primary");
    ya.click();
    ya.click();
    await animationFrame();
    expect(".modal-footer .btn-primary").toHaveProperty("disabled", true);
    jawab.resolve();
    await animationFrame();
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["konfirmasi", [1]]]);
});

test("Batal dan Esc tidak menjalankan apa pun", async () => {
    server({});
    await buka();
    await contains("button[name=konfirmasi]").click();
    await contains(".modal-footer button:contains(Batal)").click();
    await contains("button[name=konfirmasi]").click();
    await press("escape");
    await animationFrame();
    expect(".modal").toHaveCount(0);
    expect("button[name=konfirmasi]").toBeEnabled();
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["tanya", "konfirmasi", [1]]]);
});

test("yang tidak bisa dibatalkan: Enter jatuh di Batal, dan banyak data perlu dicentang", async () => {
    server({ risk: "critical", acknowledge: true, mutable: false, records: { count: 3, names: ["SO001", "SO002"], more: 1 } });
    await buka();
    await contains("button[name=konfirmasi]").click();
    expect(".modal-footer button:contains(Batal)").toBeFocused();
    expect(queryFirst(".o_clickerp_confirm_records").textContent.trim()).toBe("3 data dipilih: SO001, SO002, dan 1 lainnya");
    expect(".modal-footer .btn-danger").not.toBeEnabled();
    expect("label:contains(Jangan tanya lagi)").toHaveCount(0);
    await contains(".o_clickerp_confirm_choice input").click();
    expect(".modal-footer .btn-danger").toBeEnabled();
    await contains(".modal-footer .btn-danger").click();
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["konfirmasi", [1]]]);
});

test("yang sudah dimatikan pengguna langsung berjalan, dan mematikannya dicatat server", async () => {
    server({ skip: true });
    await buka();
    await contains("button[name=konfirmasi]").click();
    expect(".modal").toHaveCount(0);
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["konfirmasi", [1]]]);
});

test("pilihan jangan tanya lagi dikirim bersama tindakannya", async () => {
    server({});
    await buka();
    await contains("button[name=konfirmasi]").click();
    await contains("label:contains(Jangan tanya lagi) input").click();
    await contains(".modal-footer .btn-primary").click();
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["matikan", "pesanan", "konfirmasi"], ["konfirmasi", [1]]]);
});

test("server tidak menjawab: konfirmasi yang tertulis di tampilan tetap muncul", async () => {
    server(null);
    await buka();
    await contains("button[name=konfirmasi]").click();
    expect(queryFirst(".o_clickerp_confirm").textContent).toInclude("Cadangan");
    await contains(".modal-footer .btn-primary").click();
    expect.verifySteps([["tanya", "konfirmasi", [1]], ["konfirmasi", [1]]]);
});

test("hapus dari daftar menyebut jumlah yang dipilih", async () => {
    server({ name: "unlink", risk: "critical", mutable: false, acknowledge: true, confirm: "Ya, Hapus 2 Data", records: { count: 2, names: ["SO001", "SO002"], more: 0 } });
    onRpc("pesanan", "unlink", ({ args }) => {
        expect.step(["unlink", args[0]]);
    });
    onRpc("pesanan", "web_unlink", ({ args }) => {
        expect.step(["unlink", args[0]]);
        return true;
    });
    await mountView({ type: "list", resModel: "pesanan", arch: `<list><field name="name"/></list>`, loadActionMenus: true, actionMenus: {} });
    await contains(".o_data_row:eq(0) .o_list_record_selector input").click();
    await contains(".o_data_row:eq(1) .o_list_record_selector input").click();
    await toggleActionMenu();
    await toggleMenuItem("Delete");
    await animationFrame();
    await contains(".o_clickerp_confirm_choice input").click();
    await contains(".modal-footer .btn-danger").click();
    expect.verifySteps([["tanya", "unlink", [1, 2]], ["unlink", [1, 2]]]);
});

test("komponen layar: tidak ditanyakan bila tidak perlu, dan tetap ditanyakan bila server tidak menjawab", async () => {
    let jawaban = { ...BRIEF, skip: true };
    onRpc("clickerp.guide.service", "action_brief", () => {
        if (!jawaban) {
            throw new Error("server mati");
        }
        return jawaban;
    });
    await mountWithCleanup(WebClient);
    const env = getMockEnv();
    const layanan = { orm: env.services.orm, dialog: env.services.dialog };
    const jalan = () => expect.step("jalan");
    const tanya = (lain = {}) => askAction(layanan, { model: "pesanan", name: "konfirmasi", ids: [1], label: "Tutup", ...lain }, jalan);
    await tanya();
    expect.verifySteps(["jalan"]);
    jawaban = null;
    await tanya();
    expect.verifySteps(["jalan"]);
    const plain = { purpose: "Membuang hitungan.", confirm: "Ya, Buang Hitungan" };
    for (const lain of [{ plain }, { plain, name: undefined }]) {
        const selesai = tanya(lain);
        await animationFrame();
        await animationFrame();
        expect(".o_clickerp_confirm").toHaveCount(1);
        expect(queryAllTexts(".modal-footer button")).toEqual(["Ya, Buang Hitungan", "Batal"]);
        expect.verifySteps([]);
        await contains(".modal-footer .btn-primary").click();
        await selesai;
        expect.verifySteps(["jalan"]);
    }
});
