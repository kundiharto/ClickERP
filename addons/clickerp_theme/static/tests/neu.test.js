import { expect, test } from "@odoo/hoot";
import { animationFrame, click } from "@odoo/hoot-dom";
import { Component, proxy, xml } from "@odoo/owl";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { mountWithCleanup, patchWithCleanup } from "@web/../tests/web_test_helpers";
import { location } from "@web/core/browser/browser";
import { cookie } from "@web/core/browser/cookie";
import { ThemeButton } from "@clickerp_theme/theme/theme_button";
import { useNeu } from "@clickerp_theme/theme/neu";

defineMailModels();

class Layar extends Component {
    static template = xml`<div class="layar"/>`;
    setup() {
        useNeu();
    }
}

class Meja extends Component {
    static template = xml`<Layar t-if="this.state.a"/><Layar t-if="this.state.b"/>`;
    static components = { Layar };
    state = proxy({ a: true, b: true });
}

test("warna grafik khusus hanya selama layarnya terbuka, juga saat dua layar bertumpuk", async () => {
    const meja = await mountWithCleanup(Meja);
    expect(document.body).toHaveClass("ck-neu-on");
    meja.state.a = false;
    await animationFrame();
    expect(document.body).toHaveClass("ck-neu-on");
    meja.state.b = false;
    await animationFrame();
    expect(document.body).not.toHaveClass("ck-neu-on");
});

test("tombol tema mengganti terang dan gelap sekali klik", async () => {
    cookie.set("color_scheme", "light");
    patchWithCleanup(location, {
        reload() {
            expect.step("muat ulang");
        },
    });
    await mountWithCleanup(ThemeButton);
    expect(".ck-theme-button").toHaveAttribute("aria-label", "Ganti ke tema gelap");
    await click(".ck-theme-button");
    expect(cookie.get("color_scheme")).toBe("dark");
    expect.verifySteps(["muat ulang"]);
});
