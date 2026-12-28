import { patch } from "@web/core/utils/patch";
import { BankMatching } from "@clickerp_bank_reconcile/matching";

patch(BankMatching.prototype, {
    /** Uang masuk yang pemiliknya tidak ketemu: buka kasusnya, atau buat bila belum ada. */
    async investigate(line) {
        this.state.error = "";
        try {
            this.action.doAction(await this.orm.call("account.bank.statement.line", "action_money_case", [[line.id]]));
        } catch (e) {
            this.fail(e);
        }
    },
});
