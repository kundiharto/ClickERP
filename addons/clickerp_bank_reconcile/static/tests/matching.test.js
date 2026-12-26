import { expect, test } from "@odoo/hoot";
import { animationFrame, click, queryAllTexts, waitFor } from "@odoo/hoot-dom";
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
