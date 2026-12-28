import { expect, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-mock";
import { contains, getService, mountWithCleanup, patchWithCleanup } from "@web/../tests/web_test_helpers";
import { browser } from "@web/core/browser/browser";
import { WebClient } from "@web/webclient/webclient";

const ACTION = {
    type: "ir.actions.client",
    tag: "clickerp_copy_package",
    params: { html: "<h1>Judul</h1>", text: "JUDUL\nJudul", message: "Tempel di editor website." },
};

test("paket terbit disalin sebagai HTML dan teks sekaligus", async () => {
    let item;
    patchWithCleanup(browser.navigator.clipboard, {
        async write([value]) {
            item = value;
        },
    });
    await mountWithCleanup(WebClient);
    await getService("action").doAction(ACTION);
    await animationFrame();
    expect(await (await item.getType("text/html")).text()).toBe("<h1>Judul</h1>");
    expect(await (await item.getType("text/plain")).text()).toBe("JUDUL\nJudul");
    expect(".o_notification_content").toHaveText("Tempel di editor website.");
});

test("bila peramban menolak, tersedia tombol untuk menyalin sekali lagi", async () => {
    let attempts = 0;
    patchWithCleanup(browser.navigator.clipboard, {
        async write() {
            if (++attempts === 1) {
                throw new Error("NotAllowedError");
            }
        },
    });
    await mountWithCleanup(WebClient);
    await getService("action").doAction(ACTION);
    await animationFrame();
    await contains(".o_notification button:contains('Salin Sekarang')").click();
    await animationFrame();
    expect(attempts).toBe(2);
    expect(".o_notification_content:contains('Tempel di editor website.')").toHaveCount(1);
});
