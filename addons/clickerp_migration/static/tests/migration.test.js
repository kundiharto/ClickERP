import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { MigrationStart } from "@clickerp_migration/start";
import { ConfirmationDesk } from "@clickerp_migration/desk";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";

defineMailModels();

const NAMA = { admin: "Administrator", link: "Sambungkan", company: "Perusahaan", people: "Pengguna", basics: "Aturan dasar", data: "Ambil data" };
const props = { action: { id: 1, type: "ir.actions.client", tag: "x" }, actionId: 1, updateActionState: () => {}, className: "" };
function halaman(kini, lain = {}) {
    const urut = Object.keys(NAMA);
    const di = urut.indexOf(kini);
    return { started: true, state: "linked", company: "PT Uji", steps: urut.map((key, i) => ({ key, title: NAMA[key], state: i < di ? "done" : i === di ? "now" : "locked" })), url: "https://lama.example.com", database: "lama", login: "a@b.id", version: "15.0", has_key: true,
        error: "", busy: "", people: [{ id: 5, name: "Maya" }, { id: 6, name: "Bayu" }], sales_id: false, purchase_id: false, basics: [{ label: "Cara biaya", value: "FIFO" }], progress: [], questions: { people: [], open: 0, answered: 0 }, ...lain };
}
const bagian = (lain) => ({ kind: "partner", title: "Pelanggan dan vendor", phase: "done", total: 10, taken: 10, loaded: 7, merged: 1, skipped: 2, asking: 0, failed: 0, waiting: 0, reasons: [{ label: "Alamat pribadi", count: 2 }], gap: 0, settled: true, ...lain });
const buka = async (isi, Layar = MigrationStart) => {
    if (isi) {
        onRpc("clickerp.migration", "page", () => isi);
    }
    await mountWithCleanup(Layar, { props });
    await animationFrame();
    await animationFrame();
};

test("database baru ditanya dulu mulai dari mana, dan kuncinya tidak tertinggal di layar", async () => {
    onRpc("clickerp.migration", "connect", ({ args }) => {
        expect.step(args);
        return halaman("company");
    });
    onRpc("clickerp.migration", "company_compare", () => []);
    await buka(halaman("link", { started: false, state: "open", url: "", database: "", login: "" }));
    expect(".mg-choice button").toHaveCount(2);
    await contains(".mg-choice button:first").click();
    for (const [i, isi] of [" erp.contoh.id", "db", "a@b.id", "rahasia"].entries()) {
        await contains(`.mg-form input:eq(${i})`).edit(isi, { confirm: false });
    }
    await contains(".mg-form button[type=submit]").click();
    await animationFrame();
    expect.verifySteps([["erp.contoh.id", "db", "a@b.id", "rahasia"]]);
    expect(".mg-open").toHaveText(/Perusahaan/);
    await contains(".mg-steps button:eq(1)").click();
    expect(".mg-form input[type=password]").toHaveValue("");
});

test("langkah yang terkunci tidak bisa dibuka, dan penolakan server terbaca", async () => {
    onRpc("clickerp.migration", "connect", () => {
        throw new Error("x");
    });
    await buka(halaman("link"));
    expect(".mg-steps button:disabled").toHaveCount(4);
    await contains(".mg-form input[type=password]").edit("k", { confirm: false });
    await contains(".mg-form button[type=submit]").click();
    await animationFrame();
    expect(".mg-told-bad").toHaveCount(1);
});

test("peran bisa diganti sebelum disahkan, dan akun lama disembunyikan", async () => {
    const orang = (id, name, lain) => ({ id, name, login: name + "@x.id", last: "2026-12-30", recent: true, work: ["214 penawaran"], was_admin: false, take: true, roles: [1], made: false, ...lain });
    onRpc("clickerp.migration", "people", () => ({ rows: [orang(7, "Dimas", { was_admin: true }), orang(8, "Sari", { recent: false, take: false, roles: [] })], roles: [{ id: 1, name: "Staf Penjualan", area: "" }, { id: 2, name: "Akuntan", area: "" }] }));
    onRpc("clickerp.migration", "people_confirm", ({ args }) => {
        expect.step(args[0]);
        return halaman("basics");
    });
    await buka(halaman("people"));
    expect(".mg-people li").toHaveCount(1);
    expect(".mg-note").toHaveCount(1);
    await contains(".mg-roles select").select("2");
    await contains(".mg-role:first button").click();
    expect(queryAllTexts(".mg-role")).toEqual(["Akuntan"]);
    await contains(".mg-link").click();
    expect(".mg-people li").toHaveCount(2);
    await contains(".mg-do button").click();
    await animationFrame();
    expect.verifySteps([[{ id: 7, take: true, roles: [2] }, { id: 8, take: false, roles: [] }]]);
    expect(".mg-open").toHaveText(/Aturan dasar/);
});

