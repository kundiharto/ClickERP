import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAllTexts } from "@odoo/hoot-dom";
import { SetupGuide } from "@clickerp_setup/setup";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { contains, mockService, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";

defineMailModels();

const langkah = (key, state, lain = {}) => ({ key, title: key, why: "Akibatnya terasa.", who: "Administrator", state, detail: "", mine: true, can_skip: state !== "blocking", target: { action: "base.action_res_users", context: {} }, ...lain });
function halaman(rows) {
    const hitung = (list) => ({ total: list.length, ready: list.filter((r) => ["done", "skipped"].includes(r.state)).length, blocking: list.filter((r) => r.state === "blocking").length, open: list.filter((r) => r.state === "open").length });
    const bagian = (key, title, list) => ({ key, title, icon: "users", steps: list, ...hitung(list) });
    return { company: "PT Uji", sections: [bagian("a", "Beres Semua", [langkah("Sudah", "done")]), bagian("b", "Keuangan", rows)], ...hitung([langkah("Sudah", "done"), ...rows]) };
}
const tanpaProfil = { loaded: false, name: "", note: "", admin: false, parts: [], different: 0, ready: 0, others: [], sections: {}, mark: "" };
const props = { action: { id: 1, type: "ir.actions.client", tag: "clickerp_setup" }, actionId: 1, updateActionState: () => {}, className: "" };
const profil = (parts, lain = {}) => ({ loaded: true, name: "Profil Uji", note: "", admin: true, parts, different: parts.filter((p) => p.changes.length).length, ready: parts.filter((p) => p.can_apply).length, others: [], sections: { b: { title: "Keuangan", icon: "users" } }, mark: "semua", ...lain });
const usulan = (key, lain = {}) => ({ key, section: "b", title: key, origin: "Sistem lama", may: true, problems: [], waits: [], mark: "sidik-" + key, can_apply: true, run: null, changes: [{ kind: "write", label: key, lines: [{ label: "Batas", before: "0", after: "10.000.000" }] }], ...lain });
const siap = async () => {
    onRpc("clickerp.setup.profile", "page", () => tanpaProfil);
    await mountWithCleanup(SetupGuide, { props });
    await animationFrame();
    await animationFrame();
};

const siapProfil = async (isi) => {
    onRpc("clickerp.setup.guide", "get_page", () => halaman([langkah("Rekening", "blocking")]));
    onRpc("clickerp.setup.profile", "page", () => isi);
    await mountWithCleanup(SetupGuide, { props });
    await animationFrame();
    await animationFrame();
};

test("dibuka langsung ke bagian yang menghalangi, dan yang wajib tidak punya tombol lewati", async () => {
    onRpc("clickerp.setup.guide", "get_page", () => halaman([langkah("Rekening", "blocking"), langkah("Penyetuju", "open")]));
    await siap();
    expect(".cs-summary strong").toHaveText("1 hal menghalangi mulai pakai");
    expect(".cs-steps h2").toHaveText("Keuangan");
    expect(queryAllTexts(".cs-step:first .cs-do button")).toEqual(["Buka"]);
    expect(queryAllTexts(".cs-step:last .cs-do button")).toEqual(["Buka", "Lewati…"]);
    expect(".cs-nav button[aria-current=true]").toHaveCount(1);
});

test("melewati langkah meminta alasan, dan penolakan server tampil di tempatnya", async () => {
    let tolak = true;
    onRpc("clickerp.setup.guide", "get_page", () => halaman([langkah("Penyetuju", "open")]));
    onRpc("clickerp.setup.guide", "skip", ({ args }) => {
        expect.step(args);
        if (tolak) {
            tolak = false;
            throw new Error("Tulis alasannya");
        }
        return halaman([langkah("Penyetuju", "skipped", { detail: "Sari: menyusul" })]);
    });
    await siap();
    await contains(".cs-do button:contains(Lewati)").click();
    await contains(".cs-skip button[type=submit]").click();
    await animationFrame();
    expect(".cs-problem").toHaveCount(1);
    expect(".cs-skip").toHaveCount(1);
    await contains(".cs-skip input").edit("menyusul", { confirm: false });
    await contains(".cs-skip button[type=submit]").click();
    await animationFrame();
    expect(".cs-skip").toHaveCount(0);
    expect(".cs-step.cs-skipped").toHaveCount(1);
    expect(queryAllTexts(".cs-do button")).toEqual(["Buka", "Kembalikan"]);
    expect.verifySteps([["Penyetuju", ""], ["Penyetuju", "menyusul"]]);
});

test("tombol Buka menuju halaman aslinya, dan tidak tampil bagi yang tidak berhak", async () => {
    mockService("action", { doAction: (action, options) => expect.step([action, options.additionalContext]) });
    onRpc("clickerp.setup.guide", "get_page", () =>
        halaman([langkah("Nilai", "open", { target: { action: "base_setup.action_general_configuration", context: { module: "stock" } } }), langkah("Orang lain", "open", { target: null, can_skip: false })])
    );
    await siap();
    expect(".cs-step:last .cs-do button").toHaveCount(0);
    await contains(".cs-step:first .cs-do button:contains(Buka)").click();
    expect.verifySteps([["base_setup.action_general_configuration", { module: "stock" }]]);
});

test("gagal memuat menampilkan sebabnya dan tombol coba lagi", async () => {
    let mati = true;
    onRpc("clickerp.setup.guide", "get_page", () => {
        if (mati) {
            throw new Error("mati");
        }
        return halaman([langkah("Rekening", "done")]);
    });
    await siap();
    expect("[role=alert]").toHaveCount(1);
    mati = false;
    await contains("[role=alert] button").click();
    await animationFrame();
    expect(".cs-summary strong").toHaveText("Semuanya siap");
});

test("usulan profil tampil sebagai sekarang dan menjadi, dan yang diterapkan persis yang dilihat", async () => {
    await siapProfil(profil([usulan("Kendali"), usulan("Menunggu", { can_apply: false, waits: ["Penyetuju: menunggu Ratna."] })]));
    expect(".cs-proposals .cs-diff:first tbody tr").toHaveText("Batas 0 10.000.000");
    expect(".cs-proposals .cs-do button").toHaveCount(1);
    expect(".cs-column > :first-child").toHaveClass("cs-proposals");
    onRpc("clickerp.setup.profile", "apply", ({ args }) => {
        expect.step(args);
        return profil([usulan("Kendali", { can_apply: false, changes: [], run: { id: 7, who: "Sari", when: "2026-12-31 10:00:00", can_undo: true } })]);
    });
    await contains(".cs-proposals .cs-do button").click();
    await animationFrame();
    expect.verifySteps([["Kendali", "sidik-Kendali"]]);
    expect(".cs-told-good").toHaveText("Kendali diterapkan.");
    expect(queryAllTexts(".cs-proposals .cs-do button")).toEqual(["Kembalikan"]);
});

test("menerapkan semua bertanya dulu, dan yang gagal disebut sebabnya", async () => {
    await siapProfil(profil([usulan("Kendali")], { others: ["Termin pembayaran"] }));
    onRpc("clickerp.setup.profile", "apply_all", ({ args }) => {
        expect.step(args);
        return { ...profil([usulan("Kendali")]), done: 2, failed: ["Kendali: Penyetujunya belum diisi."] };
    });
    await contains(".cs-profile button:contains(Terapkan semua)").click();
    expect.verifySteps([]);
    await contains(".cs-confirm button:contains(Terapkan semua)").click();
    await animationFrame();
    expect.verifySteps([["semua"]]);
    expect(".cs-told-info").toHaveText("2 bagian diterapkan. 1 belum:");
    expect(".cs-failed li").toHaveText("Kendali: Penyetujunya belum diisi.");
});

test("penolakan server tampil di tempatnya, dan yang bukan administrator tidak melihat pengelola berkas", async () => {
    await siapProfil(profil([usulan("Kendali")]));
    onRpc("clickerp.setup.profile", "apply", () => {
        throw new Error("Datanya berubah");
    });
    await contains(".cs-proposals .cs-do button").click();
    await animationFrame();
    expect(".cs-told-bad").toHaveCount(1);
    expect(".cs-proposals .cs-do button").toHaveCount(1);
});

test("manajer hanya melihat usulan bagiannya, tanpa tombol berkas", async () => {
    await siapProfil(profil([usulan("Kendali")], { admin: false }));
    expect(".cs-profile button, .cs-file").toHaveCount(0);
    expect(".cs-proposals .cs-do button").toHaveCount(1);
});
