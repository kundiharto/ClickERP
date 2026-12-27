import { expect, test } from "@odoo/hoot";
import { animationFrame, click, edit, queryAllTexts, queryText, waitFor } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, getService, models, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { WebClient } from "@web/webclient/webclient";

const ST = "account.bank.statement.line";

class Insight extends models.Model {
    _name = "clickerp.insight";
}
class BankLine extends models.Model {
    _name = "account.bank.statement.line";
}
defineMailModels();
defineModels([Insight, BankLine]);

const baris = (id, sudah) => ({
    id, date: "2026-12-26", label: `Mutasi ${id}`, partner: "", amount: 1000, residual: 1000, is_reconciled: sudah, move_id: id,
    counterparts: sudah ? [{ id: 9, name: "INV/1", account: "1100", balance: 1000 }] : [],
});

test.tags("desktop");
test("membatalkan pencocokan membuka lagi barisnya tanpa galat", async () => {
    onRpc("clickerp.dashboard", "get_layout", () => new Promise(() => {}));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], count: 0, counts: {} }));
    onRpc(ST, "clickerp_journals", () => [{ id: 1, name: "Bank Uji", open: 0 }]);
    onRpc(ST, "clickerp_get_lines", () => ({ lines: [baris(7, true), baris(8, true)], total: 2, open_total: 0 }));
    onRpc(ST, "clickerp_undo", () => baris(7, false));
    onRpc(ST, "clickerp_combos", () => ({ combos: [], more: false, ambiguous: false }));
    for (const method of ["clickerp_suggest", "clickerp_models", "clickerp_batches"]) {
        onRpc(ST, method, ({ args }) => {
            expect.step(`${method} ${args[0]}`);
            if (args[0][0] < 1) {
                throw new Error("Data tidak ditemukan");
            }
            return [];
        });
    }
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_bank_reconcile.matching");
    await waitFor(".clickerp_bm_table tbody tr");

    await click(".clickerp_bm_table button:contains(Batalkan):first");
    await waitFor(".clickerp_panel");
    await animationFrame();

    expect(".clickerp_bm .alert-danger").toHaveCount(0);
    expect.verifySteps(["clickerp_suggest 7", "clickerp_models 7", "clickerp_batches 7"]);
    expect(".clickerp_panel").toHaveCount(1);
    expect(queryAllTexts(".clickerp_bm_table tbody tr:first-child .btn-primary")).toEqual(["Tutup"]);
});

const item = (id, nama, sisa, lain = {}) => ({
    id, move_name: nama, label: "", partner: "Pelanggan", date: "2026-12-01", due: "2026-12-20", account: "1100 Piutang", residual: sisa,
    residual_currency: sisa, currency: "IDR", foreign: false, ref: "", ...lain,
});

async function bukaPanel(line, { combos = { combos: [], more: false, ambiguous: false }, suggest = [] } = {}) {
    onRpc("clickerp.dashboard", "get_layout", () => new Promise(() => {}));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], count: 0, counts: {} }));
    onRpc(ST, "clickerp_journals", () => [{ id: 1, name: "Bank Uji", open: 1 }]);
    onRpc(ST, "clickerp_get_lines", () => ({ lines: [line], total: 1, open_total: 1 }));
    onRpc(ST, "clickerp_suggest", () => suggest);
    onRpc(ST, "clickerp_models", () => []);
    onRpc(ST, "clickerp_batches", () => []);
    onRpc(ST, "clickerp_combos", () => combos);
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_bank_reconcile.matching");
    await waitFor(".clickerp_bm_table tbody tr");
    await click(".clickerp_bm_table .btn-primary:first");
    await waitFor(".clickerp_panel");
    await animationFrame();
}

