import { ChatWindow } from "@mail/core/common/chat_window";
import { DiscussContent } from "@mail/core/public_web/discuss_content";
import { DiscussChannel } from "@mail/discuss/core/common/discuss_channel_model";
import { DiscussCommandPalette } from "@mail/discuss/core/public_web/discuss_command_palette";
import { Component, proxy, signal, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { useAutofocus, useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";

patch(DiscussChannel.prototype, {
    setup() {
        super.setup(...arguments);
        /** @type {"employees"|"group"|undefined} dari server, mengikuti bila grupnya diganti */
        this.join_policy = undefined;
    },
});

/** Tanda di kepala percakapan. Hanya channel; percakapan pribadi, grup, dan livechat tidak pernah terbuka untuk semua. */
export class OpenChannelTag extends Component {
    static template = "clickerp_theme.OpenChannelTag";
    props = useProps({ channel: t.any().optional() });

    get text() {
        const channel = this.props.channel;
        if (channel?.channel_type !== "channel" || channel.join_policy !== "employees") {
            return "";
        }
        return channel.group_public_id ? "Terbuka untuk semua karyawan" : "Terbuka untuk semua karyawan dan tamu";
    }
}
Object.assign(DiscussContent.components, { OpenChannelTag });
Object.assign(ChatWindow.components, { OpenChannelTag });

/**
 * Channel baru: pilihan siapa yang boleh bergabung sekaligus tombol pembuatnya, jadi tidak ada channel yang terbuka tanpa disadari
 * dan tidak ada klik tambahan. "Hanya yang diundang" memakai percakapan jenis "group", yang dijaga aturan inti Odoo.
 */
export class NewChannelDialog extends Component {
    static components = { Dialog };
    static template = "clickerp_theme.NewChannelDialog";

    setup() {
        this.props = useProps({ close: t.function(), name: t.string().optional("") });
        this.store = useService("mail.store");
        this.orm = useService("orm");
        this.state = proxy({ name: this.props.name, readonly: false, picking: false, groups: null, group: "", hint: "", busy: false });
        this.nameRef = signal.ref(HTMLInputElement);
        useAutofocus({ ref: this.nameRef });
    }

    onKeydown(ev) {
        if (ev.key === "Enter" && ev.target.type === "text") {
            ev.preventDefault();
            this.state.hint = this.state.name.trim() ? "Pilih dulu siapa yang boleh bergabung." : "Isi nama channelnya dulu.";
        } else {
            this.state.hint = "";
        }
    }

    async pickGroup() {
        this.state.picking = true;
        this.state.groups ??= await this.orm.call("discuss.channel", "get_join_groups", []);
    }

    async create(policy) {
        const name = this.state.name.trim();
        if (!name) {
            this.state.hint = "Isi nama channelnya dulu.";
            return;
        }
        if (policy === "group" && !this.state.group) {
            this.state.hint = "Pilih grupnya dulu.";
            return;
        }
        this.state.busy = true;
        try {
            const [route, params] =
                policy === "invited"
                    ? ["/discuss/create_group", { users_to: [this.store.self_user.id], name }]
                    : [
                          "/discuss/create_channel",
                          {
                              name,
                              group_id: policy === "group" ? Number(this.state.group) : this.store.internalUserGroupId,
                              is_readonly: this.state.readonly,
                          },
                      ];
            const { channel } = await this.store.fetchStoreData(route, params, { requestData: true });
            channel.open({ focus: true, bypassCompact: true });
            this.props.close();
        } finally {
            this.state.busy = false;
        }
    }
}

patch(DiscussCommandPalette.prototype, {
    makeDiscussCommand(channelOrPersona) {
        const command = super.makeDiscussCommand(...arguments);
        if (channelOrPersona === "NEW_CHANNEL") {
            command.action = () => this.dialog.add(NewChannelDialog, { name: this.options.searchValue?.trim() || "" });
        }
        return command;
    },
});
