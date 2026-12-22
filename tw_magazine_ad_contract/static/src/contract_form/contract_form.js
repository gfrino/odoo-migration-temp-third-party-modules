import { Component, onWillStart, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "tw.ad.contract";
const TEXT_FIELDS = ["company_name", "street", "zip", "city", "phone", "contact_name", "email"];

/** CHF 1'320 / CHF 1'320.50: like the paper form, Swiss thousands separator. */
export function formatAmount(amount) {
    const value = Math.round((amount || 0) * 100) / 100;
    const [int, dec] = value.toFixed(2).split(".");
    const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, "'");
    return dec === "00" ? grouped : `${grouped}.${dec}`;
}

/** Price per issue: the highest tier reached by the number of issues in the same magazine. */
export function priceFor(format, count) {
    if (!format || count <= 0) {
        return 0;
    }
    let price = format.prices.length ? format.prices[0][1] : 0;
    for (const [minIssues, tierPrice] of format.prices) {
        if (minIssues <= count) {
            price = tierPrice;
        }
    }
    return price;
}

/**
 * «Contratto pubblicità riviste»: the paper form of the publisher, on screen.
 * Client data, format grid with the price list, issues to tick per magazine, totals, then the quotation.
 */
export class AdContractForm extends Component {
    static template = "tw_magazine_ad_contract.ContractForm";
    static path = "contratto-pubblicita";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({
            loading: true,
            saving: false,
            data: null,
            form: null,
            activeFormatId: false,
            suggestions: [],
            showSuggestions: false,
        });
        this.searchTimer = null;
        onWillUnmount(() => clearTimeout(this.searchTimer));
        onWillStart(() => this.load());
    }

    get contractId() {
        const params = this.props.action.params || {};
        return parseInt(params.contract_id || this.props.state?.contract_id) || false;
    }

    async load(contractId = this.contractId) {
        this.state.loading = true;
        const data = await this.orm.call(MODEL, "get_form_data", [contractId || false]);
        this.state.data = data;
        this.state.form = this.makeForm(data, data.contract);
        const firstLine = this.state.form.lines.find((line) => line.format_id);
        this.state.activeFormatId = firstLine ? firstLine.format_id : false;
        this.state.loading = false;
        this.env.config?.setDisplayName?.(data.contract ? data.contract.name : _t("Nuovo contratto pubblicità"));
        this.props.updateActionState?.(data.contract ? { contract_id: String(data.contract.id) } : {});
    }

    makeForm(data, contract) {
        const form = {
            id: false,
            name: "",
            state: "draft",
            partner_id: false,
            partner_name: "",
            user_id: data.defaults.user_id,
            year: data.defaults.year,
            draft_requested: false,
            banner_link: "",
            exclusive_position: false,
            advertorial: false,
            amount_discounted: 0,
            payment_note: "",
            place: data.company.city || "",
            date_signed: data.defaults.date_signed,
            note: "",
            sale_order_id: false,
            sale_order_name: "",
        };
        for (const field of TEXT_FIELDS) {
            form[field] = "";
        }
        Object.assign(form, contract || {});
        const saved = Object.fromEntries(((contract && contract.lines) || []).map((line) => [line.magazine_id, line]));
        form.lines = data.magazines.map((magazine) => ({
            magazine_id: magazine.id,
            format_id: saved[magazine.id]?.format_id || false,
            issue_ids: [...(saved[magazine.id]?.issue_ids || [])],
        }));
        return form;
    }

    // ------------------------------------------------------------------ helpers for the template

    get readonly() {
        return this.state.form.state !== "draft";
    }

    get formatsById() {
        return Object.fromEntries(this.state.data.formats.map((f) => [f.id, f]));
    }

    formatOf(line) {
        return this.formatsById[line.format_id] || null;
    }

    magazineLine(magazineId) {
        return this.state.form.lines.find((line) => line.magazine_id === magazineId);
    }

    lineCount(line) {
        return line.format_id ? line.issue_ids.length : 0;
    }

    lineUnitPrice(line) {
        return priceFor(this.formatOf(line), this.lineCount(line));
    }

    lineTotal(line) {
        return this.lineUnitPrice(line) * this.lineCount(line);
    }

    get issueCount() {
        return this.state.form.lines.reduce((sum, line) => sum + this.lineCount(line), 0);
    }

    get amountList() {
        return this.state.form.lines.reduce((sum, line) => sum + this.lineTotal(line), 0);
    }

    get amountFinal() {
        return this.state.form.amount_discounted || this.amountList;
    }

    /** Tier (1, 3, 6, 11…) a magazine line falls in: highlighted in the price table. */
    tierOf(line) {
        const count = this.lineCount(line);
        let reached = null;
        for (const tier of this.state.data.tiers) {
            if (tier <= count) {
                reached = tier;
            }
        }
        return count ? reached ?? this.state.data.tiers[0] : null;
    }

    isCellUsed(format, tier) {
        return this.state.form.lines.some((line) => line.format_id === format.id && this.tierOf(line) === tier);
    }

    tierPrice(format, tier) {
        const price = format.prices.find(([minIssues]) => minIssues === tier);
        return price ? formatAmount(price[1]) : "–";
    }

    isFormatUsed(format) {
        return this.state.form.lines.some((line) => line.format_id === format.id && line.issue_ids.length);
    }

    previewStyle(format) {
        const [left, top, width, height] = format.box;
        return `left:${left}%;top:${top}%;width:${width}%;height:${height}%;`;
    }

    issueLabel(issue) {
        return `${issue.name} ${String(this.state.form.year).slice(-2)}`;
    }

    joinParts(parts, separator) {
        return parts.filter((part) => part).join(separator);
    }

    get companyLine() {
        const c = this.state.data.company;
        return this.joinParts(
            [c.name, c.street, this.joinParts([c.zip, c.city], " "), c.phone && `Tel. ${c.phone}`, c.email, c.website],
            " | "
        );
    }

    fmt(amount) {
        return formatAmount(amount);
    }

    // ------------------------------------------------------------------ editing

    setField(field, ev) {
        this.state.form[field] = ev.target.value;
    }

    setUser(ev) {
        this.state.form.user_id = parseInt(ev.target.value) || false;
    }

    setBool(field, ev) {
        this.state.form[field] = ev.target.checked;
    }

    setDiscount(ev) {
        const value = parseFloat(String(ev.target.value).replace(/['\s]/g, "").replace(",", "."));
        this.state.form.amount_discounted = value > 0 ? value : 0;
    }

    setYear(delta) {
        this.state.form.year = Number(this.state.form.year) + delta;
    }

    pickFormat(format) {
        if (this.readonly) {
            return;
        }
        this.state.activeFormatId = format.id;
    }

    setLineFormat(line, ev) {
        const formatId = parseInt(ev.target.value) || false;
        line.format_id = formatId;
        if (!formatId) {
            line.issue_ids.splice(0);
        } else {
            this.state.activeFormatId = formatId;
        }
    }

    toggleIssue(line, issue) {
        if (this.readonly) {
            return;
        }
        const index = line.issue_ids.indexOf(issue.id);
        if (index >= 0) {
            line.issue_ids.splice(index, 1);
            return;
        }
        if (!line.format_id) {
            if (!this.state.activeFormatId) {
                this.notification.add(_t("Scegli prima il formato: tocca una delle caselle A–M qui sopra."), { type: "warning" });
                return;
            }
            line.format_id = this.state.activeFormatId;
        }
        line.issue_ids.push(issue.id);
    }

    toggleAllIssues(line, magazine) {
        if (this.readonly) {
            return;
        }
        if (line.issue_ids.length === magazine.issues.length) {
            line.issue_ids.splice(0);
            return;
        }
        if (!line.format_id) {
            if (!this.state.activeFormatId) {
                this.notification.add(_t("Scegli prima il formato: tocca una delle caselle A–M qui sopra."), { type: "warning" });
                return;
            }
            line.format_id = this.state.activeFormatId;
        }
        line.issue_ids.splice(0, line.issue_ids.length, ...magazine.issues.map((issue) => issue.id));
    }

    // ------------------------------------------------------------------ client search

    onCompanyInput(ev) {
        const value = ev.target.value;
        this.state.form.company_name = value;
        if (this.state.form.partner_id && value !== this.state.form.partner_name) {
            this.state.form.partner_id = false;
            this.state.form.partner_name = "";
        }
        clearTimeout(this.searchTimer);
        if (value.trim().length < 2) {
            this.state.suggestions = [];
            this.state.showSuggestions = false;
            return;
        }
        this.searchTimer = setTimeout(async () => {
            const suggestions = await this.orm.call(MODEL, "search_partners", [value]);
            if (this.state.form.company_name === value) {
                this.state.suggestions = suggestions;
                this.state.showSuggestions = suggestions.length > 0;
            }
        }, 250);
    }

    onCompanyBlur() {
        // Leave time for a click on a suggestion.
        setTimeout(() => (this.state.showSuggestions = false), 200);
    }

    pickPartner(partner) {
        const form = this.state.form;
        form.partner_id = partner.id;
        form.partner_name = partner.company_name;
        for (const field of TEXT_FIELDS) {
            form[field] = partner[field] || form[field] || "";
        }
        form.company_name = partner.company_name;
        this.state.showSuggestions = false;
    }

    clearPartner() {
        this.state.form.partner_id = false;
        this.state.form.partner_name = "";
    }

    // ------------------------------------------------------------------ save

    values() {
        const form = this.state.form;
        return {
            ...form,
            lines: form.lines
                .filter((line) => line.format_id && line.issue_ids.length)
                .map((line) => ({ magazine_id: line.magazine_id, format_id: line.format_id, issue_ids: [...line.issue_ids] })),
        };
    }

    validate() {
        if (!this.state.form.company_name.trim()) {
            this.notification.add(_t("Scrivi il nome dell'azienda."), { type: "warning" });
            return false;
        }
        return true;
    }

    async save() {
        if (!this.validate()) {
            return;
        }
        this.state.saving = true;
        try {
            const saved = await this.orm.call(MODEL, "save_from_form", [this.values()]);
            await this.load(saved.id);
            this.notification.add(_t("Contratto %s salvato.", saved.name), { type: "success" });
        } finally {
            this.state.saving = false;
        }
    }

    async createQuotation() {
        if (!this.validate()) {
            return;
        }
        if (!this.issueCount) {
            this.notification.add(_t("Spunta almeno un'uscita in una rivista."), { type: "warning" });
            return;
        }
        this.state.saving = true;
        try {
            const action = await this.orm.call(MODEL, "save_and_quote", [this.values()]);
            await this.action.doAction(action);
        } finally {
            this.state.saving = false;
        }
    }

    openOrder() {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "sale.order",
            res_id: this.state.form.sale_order_id,
            views: [[false, "form"]],
        });
    }

    async newContract() {
        this.props.updateActionState?.({});
        await this.load(false);
    }

    openList() {
        this.action.doAction("tw_magazine_ad_contract.action_ad_contract");
    }
}

registry.category("actions").add("tw_magazine_ad_contract.contract_form", AdContractForm);