test.tags("desktop");
test("transfer gabungan mengisi pilihan tanpa membukukan, dan mengubahnya melepas potongannya", async () => {
    onRpc(ST, "clickerp_reconcile", ({ args }) => {
        expect.step(args.slice(1));
        return baris(7, true);
    });
    const potongan = { label: "PPh Pasal 23 2%", account_id: 55, account: "1151 PPh Dibayar Dimuka", tax_object_id: 4 };
    await bukaPanel({ ...baris(7, false), amount: 980 }, { combos: { more: false, ambiguous: true, combos: [
        { key: "1,2", kind: "tax", items: [item(1, "INV/1", 600), item(2, "INV/2", 400)], total: 1000, amount: 980, gap: 20, deduction: potongan, mentioned: 0, confidence: "low" },
    ] } });
    expect(".clickerp_combo").toHaveCount(1);
    expect(queryText(".clickerp_combo")).toInclude("PPh Pasal 23 2%");
    expect(".clickerp_panel:contains(lebih dari satu kemungkinan)").toHaveCount(1);

    await click(".clickerp_combo button");
    await animationFrame();
    expect.verifySteps([]);
    expect(".clickerp_panel input[placeholder='kode atau nama akun']").toHaveValue("1151 PPh Dibayar Dimuka");
    await click(".clickerp_panel label:contains(lunas penuh):first input");
    await animationFrame();
    expect(".clickerp_panel input[placeholder='kode atau nama akun']").toHaveValue("");

    await click(".clickerp_combo button");
    await animationFrame();
    await click(".clickerp_panel button:contains(Validasi)");
    await animationFrame();
    expect.verifySteps([[
        [{ aml_id: 1, amount: null, full: true }, { aml_id: 2, amount: null, full: true }],
        { ...potongan, label: "PPh Pasal 23 2%" },
        null,
    ]]);
});

test.tags("desktop");
test("item mata uang asing menampilkan kurs dan selisih kurs sebelum divalidasi", async () => {
    let rencana = { error: "Nilainya terlalu jauh", rows: [], remainder: 0, exchange: 0 };
    onRpc(ST, "clickerp_preview", ({ args }) => {
        expect.step(args[1][0].amount);
        return rencana;
    });
    await bukaPanel({ ...baris(7, false), amount: -1590000 }, { suggest: [
        { ...item(5, "BILL/5", -1600000, { residual_currency: -100, currency: "USD", foreign: true }), score: 70, why: "Label", confidence: "medium" },
    ] });
    await click(".clickerp_item:contains(BILL/5)");
    await animationFrame();
    expect.verifySteps([null]);
    expect(".clickerp_plan_error").toHaveText("Nilainya terlalu jauh");
    expect(".clickerp_panel button:contains(Validasi)").not.toBeEnabled();

    rencana = { rows: [{ id: 5, name: "BILL/5", currency: "USD", amount: 100, rate: 15900, balance: 1590000, exchange: 10000, left: 0 }], remainder: 0, exchange: 10000, currency: "IDR" };
    await click(".clickerp_amt_input");
    await edit("100", { confirm: "blur" });
    await animationFrame();
    expect.verifySteps([100]);
    expect(queryText(".clickerp_plan tbody tr")).toInclude("laba");
    expect(".clickerp_panel button:contains(Validasi)").toBeEnabled();
});

test.tags("desktop");
test("kelebihan bayar disimpan atas nama pelanggannya dengan satu klik", async () => {
    onRpc(ST, "clickerp_reconcile", ({ args }) => {
        expect.step(JSON.stringify(args.slice(1)));
        return { ...baris(7, true) };
    });
    const satu = item(1, "INV/1", 600, { owner: 5, owner_name: "PT Contoh" });
    const dua = item(2, "INV/2", 300, { owner: 6, owner_name: "PT Lain" });
    await bukaPanel(baris(7, false), { suggest: [satu, dua] });
    expect(".clickerp_keep_credit").toHaveCount(0);

    await click(".clickerp_panel .clickerp_item:contains(INV/1)");
    await animationFrame();
    expect(queryText(".clickerp_keep_credit")).toBe("Lunasi, sisanya kredit PT Contoh");

    await click(".clickerp_panel .clickerp_item:contains(INV/2)");
    await animationFrame();
    expect(".clickerp_keep_credit").toHaveCount(0);
    await click(".clickerp_panel .clickerp_item:contains(INV/2)");
    await animationFrame();

    await click(".clickerp_keep_credit");
    await animationFrame();
    expect.verifySteps(['[[{"aml_id":1,"amount":null,"full":false}],{"keep_credit":true}]']);
});
