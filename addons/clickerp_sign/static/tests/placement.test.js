import { describe, expect, test } from "@odoo/hoot";
import { animationFrame, manuallyDispatchProgrammaticEvent, queryFirst, queryOne, waitFor } from "@odoo/hoot-dom";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { clickSave, contains, defineModels, fields, models, mountView, onRpc, patchWithCleanup } from "@web/../tests/web_test_helpers";
import { assets } from "@web/core/assets";
import { SignPlacement } from "@clickerp_sign/placement/placement";
import { boxAt, moveBox, resizeBox, toPercent } from "@clickerp_sign/placement/placement_math";

describe("hitungan letak", () => {
    const box = { x: 10, y: 20, w: 30, h: 10 };

    test("piksel menjadi persen halaman yang terlihat", () => {
        expect(toPercent(150, 600)).toBe(25);
        expect(toPercent(150, 0)).toBe(0);
    });
    test("bidang tidak keluar dari halaman", () => {
        expect(moveBox(box, 5.129, -3)).toEqual({ x: 15.13, y: 17, w: 30, h: 10 });
        expect(moveBox(box, 500, 500)).toEqual({ x: 70, y: 90, w: 30, h: 10 });
        expect(moveBox(box, -500, -500)).toEqual({ x: 0, y: 0, w: 30, h: 10 });
    });
    test("ukurannya tidak melewati tepi dan tidak hilang", () => {
        expect(resizeBox(box, 500, 500)).toEqual({ x: 10, y: 20, w: 90, h: 80 });
        expect(resizeBox(box, -500, -500)).toEqual({ x: 10, y: 20, w: 1, h: 1 });
    });
    test("bidang baru berpusat di titik yang diklik", () => {
        expect(boxAt("signature", 50, 50)).toEqual({ x: 37.5, y: 46, w: 25, h: 8 });
        expect(boxAt("signature", 99, 99)).toEqual({ x: 75, y: 92, w: 25, h: 8 });
    });
});

class Role extends models.Model {
    _name = "clickerp.sign.role";

    name = fields.Char();
    color = fields.Integer();
    _records = [
        { id: 1, name: "Perusahaan", color: 5 },
        { id: 2, name: "Karyawan", color: 4 },
    ];
}
class Item extends models.Model {
    _name = "clickerp.sign.item";

    template_id = fields.Many2one({ relation: "clickerp.sign.template" });
    name = fields.Char();
    type = fields.Selection({ selection: [["signature", "Tanda Tangan"], ["text", "Teks"]], default: "signature" });
    role_id = fields.Many2one({ relation: "clickerp.sign.role" });
    page = fields.Integer({ default: 1 });
    pos_x = fields.Float();
    pos_y = fields.Float();
    width = fields.Float();
    height = fields.Float();
    _records = [
        { id: 1, template_id: 1, name: "TTD", role_id: 2, page: 1, pos_x: 10, pos_y: 20, width: 30, height: 10 },
        { id: 2, template_id: 1, name: "Paraf", role_id: 1, page: 2, pos_x: 10, pos_y: 20, width: 30, height: 10 },
    ];
}
class Template extends models.Model {
    _name = "clickerp.sign.template";

    datas = fields.Binary();
    used = fields.Boolean();
    item_ids = fields.One2many({ relation: "clickerp.sign.item", relation_field: "template_id" });
    _records = [{ id: 1, datas: "x", used: false, item_ids: [1, 2] }];
}
defineMailModels();
defineModels([Role, Item, Template]);

const ARCH = `<form><field name="datas" invisible="1"/><field name="used" invisible="1"/><widget name="clickerp_sign_placement" readonly="used"/>
    <field name="item_ids" readonly="used"><list editable="bottom"><field name="name"/><field name="type"/><field name="role_id"/><field name="page"/>
    <field name="pos_x"/><field name="pos_y"/><field name="width"/><field name="height"/></list></field></form>`;

