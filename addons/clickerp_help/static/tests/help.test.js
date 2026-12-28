import { expect, test } from "@odoo/hoot";
import { animationFrame, click, edit, press, queryAllTexts, waitFor } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineActions, defineMenus, defineModels, getService, models, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { Component, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { WebClient } from "@web/webclient/webclient";
import { search } from "@clickerp_help/library";
import { NO_FILTER, countByStatus, pageOf, pickFriction } from "@clickerp_help/friction_list";

class Insight extends models.Model {
    _name = "clickerp.insight";
}
defineMailModels();
defineModels([Insight]);

const kasus = (id, extra = {}) => ({
    id, title: `Judul ${id}`, summary: `Ringkasan ${id}`, problem: `Masalah ${id}`, primary_role: "sales-b2b", related_roles: [], level: id.split("-")[1], modules: ["sale"],
    availability: "ready", review_state: null, menu_paths: [], last_verified_at: null, sandbox_anchor: null, searchable_text: id.toLowerCase().replaceAll("-", " "), ...extra,
});
const KASUS = [
    kasus("SLB-L1-01", { searchable_text: "slb l1 01 inquiry permintaan" }),
    kasus("SLB-L2-01", { availability: "planned", searchable_text: "slb l2 01 indent" }),
    kasus("FIN-L4-01", { availability: "gap_waiting_feature", primary_role: "finance", modules: ["account"], searchable_text: "fin l4 01 inquiry pajak" }),
];

/** Server buatan. `friction` true berarti pembacanya manajer; `installed` false berarti daftar peluangnya tidak ada di server. */
function serve({ friction = false, installed = true, peluang = [], calls = [], links = [{ label: "Terkunci", url: false, badge: "Butuh izin Keuangan" }], html = "" } = {}) {
    onRpc("clickerp.dashboard", "get_layout", () => new Promise(() => {}));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], count: 0, counts: {} }));
    const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
    onRpc("/clickerp_help/*", (request) => {
        const url = new URL(request.url);
        const path = url.pathname.replace("/clickerp_help/", "");
        calls.push(path + url.search);
        if (path === "catalog") {
            const role = (slug, mine, total, ready) => ({ slug, name: slug, department: "Uji", summary: "Uji", mine, total, ready, planned: total - ready, gap_waiting_feature: 0 });
            return json({ roles: [role("sales-b2b", true, 2, 1), role("finance", false, 1, 0), role("hr-ga", false, 0, 0)], my_roles: ["sales-b2b"], modules: { sale: "Penjualan", account: "Akuntansi" }, tutorials: KASUS, can_see_friction: friction });
        }
        if (path === "route") {
            return json({ route: "/odoo/help", module: "sale", module_name: "Penjualan", chapter: null, screen: null, tutorials: [{ ...KASUS[0], match: "screen" }] });
        }
        if (path === "friction") {
            return friction ? json({ installed, items: peluang, summary: { total: peluang.length, by_priority: {} }, modules: { sale: "Penjualan", account: "Akuntansi" }, feedback: [] }) : json({ error: 403, message: "Khusus manajer." }, 403);
        }
        const item = KASUS.find((k) => path === `case/${k.id}`);
        return item ? json({ ...item, html: item.availability === "ready" ? `<h2>1. Kartu Identitas</h2><p>Isi artikel</p>${html}` : "", links, previous: null, next: null, chapters: [] }) : json({ error: 404, message: "Tidak ada" }, 404);
    }, { pure: true });
    return calls;
}

test("pencarian mencocokkan awal kata dan menggabungkan saringan", () => {
    const cari = (filters) => search(KASUS, { query: "", role: "", level: "", module: "", availability: "", ...filters }).map((k) => k.id);
    expect(cari({ query: "INQ" })).toEqual(["SLB-L1-01", "FIN-L4-01"]);
    expect(cari({ query: "inquiry pajak" })).toEqual(["FIN-L4-01"]);
    expect(cari({ query: "quiry" })).toEqual([]);
    expect(cari({ query: "inq", role: "sales-b2b" })).toEqual(["SLB-L1-01"]);
    expect(cari({ level: "L2" })).toEqual(["SLB-L2-01"]);
    expect(cari({ module: "account", availability: "gap_waiting_feature" })).toEqual(["FIN-L4-01"]);
});

