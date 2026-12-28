import { registry } from "@web/core/registry";

/** Mengumpulkan permintaan dari semua kolom yang tampil, lalu bertanya sekali ke server. */
export const docLinksService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        let waiting = [];
        async function flush() {
            const batch = waiting;
            waiting = [];
            try {
                const answers = await orm.silent.call("clickerp.doc.link", "resolve", [batch.map(({ item }) => item)]);
                batch.forEach(({ done }, i) => done(answers[i]));
            } catch {
                batch.forEach(({ done }) => done(null)); // tanpa tautan, teksnya tetap terbaca
            }
        }
        return {
            resolve(item) {
                return new Promise((done) => {
                    if (!waiting.length) {
                        setTimeout(flush);
                    }
                    waiting.push({ item, done });
                    if (waiting.length >= 400) {
                        flush();
                    }
                });
            },
        };
    },
};
registry.category("services").add("clickerp_doc_links", docLinksService);
