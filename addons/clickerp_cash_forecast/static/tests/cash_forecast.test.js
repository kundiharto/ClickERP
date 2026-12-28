import { expect, test } from "@odoo/hoot";
import { manuallyDispatchProgrammaticEvent, queryAllTexts, queryOne } from "@odoo/hoot-dom";
import { animationFrame } from "@odoo/hoot-mock";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { CashForecast } from "@clickerp_cash_forecast/cash_forecast";

defineMailModels();

const item = (key, vals) => ({ key, label: key, partner: "PT Uji", kind: "Utang", model: "account.move", res_id: 1, into: false, week: 0, counted: true, why: "", changed_by: false, amount: "Rp 10", size: 10, due: "1 Jan", date: "2027-01-01", date_label: "1 Jan", ...vals });
const week = (label, low = false) => ({ label, until: "", in: "Rp 5", out: "Rp 10", balance: "Rp 1", careful: "Rp 1", low, careful_low: low, has_in: true, has_out: true });
const page = (vals = {}) => ({ can_edit: true, can_setup: true, plan_id: 1, company: "Uji", symbol: "Rp", today: "2026-12-28", opening: "Rp 9", limit: "Rp 3", lowest: "Rp 1", lowest_label: "4 Jan", low_label: "4 Jan", careful_label: "4 Jan",
    weeks: [week("28 Des"), week("4 Jan", true)], notes: [], items: [item("tagihan-a", { size: 30 }), item("tagihan-b", { kind: "Gaji", res_id: 0 }), item("lama", { counted: false, why: "Terlambat 100 hari" })], ...vals });
const open = async (vals) => {
    onRpc("clickerp.cash.plan", "get_page", () => page(vals));
    await mountWithCleanup(CashForecast, { props: { action: {}, actionId: 1 } });
    await animationFrame();
};

test("angkanya membuka dokumennya, dengan jumlah per jenis", async () => {
    await open();
    expect(".cf-page .alert").toHaveClass("alert-danger");
    expect(".cf-detail").toHaveCount(0);
    await contains(".cf-table tbody tr:first-child td:nth-child(3) button").click();
    expect(queryAllTexts(".cf-detail .cf-totals span")).toEqual(["Utang Rp 30", "Gaji Rp 10"]);
    expect(".cf-detail .cf-items tbody tr").toHaveCount(2);
    expect(".cf-detail .btn-link.p-0").toHaveCount(1, { message: "gaji tidak punya dokumen yang bisa dibuka" });
});

test("menggeser mengirim baris dan tanggalnya", async () => {
    onRpc("clickerp.cash.plan", "shift", ({ args }) => {
        expect.step(args);
        return page({ low_label: "", careful_label: "" });
    });
    await open();
    await contains(".cf-table tbody tr:first-child td:nth-child(3) button").click();
    await contains(".cf-detail tbody tr:first-child button:contains(Geser)").click();
    // Peramban mengirim tahun yang baru diketik sebagian; itu tidak boleh sampai ke server.
    for (const value of ["0002-02-10", "0202-02-10", "2027-02-10"]) {
        const input = queryOne(".cf-detail input[type=date]");
        input.value = value;
        await manuallyDispatchProgrammaticEvent(input, "change", { bubbles: true });
    }
    await expect.waitForSteps([["tagihan-a", "2027-02-10"]]);
    await animationFrame();
    expect(".cf-page .alert").toHaveClass("alert-success");
});

test("pembaca tidak melihat tombol ubah", async () => {
    await open({ can_edit: false, can_setup: false });
    await contains(".cf-table tbody tr:first-child td:nth-child(3) button").click();
    expect(".cf-page button:contains(Geser)").toHaveCount(0);
    expect(".cf-head button").toHaveCount(0);
});
