# Dimas boleh menyambungkan aplikasi AI miliknya (dipakai skrip layar aplikasi-ai.mjs).
env.ref("clickerp_mcp.group_mcp_user").write({"user_ids": [(4, env["res.users"].search([("name", "=like", "Dimas%")], limit=1).id)]})
env.cr.commit()