test("tab, saringan, dan kartu status untuk kasus yang belum ditulis", async () => {
    serve();
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_help");
    await waitFor(".ch-card");
    expect(queryAllTexts(".ch-tabs button")).toEqual(["Untuk Peran Saya", "Semua Peran", "Rantai Lintas Peran"]);
    expect(".ch-card").toHaveCount(2);

    await click(".ch-search input");
    await edit("indent");
    await animationFrame();
    expect(queryAllTexts(".ch-card h3")).toEqual(["Judul SLB-L2-01"]);

    await click(".ch-card");
    await waitFor(".ch-article h1");
    expect(".ch-callout").toHaveText(/sedang direncanakan/);
    expect(".ch-locked .ch-chip").toHaveText("Butuh izin Keuangan");
    expect(".ch-links a").toHaveCount(0);

    await click(".ch-tabs button:eq(1)");
    await animationFrame();
    expect(".ch-role").toHaveCount(2);
});

test("artikel siap baca tampil sebagai HTML dan manajer mendapat tab friction", async () => {
    const calls = serve({ friction: true });
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_help", { additionalContext: { clickerp_help: { kasus: "SLB-L1-01" } } });
    await waitFor(".ch-body h2");
    expect(".ch-body h2").toHaveText("1. Kartu Identitas");
    await click(".ch-feedback button");
    await waitFor(".ch-feedback textarea");
    expect(".ch-feedback textarea").toBeFocused(); // langsung bisa mengetik
    await click(".ch-tabs button:eq(3)");
    await animationFrame();
    await animationFrame();
    expect(calls).toInclude("friction");
});

test("daftar peluang yang tidak dipasang dijelaskan, dan usulan pengguna tetap tampil", async () => {
    serve({ friction: true, installed: false });
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_help", { additionalContext: { clickerp_help: { kasus: "SLB-L1-01" } } });
    await waitFor(".ch-body h2");
    await click(".ch-tabs button:eq(3)");
    await waitFor(".ch-voices");
    expect(".ck-state p").toHaveText("Daftar peluang belum dipasang di server ini. Berkasnya disimpan terpisah dari aplikasi; minta administrator menyalinnya.");
    expect(".ch-filters").toHaveCount(0);
});

const peluang = (id, extra = {}) => ({
    id, title: `Peluang ${id}`, status: "open", priority: "P2", effort: "S", frequency: "monthly", module_key: "sale", proposed_solution_type: "new_feature", proposed_permission_mode: "always_on_default",
    requires_ai: false, current_steps_count: 5, target_steps_count: 3, business_impact: "", solution_brief: "", observed_steps: [], control_steps: [], evidence: [], tutorial_ids: [], tutorials: [], ...extra,
});

test("peluang disaring menurut status, dicari, diurutkan, dan dibagi halaman", () => {
    const daftar = [peluang("A-1"), peluang("A-2", { status: "done_simplified", priority: "P0" }), peluang("B-1", { status: "in_progress", priority: "P1", module_key: "account", effort: "L" }), peluang("B-2", { status: "wont_fix" })];
    const kode = (filter) => pickFriction(daftar, { ...NO_FILTER, ...filter }, { account: "Akuntansi" }).map((f) => f.id);
    expect(kode({})).toEqual(["B-1", "A-1"]);
    expect(kode({ status: "done" })).toEqual(["A-2", "B-2"]);
    expect(kode({ status: "all", query: "akuntansi" })).toEqual(["B-1"]);
    expect(kode({ status: "all", sort: "code" })).toEqual(["A-1", "A-2", "B-1", "B-2"]);
    expect(countByStatus(daftar, { ...NO_FILTER, status: "done" })).toEqual({ open: 2, done: 2, all: 4 });
    const { page, pages, from, to } = pageOf(Array.from({ length: 57 }), 9); // halaman di luar jangkauan kembali ke yang terakhir
    expect({ page, pages, from, to }).toEqual({ page: 3, pages: 3, from: 51, to: 57 });
});

