import { expect, test } from "@odoo/hoot";
import { animationFrame, queryAll, waitFor, waitUntil } from "@odoo/hoot-dom";
import { Component, xml } from "@odoo/owl";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, getService, models, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { registry } from "@web/core/registry";
import { WebClient } from "@web/webclient/webclient";

class Insight extends models.Model {
    _name = "clickerp.insight";
}

defineMailModels();
defineModels([Insight]);

class LayarPenuh extends Component {
    static template = xml`<div class="layar_penuh">Layar penuh</div>`;
    static target = "fullscreen";
}

test.tags("desktop");
test("beranda tetap tampil sepulang dari layar penuh", async () => {
    registry.category("actions").add("uji_layar_penuh", LayarPenuh);
    onRpc("clickerp.dashboard", "get_layout", () => new Promise(() => {})); // isi kartu tidak diuji di sini
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], count: 0, counts: {} }));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    await mountWithCleanup(WebClient);

    await getService("action").doAction("clickerp_dashboard");
    await animationFrame();
    expect(".o_main_navbar .ck-search").toHaveCount(1);
    expect(".ck-page .ck-search").toHaveCount(0);

    await getService("action").doAction("uji_layar_penuh");
    await animationFrame();
    expect(".layar_penuh").toHaveCount(1);
    expect(".o_main_navbar").toHaveCount(0);

    await getService("action").doAction("clickerp_dashboard");
    await waitFor(".o_main_navbar .ck-search");
    expect(".ck-dashboard").toHaveCount(1);
    expect(".o_main_navbar .ck-greeting").toHaveCount(1);
    expect(".ck-page .ck-search").toHaveCount(0);
});

test("kartu tampil sebelum datanya datang", async () => {
    const layout = { view: "all", views: [], cards: ["uji"], hidden: [], arranged: false, kpis: ["uji"], series: [], splits: [], lists: [], focus: [], periods: [], scope: "", currency: {}, widgets: { uji: { label: "Uji", icon: "circle-help", source: "Uji", color: "violet" } } };
    onRpc("clickerp.dashboard", "get_layout", () => layout);
    onRpc("clickerp.dashboard", "get_data", () => new Promise(() => {}));
    onRpc("clickerp.dashboard", "get_badges", () => ({}));
    onRpc("clickerp.insight", "get_feed", () => ({ items: [], counts: {} }));
    await mountWithCleanup(WebClient);
    await getService("action").doAction("clickerp_dashboard");
    await waitUntil(() => queryAll(".ck-page .ck-kpi .ck-skeleton").length === 1); // sebelum susunannya datang ada lima kerangka
    expect(".ck-page .ck-kpi .ck-skeleton").toHaveCount(1);
});
