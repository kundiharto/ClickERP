import { expect, test } from "@odoo/hoot";
import { mockTimeZone } from "@odoo/hoot-mock";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, fields, models, mountView } from "@web/../tests/web_test_helpers";

class Dokumen extends models.Model {
    _name = "dokumen";

    alamat = fields.Text();
    _records = [
        { id: 1, alamat: snapshot("2026-12-29 02:24:36") },
        { id: 2, alamat: snapshot("2026-12-31 20:05:00") },
        { id: 3, alamat: snapshot("") },
        { id: 4, alamat: snapshot("entah kapan") },
    ];
}
defineMailModels();
defineModels([Dokumen]);

function snapshot(captured_at) {
    return JSON.stringify({ captured_at, addresses: { delivery: { partner_name: "PT Uji", formatted: "Jl. Uji No. 1" } } });
}
const buka = (resId) =>
    mountView({ type: "form", resModel: "dokumen", resId, arch: `<form><field name="alamat" widget="clickerp_address_snapshot" readonly="1"/></form>` });

test("waktu pembekuan memakai jam setempat, bukan UTC", async () => {
    mockTimeZone("Asia/Jakarta");
    await buka(1);
    expect(".o_clickerp_addr_snapshot .badge").toHaveText("Dibekukan 29 Desember 2026, 09.24");
});

test("lewat tengah malam: tanggal dan tahunnya ikut berganti", async () => {
    mockTimeZone("Asia/Jakarta");
    await buka(2);
    expect(".o_clickerp_addr_snapshot .badge").toHaveText("Dibekukan 1 Januari 2027, 03.05");
});

test("waktu yang kosong tidak menampilkan tulisan Dibekukan", async () => {
    await buka(3);
    expect(".o_clickerp_addr_snapshot pre").toHaveText("Jl. Uji No. 1");
    expect(".o_clickerp_addr_snapshot .badge").toHaveCount(0);
});

test("waktu yang tidak terbaca ditulis apa adanya", async () => {
    await buka(4);
    expect(".o_clickerp_addr_snapshot .badge").toHaveText("Dibekukan entah kapan");
});