test("daftar peluang dibuka pada yang belum selesai, dan halamannya bisa dibalik", async () => {
    const selesai = Array.from({ length: 30 }, (_, i) => peluang(`S-${String(i).padStart(2, "0")}`, { status: "done_simplified" }));
    serve({ friction: true, peluang: [peluang("T-1"), peluang("T-2", { module_key: "account" }), ...selesai] });
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_help", { additionalContext: { clickerp_help: { tab: "peluang" } } });
    await waitFor(".ch-status");
    expect(queryAllTexts(".ch-status button")).toEqual(["Belum selesai 2", "Selesai 30", "Semua 32"]);
    expect(".ch-friction").toHaveCount(2);
    expect(".ch-pager").toHaveCount(0);
    await click(".ch-status button:eq(1)");
    await animationFrame();
    expect(".ch-friction").toHaveCount(25);
    expect(".ch-friction:first .ch-mint").toHaveText("Selesai");
    expect(".ch-pager span").toHaveText("Halaman 1 dari 2");
    await click(".ch-pager button:last");
    await animationFrame();
    expect(".ch-friction").toHaveCount(5);
    await click(".ch-status button:eq(0)"); // berganti saringan kembali ke halaman pertama
    await animationFrame();
    expect(".ch-friction").toHaveCount(2);
});

test("kasus yang tidak ada menampilkan pesan, bukan galat", async () => {
    serve();
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_help", { additionalContext: { clickerp_help: { kasus: "SLB-L4-99" } } });
    await waitFor(".ck-state .ck-btn");
    expect(".ck-state p").toHaveText("Kasus ini tidak ada di katalog.");
});

test.tags("desktop");
test("tombol ? membuka laci dan Escape menutupnya", async () => {
    const calls = serve();
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_help");
    await waitFor(".ch-card");
    expect(".ch-drawer").toHaveCount(0);
    await click(".ch-button");
    await waitFor(".ch-drawer .ch-item");
    expect(calls.some((c) => c.startsWith("route"))).toBe(true);
    expect(".ch-drawer h3").toHaveText("Untuk layar ini");
    await press("Escape");
    await animationFrame();
    expect(".ch-drawer").toHaveCount(0);
});

class LayarUji extends Component {
    static template = xml`<div class="uji-layar">Layar uji</div>`;
}

test("tautan layar langsung terbuka tanpa jendela konfirmasi", async () => {
    registry.category("actions").add("uji_layar", LayarUji);
    defineActions([{ id: 90, xml_id: "uji.profil", path: "uji-profil", name: "Profil", type: "ir.actions.server" }]);
    defineMenus([{ id: 1, appID: 1, name: "Aplikasi Uji", actionID: 90, children: [] }]);
    onRpc("/web/action/run", async (request) => {
        const { params } = await request.json();
        expect.step(`jalankan ${params.action_id}`);
        return { type: "ir.actions.client", tag: "uji_layar" };
    });
    serve({
        links: [{ label: "Lewat kode aksi", url: "/odoo/action-uji.profil", badge: "" }, { label: "Lewat alamat pendek", url: "/odoo/uji-profil", badge: "" }],
        html: '<p><a class="uji-isi" href="/odoo/action-uji.profil">Dari isi</a></p>',
    });
    await mountWithCleanup(WebClient);
    const buka = async (sasaran) => {
        await getService("action").doAction("clickerp_help", { additionalContext: { clickerp_help: { kasus: "SLB-L1-01" } } });
        await waitFor(".ch-body h2");
        await click(sasaran);
        await expect.waitForSteps(["jalankan 90"]);
        await waitFor(".uji-layar");
        expect(".modal").toHaveCount(0);
        expect(getService("menu").getCurrentApp()?.name).toBe("Aplikasi Uji"); // menunya ikut berganti seperti dibuka dari menu
    };
    await buka(".ch-links a:eq(0)");
    await buka(".ch-links a:eq(1)");
    await buka(".ch-body a.uji-isi");
});