/** Halamannya 400 x 500 piksel; isi PDF-nya diuji terpisah, di sini cukup bidangnya. */
async function open(used = false) {
    Template._records[0].used = used;
    patchWithCleanup(SignPlacement.prototype, {
        async open() {
            Object.assign(this.state, { pages: 2, loading: false });
            this.pdf = { destroy() {} };
        },
        async draw(number) {
            this.state.page = number;
        },
    });
    await mountView({ type: "form", resModel: "clickerp.sign.template", resId: 1, arch: ARCH });
    await waitFor(".o_sign_box");
    Object.assign(queryOne(".o_sign_sheet").style, { width: "400px", height: "500px", border: "0" });
}
async function drag(selector, dx, dy) {
    const target = queryFirst(selector);
    const { left, top } = target.getBoundingClientRect();
    const fire = (type, x, y) => manuallyDispatchProgrammaticEvent(target, type, { clientX: x, clientY: y, pointerId: 1, button: 0, bubbles: true });
    await fire("pointerdown", left + 1, top + 1);
    await fire("pointermove", left + 1 + dx, top + 1 + dy);
    await fire("pointerup", left + 1 + dx, top + 1 + dy);
    await animationFrame();
}
const catchSave = () => onRpc("clickerp.sign.template", "web_save", ({ args }) => expect.step(args[1].item_ids));

test("geser lalu simpan", async () => {
    catchSave();
    await open();
    await drag(".o_sign_box", 40, 50);
    await clickSave();
    expect.verifySteps([[[1, 1, { pos_x: 20, pos_y: 30, width: 30, height: 10 }]]]);
});

test("pojoknya mengubah ukuran, bukan letak", async () => {
    catchSave();
    await open();
    await drag(".o_sign_grip", 40, 50);
    await clickSave();
    expect.verifySteps([[[1, 1, { pos_x: 10, pos_y: 20, width: 40, height: 20 }]]]);
});

test("klik halaman kedua menambah bidang di halaman itu", async () => {
    onRpc("clickerp.sign.template", "web_save", ({ args }) => {
        const [, , vals] = args[1].item_ids.find(([command]) => command === 0);
        expect.step([vals.type, vals.role_id, vals.page, Math.round(vals.pos_x), Math.round(vals.pos_y)]);
    });
    await open();
    await contains(".o_sign_next").click();
    const { left, top } = queryOne(".o_sign_layer").getBoundingClientRect();
    await manuallyDispatchProgrammaticEvent(queryOne(".o_sign_layer"), "click", { clientX: left + 200, clientY: top + 250, bubbles: true });
    await animationFrame();
    expect(".o_sign_box").toHaveCount(2);
    await clickSave();
    expect.verifySteps([["signature", 1, 2, 38, 46]]);
});

test("templat yang sudah dipakai hanya bisa dilihat", async () => {
    await open(true);
    expect(".o_sign_grip").toHaveCount(0);
    expect(".o_sign_type").toHaveCount(0);
    await drag(".o_sign_box", 40, 50);
    expect(queryOne(".o_sign_box").style.left).toBe("10%");
});

test("halaman tergambar walau PDF-nya siap sebelum formulirnya terpasang", async () => {
    Template._records[0].used = false;
    const page = { getViewport: ({ scale }) => ({ width: 400 * scale, height: 500 * scale }), render: () => ({ promise: Promise.resolve() }) };
    const pdf = { numPages: 2, destroy() {}, getPage: async () => page };
    patchWithCleanup(assets, { loadJS: async () => {} });
    patchWithCleanup(globalThis, { pdfjsLib: { GlobalWorkerOptions: { workerSrc: "x" }, getDocument: () => ({ promise: Promise.resolve(pdf) }) } });
    await mountView({ type: "form", resModel: "clickerp.sign.template", resId: 1, arch: ARCH });
    await waitFor(".o_sign_box");
    await animationFrame();
    expect(".o_sign_sheet").not.toHaveClass("opacity-50");
    const { width, height } = queryOne(".o_sign_sheet canvas");
    expect(Math.round((height / width) * 100)).toBe(125);
});

test("peran yang dipilih dipakai bidang baru", async () => {
    onRpc("clickerp.sign.template", "web_save", ({ args }) => expect.step(args[1].item_ids.find(([command]) => command === 0)[2].role_id));
    await open();
    await contains(".o_sign_role").select("2");
    const { left, top } = queryOne(".o_sign_layer").getBoundingClientRect();
    await manuallyDispatchProgrammaticEvent(queryOne(".o_sign_layer"), "click", { clientX: left + 200, clientY: top + 400, bubbles: true });
    await animationFrame();
    await clickSave();
    expect.verifySteps([2]);
});
