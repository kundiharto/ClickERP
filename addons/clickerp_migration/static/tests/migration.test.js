import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { MigrationStart } from "@clickerp_migration/start";
import { CountSheet } from "@clickerp_migration/count";
import { ConfirmationDesk } from "@clickerp_migration/desk";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, mockService, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";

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

test("meja konfirmasi: administrator menjawab untuk orang lain", async () => {
    const tim = { me: 5, team: [{ id: 9, name: "Rani", open: 1, answered: 0 }, { id: 5, name: "Maya", open: 0, answered: 0 }] };
    onRpc("clickerp.migration.question", "desk", ({ kwargs }) =>
        kwargs.context.desk_for === 9 ? meja([tanya(3, [baris(10, "PT Klinik", false), baris(21, "B", false)])], { ...tim, for: { id: 9, name: "Rani" } }) : meja([], { ...tim, for: { id: 5, name: "Maya" } })
    );
    onRpc("clickerp.migration.question", "answer_same", ({ args, kwargs }) => {
        expect.step([args, kwargs.context.desk_for]);
        return meja([], { ...tim, for: { id: 9, name: "Rani" } });
    });
    await buka(null, ConfirmationDesk);
    expect(".ck-state").toHaveText(/Tidak ada yang perlu Anda jawab/);
    await contains(".mg-whose select").select("9");
    await animationFrame();
    expect(".mg-whose").toHaveText(/Anda menjawab untuk Rani/);
    await contains(".mg-do .ck-btn-primary").click();
    await animationFrame();
    expect.verifySteps([[[[3], []], 9]]);
});

test("dari kemajuan data, pertanyaannya bisa langsung dibuka", async () => {
    mockService("action", { doAction: (tujuan, pilihan) => expect.step([tujuan, pilihan?.additionalContext?.desk_for || 0]) });
    await buka(halaman("data", { state: "running", progress: [bagian({ kind: "lead", waiting: 4, settled: false })], questions: { people: [{ id: 9, name: "Rani", open: 3, answered: 0 }], open: 3, answered: 0 } }));
    await contains(".mg-parts .mg-link").click();
    await contains(".mg-table .mg-link").click();
    expect.verifySteps([["clickerp_migration.action_desk", 0], ["clickerp_migration.action_desk", 9]]);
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

const barang = (id, lain) => ({ id, product: "Refraktometer", brand: "Kvartal", code: "", serial: "2301-A", numbered: true, place: "PSL/Stok", expected: 1, counted: false, qty: 0, who: "", ready: true, ...lain });
const lembar = (rows, lain) => ({ rows, free: [], busy: false, posted: {}, can_post: true, ...lain });

test("lembar hitung: nomor seri yang dipindai langsung dicatat ada, yang tidak dikenal tidak diam-diam diterima", async () => {
    onRpc("clickerp.migration.count", "sheet", () => lembar([barang(1), barang(2, { serial: "2301-B" })]));
    onRpc("clickerp.migration.count", "count", ({ args }) => {
        expect.step(args);
        return barang(args[0], { serial: args[0] === 1 ? "2301-A" : "2301-B", counted: true, qty: args[1], who: "Bayu" });
    });
    await buka(null, CountSheet);
    await contains(".mg-find input[type=search]").edit("2301b", { confirm: "enter" });
    await animationFrame();
    expect.verifySteps([[2, 1]]);
    expect(".mg-count li").toHaveCount(1);
    expect(".mg-told-good").toHaveCount(1);
    await contains(".mg-find input[type=search]").edit("9999", { confirm: "enter" });
    await animationFrame();
    expect.verifySteps([]);
    expect(".mg-told-bad").toHaveCount(1);
    expect("button:contains(Pasang stok awal)").toHaveCount(0);
});

test("lembar hitung: dipasang setelah semuanya dihitung, dengan konfirmasi, dan hanya oleh yang berhak", async () => {
    const tali = barang(3, { product: "Tali Ukur", serial: "", numbered: false, expected: 12 });
    onRpc("clickerp.migration.count", "sheet", () => lembar([tali]));
    onRpc("clickerp.migration.count", "count", ({ args }) => ({ ...tali, counted: true, qty: args[1], who: "Bayu" }));
    onRpc("clickerp.migration.count", "post", () => {
        expect.step("pasang");
        return lembar([tali], { posted: { by: "Maya", at: "2027-01-02", rows: 1, units: 11 } });
    });
    await buka(null, CountSheet);
    await contains(".mg-qty input").edit("11");
    await animationFrame();
    await animationFrame();
    expect(".mg-score").toHaveText(/1 berbeda dari sistem lama/);
    await contains("button:contains(Pasang stok awal…)").click();
    expect.verifySteps([]);
    await contains("button:contains(Ya, pasang stok awal)").click();
    await animationFrame();
    expect.verifySteps(["pasang"]);
    expect(".ck-state p:first").toHaveText(/Stok awal sudah dipasang oleh Maya: 11 barang/);
});

test("meja konfirmasi: produk ditanyakan dengan kata-katanya sendiri", async () => {
    const isi = (id, price) => ({ id, name: "Refraktometer", code: "", price, sold: 2, bought: 0, offered: 3, off: id === 11, same: true });
    onRpc("clickerp.migration.question", "desk", () => ({ waiting: [{ id: 4, kind: "product", rows: [isi(10, 1000), isi(11, 900)], same: ["Kvartal"], state: "open", answer: [], who: "Maya", passed_by: "", by: "", area: "Penjualan" }], answered: [], total: 1, done: 0, people: [] }));
    await buka(null, ConfirmationDesk);
    expect(".mg-panel h2").toHaveText("Apakah ini barang yang sama?");
    expect(".mg-panel p:first").toHaveText(/bernama sama dan bermerek Kvartal/);
    expect(".mg-twins li:last").toHaveText(/900.*sudah diarsipkan/s);
});

test("meja konfirmasi: pesanan lama dijawab sekaligus, atau satu per satu", async () => {
    const pesanan = (id) => ({ id, name: `SO/${id}`, partner: "PT Uji", date: "2023-05-06", total: 1000, currency: "IDR", billed: true, goods: ["2 Alat"], choice: "done", sure: true });
    const isi = () => ({ waiting: [{ id: 7, kind: "sale", rows: [pesanan(1), pesanan(2)], same: [], state: "open", answer: [], choices: null, who: "Maya", passed_by: "", by: "", area: "Penjualan" }], answered: [], total: 1, done: 0, people: [] });
    onRpc("clickerp.migration.question", "desk", isi);
    onRpc("clickerp.migration.question", "answer_rest", ({ args }) => {
        expect.step(args);
        return isi();
    });
    await buka(null, ConfirmationDesk);
    expect(".mg-panel h2").toHaveText(/2 pesanan tercatat belum selesai/);
    await contains("button:contains(Ya, semuanya selesai)").click();
    await animationFrame();
    expect.verifySteps([[[7], { 1: "done", 2: "done" }]]);
    await contains("button:contains(Periksa satu per satu)").click();
    await contains(".mg-rest li:eq(1) select").select("open");
    await contains("button:contains(Simpan jawaban)").click();
    await animationFrame();
    expect.verifySteps([[[7], { 1: "done", 2: "open" }]]);
});
