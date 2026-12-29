import { expect, test } from "@odoo/hoot";
import { animationFrame, waitUntil } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { defineModels, fields, models, mountView } from "@web/../tests/web_test_helpers";
import { overlaps } from "@clickerp_dashboard/sidebar/button_box_fit";

class Partner extends models.Model {
    name = fields.Char();
    _records = [{ id: 1, name: "Satu" }];
}

defineMailModels();
defineModels([Partner]);

test.tags("desktop");
test("tombol di atas formulir tidak menimpa penunjuk halaman", async () => {
    const buttons = Array.from({ length: 7 }, (_, i) => `<button class="oe_stat_button" name="b${i}" type="object"><div class="o_stat_info">Tombol yang cukup panjang ${i}</div></button>`).join("");
    await mountView({ type: "form", resModel: "partner", resId: 1, resIds: [1], arch: `<form><sheet><div name="button_box">${buttons}</div><field name="name"/></sheet></form>` });
    const box = () => document.querySelector(".o_control_panel .o-form-buttonbox");
    await waitUntil(() => !overlaps(box()));
    await animationFrame();
    expect(overlaps(box())).toBe(false);
    expect(".o_control_panel .o_button_more").toHaveCount(1);
});
