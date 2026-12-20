import { registry } from "@web/core/registry";
import { AiChatDialog } from "@clickerp_ai/chat/ai_chat";

// Tombol "Tanya AI": membuka asisten dengan perintah awal tentang rekaman yang sedang dibuka.
function askAi(env, action) {
    env.services.dialog.add(AiChatDialog, { prompt: action.params?.prompt });
    return { type: "ir.actions.act_window_close" };
}
registry.category("actions").add("clickerp_ai.ask", askAi);
