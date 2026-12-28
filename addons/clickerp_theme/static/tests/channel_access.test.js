import { click, contains, defineMailModels, insertText, openDiscuss, start, startServer, triggerHotkey } from "@mail/../tests/mail_test_helpers";
import { expect, test } from "@odoo/hoot";
import { getService, onRpc } from "@web/../tests/web_test_helpers";
import { OpenChannelTag } from "@clickerp_theme/discuss/channel_access";

defineMailModels();

async function openDialog(name) {
    await openDiscuss();
    await triggerHotkey("control+k");
    await insertText(".o_command_palette_search input[placeholder='Search conversations']", name);
    await click(".o-mail-DiscussCommand-createChannel, a:has(:text('Create Channel'))");
    await contains(".clickerp_new_channel");
}

test.tags("desktop");
test("channel baru menanyakan siapa yang boleh bergabung, dan satu pilihan langsung membuatnya", async () => {
    const pyEnv = await startServer();
    await start();
    await openDialog("rahasia");
    await triggerHotkey("Enter");
    await contains(".clickerp_new_channel [role='alert']:text('Pilih dulu siapa yang boleh bergabung.')");
    expect(pyEnv["discuss.channel"].search([["name", "=", "rahasia"]])).toHaveLength(0);
    await click(".clickerp_new_channel [data-join='invited']");
    await contains(".clickerp_new_channel", { count: 0 });
    const [id] = pyEnv["discuss.channel"].search([["name", "=", "rahasia"]]);
    expect(pyEnv["discuss.channel"].browse(id)[0].channel_type).toBe("group");
    await contains(".clickerp_open_channel", { count: 0 });
});

test.tags("desktop");
test("grup tertentu dipilih dari daftar grup pengguna", async () => {
    const pyEnv = await startServer();
    const groupId = pyEnv["res.groups"].create({ name: "Pimpinan" });
    onRpc("discuss.channel", "get_join_groups", () => [{ id: groupId, name: "Peran / Pimpinan", count: 3 }]);
    await start();
    await openDialog("pimpinan");
    await click(".clickerp_new_channel [data-join='group']");
    await contains(".clickerp_new_channel option", { count: 2 });
    await click(".clickerp_new_channel [data-join='group_confirm']");
    await contains(".clickerp_new_channel [role='alert']:text('Pilih grupnya dulu.')");
});

test.tags("desktop");
test("tanda terbuka hanya untuk channel yang bisa dibuka semua karyawan", async () => {
    const pyEnv = await startServer();
    const id = pyEnv["discuss.channel"].create({ name: "Umum", channel_type: "channel" });
    await start();
    await openDiscuss(id);
    await contains(".o-mail-DiscussContent-threadName");
    await contains(".clickerp_open_channel", { count: 0 }); // server belum menyebut aksesnya
    const channel = getService("mail.store")["discuss.channel"].get(id);
    channel.join_policy = "employees";
    await contains(".o-mail-DiscussContent-header .clickerp_open_channel");
    channel.join_policy = "group";
    await contains(".clickerp_open_channel", { count: 0 });
});

test("percakapan pribadi dan grup tidak pernah diberi tanda", () => {
    const text = (channel) => Object.getOwnPropertyDescriptor(OpenChannelTag.prototype, "text").get.call({ props: { channel } });
    expect(text({ channel_type: "chat", join_policy: "employees" })).toBe("");
    expect(text({ channel_type: "group" })).toBe("");
    expect(text(undefined)).toBe("");
    expect(text({ channel_type: "channel", join_policy: "employees", group_public_id: {} })).toBe("Terbuka untuk semua karyawan");
});
