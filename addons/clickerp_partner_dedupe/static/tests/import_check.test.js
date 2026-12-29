import { expect, test } from "@odoo/hoot";
import { BaseImportModel } from "@base_import/import_model";
import { summarize } from "@clickerp_partner_dedupe/import/import_check";

const PHONE = { label: "Telepon", rows: [[3, "abc", "Budi"]] };

function makeModel(answers) {
    // formattedImportOptions di induknya hanya bisa dibaca, jadi penggantinya dipasang sebagai deskriptor
    return Object.create(BaseImportModel.prototype, Object.getOwnPropertyDescriptors({
        importOptionsValues: { skip: { value: 0 } },
        columns: [],
        importMessages: [],
        orm: { silent: { call: async () => answers.shift() } },
        context: {},
        id: 1,
        notificationService: { add() {} },
        _updateComments() {},
        async _pushLocalImageToRecords() {},
        async setOption(name, value) {
            this.importOptionsValues[name].value = value;
        },
        get importOptions() {
            return { skip: this.importOptionsValues.skip.value };
        },
        get formattedImportOptions() {
            return {};
        },
    }));
}

test("peringatan dari semua kelompok baris terkumpul dan tes tetap dianggap berhasil", async () => {
    const model = makeModel([
        { ids: [1], messages: [], nextrow: 2, clickerp_row_warnings: [PHONE] },
        { ids: [2], messages: [], nextrow: 0, clickerp_row_warnings: [{ label: "Telepon", rows: [[7, "12", ""]] }] },
    ]);
    const { res } = await model.executeImport(true, 2);
    expect(res.hasError).toBe(false);
    expect(res.ids).toEqual([1, 2]);
    expect(model.importMessages).toHaveLength(1);
    expect(model.importMessages[0].type).toBe("warning");
    expect(model.importMessages[0].lines[1]).toBe('Telepon tidak sah di 2 baris: baris 3 "abc" (Budi), baris 7 "12".');
});

test("impor sungguhan dan berkas yang bersih tampil seperti biasa", async () => {
    let model = makeModel([{ ids: [1], messages: [], nextrow: 0 }]);
    await model.executeImport(false, 1);
    expect(model.importMessages).toHaveLength(0);
    model = makeModel([{ ids: [1], messages: [], nextrow: 0, clickerp_row_warnings: [] }]);
    await model.executeImport(true, 1);
    expect(model.importMessages.map((m) => m.type)).toEqual(["info"]);
});

test("baris yang banyak diringkas", () => {
    const rows = Array.from({ length: 25 }, (_, i) => [i + 2, "x", ""]);
    const [line] = summarize([{ label: "Email", rows }]);
    expect(line).toMatch(/^Email tidak sah di 25 baris: baris 2 "x"/);
    expect(line).toMatch(/, dan 15 baris lain\.$/);
});
