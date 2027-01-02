import { expect, test } from "@odoo/hoot";
import { animationFrame, manuallyDispatchProgrammaticEvent, queryOne } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, defineModels, fields, models, mountView, onRpc } from "@web/../tests/web_test_helpers";

class Price extends models.Model {
    _name = "harga";
    evidence_ids = fields.One2many({ relation: "clickerp.supplier.evidence", relation_field: "price_id" });
    _records = [{ id: 1, evidence_ids: [5, 6] }];
}
class Evidence extends models.Model {
    _name = "clickerp.supplier.evidence";
    name = fields.Char();
    mimetype = fields.Char();
    file = fields.Binary();
    price_id = fields.Many2one({ relation: "harga" });
    _records = [
        { id: 5, name: "daftar.png", mimetype: "image/png", file: "R0lGODlhAQABAA==", price_id: 1 },
        { id: 6, name: "harga.pdf", mimetype: "application/pdf", file: "JVBERi0=", price_id: 1 },
    ];
}
defineMailModels();
defineModels([Price, Evidence]);
const buka = (readonly = "") => mountView({ type: "form", resModel: "harga", resId: 1, arch: `<form><field name="evidence_ids" widget="supplier_evidence" ${readonly}/></form>` });

test("gambar tampil langsung, berkas lain dengan jenisnya", async () => {
    await buka();
    expect(".o_supplier_evidence li").toHaveCount(2);
    expect(".o_supplier_evidence img").toHaveCount(1);
    expect(".o_supplier_evidence img").toHaveAttribute("alt", "daftar.png");
    expect(".o_evidence_kind").toHaveText("PDF");
});

test("tangkapan layar cukup ditempel, lalu ikut tersimpan", async () => {
    onRpc("harga", "web_save", ({ args }) => {
        const perintah = args[1].evidence_ids.find(([jenis]) => jenis === 0);
        expect.step([perintah[0], perintah[2].name.startsWith("Tempelan "), perintah[2].mimetype, perintah[2].file]);
    });
    await buka();
    const isi = new DataTransfer();
    isi.items.add(new File(["halo"], "image.png", { type: "image/png" }));
    await manuallyDispatchProgrammaticEvent(queryOne(".o_supplier_evidence"), "paste", { clipboardData: isi });
    await new Promise((selesai) => setTimeout(selesai, 100));
    await animationFrame();
    expect(".o_supplier_evidence li").toHaveCount(3);
    await contains(".o_form_button_save").click();
    expect.verifySteps([[0, true, "image/png", btoa("halo")]]);
});

test("yang hanya boleh membaca tidak bisa menambah atau menghapus", async () => {
    await buka('readonly="1"');
    expect(".o_evidence_add, .o_evidence_remove").toHaveCount(0);
});
