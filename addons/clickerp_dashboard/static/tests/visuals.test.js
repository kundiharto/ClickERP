import { expect, test } from "@odoo/hoot";
import { animationFrame, click, queryAll, queryAllTexts, waitFor } from "@odoo/hoot-dom";
import { mockMatchMedia } from "@odoo/hoot-mock";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, getService, models, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { WebClient } from "@web/webclient/webclient";
import { VISUALS } from "@clickerp_dashboard/charts/visuals";

class Insight extends models.Model {
    _name = "clickerp.insight";
}

defineMailModels();
defineModels([Insight]);

const FUNNEL = { steps: [{ label: "Masuk", value: 40 }, { label: "Jadi pesanan", value: 10 }, { label: "Lunas", value: 0 }] };
const HOURS = { hours: Array.from({ length: 24 }, (_, i) => (i > 7 && i < 17 ? i : 0)), peak: 16, total: 108 };

function openDashboard(extra = {}) {
    const meta = (label) => ({ label, icon: "circle-help", source: "Uji" });
    const layout = {
        view: "all", views: [], cards: ["funnel", "order_hours"], hidden: [], arranged: false, kpis: [], series: [], splits: [], lists: [], focus: [], periods: [], scope: "",
        currency: { symbol: "Rp", position: "before", decimals: 0 }, widgets: { funnel: meta("Corong"), order_hours: meta("Jam Ramai") }, ...extra,
    };
    onRpc("clickerp.dashboard", "get_layout", () => layout);
    onRpc("clickerp.dashboard", "get_data", () => ({ widgets: { funnel: { status: "ok", ...FUNNEL }, order_hours: { status: "ok", ...HOURS } }, period: { label: "1 – 27 Des 2026" } }));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], counts: {} }));
    mockMatchMedia({ "prefers-reduced-motion": "reduce" });
}

const names = () => queryAllTexts(".ck-slot h2");

test.tags("desktop");
test("grafik tampil, angkanya bisa dibaca sebagai tabel", async () => {
    openDashboard();
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_dashboard");
    await waitFor(".ck-slot svg path");
    expect(document.body).toHaveClass("ck-neu-on");
    expect(names()).toEqual(["Corong", "Jam Ramai"]);
    expect(queryAll(".ck-visual .ck-hit").length).toBe(0); // tanpa tujuan, tidak berpura-pura bisa diklik

    await click(".ck-slot:first-child .ck-table-btn");
    await animationFrame();
    expect(queryAllTexts(".ck-slot:first-child tbody tr:nth-child(2) td")).toEqual(["Jadi pesanan", "10", "25%"]);
});

test.tags("desktop");
test("kartu bisa disembunyikan, dimunculkan lagi, dan digeser lewat tombol", async () => {
    openDashboard();
    onRpc("clickerp.dashboard", "save_arrangement", ({ args }) => {
        expect.step(JSON.stringify(args.slice(1)));
        return true;
    });
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_dashboard");
    await waitFor(".ck-slot svg path");
    await click(".ck-arrange");
    await animationFrame();
    await click(".ck-slot:first-child [aria-label='Mundurkan Corong']");
    await animationFrame();
    expect(names()).toEqual(["Jam Ramai", "Corong"]);
    await click(".ck-slot:first-child [aria-label='Sembunyikan Jam Ramai']");
    await animationFrame();
    expect(names()).toEqual(["Corong"]);
    await click(".ck-arrange-bar [aria-label='Tampilkan Jam Ramai']");
    await animationFrame();
    expect(names().toSorted()).toEqual(["Corong", "Jam Ramai"]);
    expect.verifySteps([`[["order_hours","funnel"],[]]`, `[["funnel"],["order_hours"]]`, `[["funnel","order_hours"],[]]`]);
});

test.tags("desktop");
test("kartu hanya dipudarkan selama angkanya masih yang lama", async () => {
    const meta = { label: "Lain", icon: "circle-help", source: "Uji" };
    const late = { status: "error", message: "" };
    openDashboard({ cards: ["funnel", "order_hours", "forecast", "provinces", "goods_flow"], widgets: { funnel: meta, order_hours: meta, forecast: meta, provinces: meta, goods_flow: meta } });
    let first = null;
    let last = Promise.withResolvers();
    onRpc("clickerp.dashboard", "get_data", async ({ args }) => {
        await (args[0].some((c) => c.code === "goods_flow") ? last : first)?.promise;
        return { widgets: Object.fromEntries(args[0].map(({ code }) => [code, { funnel: { status: "ok", ...FUNNEL }, order_hours: { status: "ok", ...HOURS } }[code] || late])), period: { label: "Uji" } };
    });
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_dashboard");
    await waitFor(".ck-slot svg path");
    expect(".ck-btn.ck-spin").toHaveCount(1); // kartu terakhir masih dihitung
    expect(".ck-busy").toHaveCount(0);

    last.resolve();
    await animationFrame();
    first = Promise.withResolvers();
    last = Promise.withResolvers();
    await click("[aria-label='Muat ulang data']");
    await animationFrame();
    expect(".ck-slot:first-child .ck-busy").toHaveCount(1);
    first.resolve();
    await animationFrame();
    expect(".ck-slot:first-child .ck-busy").toHaveCount(0);
    last.resolve();
});

test("setiap jenis grafik punya tabel angka", () => {
    for (const [name, visual] of Object.entries(VISUALS)) {
        expect(typeof visual.build).toBe("function", { message: name });
        expect(typeof visual.table).toBe("function", { message: name });
    }
});