test("migrasi baru bisa disahkan setelah semuanya cocok dan semua pertanyaan dijawab", async () => {
    await buka(halaman("data", { state: "running", progress: [bagian({ asking: 2, loaded: 5, settled: false })], questions: { people: [{ id: 5, name: "Maya", open: 1, answered: 3 }], open: 1, answered: 3 } }));
    expect(".mg-do button:contains(Sahkan)").toHaveCount(0);
    expect(".mg-parts").toHaveText(/2 menunggu jawaban/);
    expect(".mg-table").toHaveText(/1 belum dijawab/);
});

test("mengesahkan meminta persetujuan dulu", async () => {
    onRpc("clickerp.migration", "finish", () => {
        expect.step("sah");
        return halaman("data", { state: "done", progress: [bagian()] });
    });
    await buka(halaman("data", { state: "running", progress: [bagian()], questions: { people: [], open: 0, answered: 0 } }));
    await contains(".mg-do button:contains(Sahkan)").click();
    expect.verifySteps([]);
    await contains(".mg-confirm button:contains(Sahkan)").click();
    await animationFrame();
    expect.verifySteps(["sah"]);
    expect(".mg-panel h2").toHaveText("Migrasi sudah disahkan");
});

const baris = (id, name, same, lain = {}) => ({ id, name, city: "", sold: 0, bought: 0, offered: 0, owner: "", same, ...lain });
const meja = (waiting, lain = {}) => ({ waiting, answered: [], total: waiting.length, done: 0, people: [{ id: 9, name: "Rani" }], ...lain });
const tanya = (id, rows) => ({ id, rows, same: ["halo@klinik.id"], state: "open", answer: [], who: "Maya", passed_by: "", by: "", area: "Penjualan" });

test("meja konfirmasi: usulannya menjadi tombol utama, dan jawabannya terkirim", async () => {
    onRpc("clickerp.migration.question", "desk", () => meja([tanya(1, [baris(10, "PT Klinik", false, { sold: 4 }), baris(21, "Klinik, PT", true)]), tanya(2, [baris(30, "A", false), baris(31, "B", false)])]));
    onRpc("clickerp.migration.question", "answer_same", ({ args }) => {
        expect.step(args);
        return meja([tanya(2, [baris(30, "A", false), baris(31, "B", false)])], { total: 2, done: 1 });
    });
    await buka(null, ConfirmationDesk);
    expect(".mg-do .ck-btn-primary").toHaveText("Ya, sama. Gabungkan");
    await contains(".mg-do .ck-btn-primary").click();
    await animationFrame();
    expect.verifySteps([[[1], [21]]]);
    expect(".mg-do .ck-btn-primary").toHaveText("Tidak, berbeda");
});

test("meja konfirmasi: yang dilewati pindah ke belakang, dan bisa diteruskan", async () => {
    onRpc("clickerp.migration.question", "desk", () => meja([tanya(1, [baris(10, "Satu", false), baris(11, "X", false)]), tanya(2, [baris(20, "Dua", false), baris(21, "Y", false), baris(22, "Dua", true)])]));
    onRpc("clickerp.migration.question", "pass_on", ({ args }) => {
        expect.step(args);
        return meja([]);
    });
    await buka(null, ConfirmationDesk);
    await contains(".mg-do button:contains(Nanti)").click();
    expect(".mg-main strong").toHaveText("Dua");
    expect(".mg-twins input:checked").toHaveCount(1);
    await contains(".mg-do button:contains(Nanti)").click();
    expect(".mg-main strong").toHaveText("Satu");
    await contains(".mg-do button:contains(Bukan)").click();
    await contains(".mg-confirm select").select("9");
    await contains(".mg-confirm button[type=submit]").click();
    await animationFrame();
    expect.verifySteps([[[1], 9]]);
    expect(".ck-state").toHaveText(/Tidak ada yang perlu/);
});
