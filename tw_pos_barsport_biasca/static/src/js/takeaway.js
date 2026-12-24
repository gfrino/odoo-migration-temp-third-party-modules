/**
 * L'Aperitivo Biasca: takeaway («ASPORTO») without a table.
 *
 * - Top bar key «ASPORTO»: starts a takeaway order (or turns the empty order on
 *   screen into one) with the takeaway preset, so its pricelist (-10%) applies.
 * - A takeaway order without a table gets a tab name («Asporto 012»): Odoo then
 *   treats it like a named tab, not a «Vendita diretta», and shows «Ordine».
 *   The same happens when the takeaway preset is chosen with Odoo's own button.
 * - An order without a table sends its unsent lines to the kitchen printers
 *   before it is paid (Pagamento, Contanti, Carta): in restaurant mode Odoo
 *   never sends them at payment, so a paid takeaway never reached the kitchen.
 *
 * The takeaway preset is the register's preset whose name contains «asporto».
 */
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";

const TAKEAWAY_WORD = "asporto";

function isTakeawayPreset(preset) {
    return Boolean(preset?.name?.toLowerCase().includes(TAKEAWAY_WORD));
}

function takeawayName(order) {
    // tracking_number = till prefix + 3 digits («11001»): the 3 digits are enough
    const number = String(order.tracking_number || "").slice(-3) || order.pos_reference || "";
    return `${_t("Asporto")} ${number}`.trim();
}

patch(PosOrder.prototype, {
    setPreset(preset) {
        const result = super.setPreset(...arguments);
        if (
            this.config.module_pos_restaurant &&
            isTakeawayPreset(preset) &&
            !this.table_id &&
            !this.floating_order_name &&
            this.state === "draft"
        ) {
            this.floating_order_name = takeawayName(this);
        }
        return result;
    },
});

patch(PosStore.prototype, {
    get twTakeawayPreset() {
        if (!this.config.use_presets) {
            return null;
        }
        const presets = this.config.available_preset_ids?.length
            ? this.config.available_preset_ids
            : this.models["pos.preset"].getAll();
        return presets.find((preset) => isTakeawayPreset(preset)) || null;
    },

    twIsTakeaway(order = this.getOrder()) {
        return Boolean(order && isTakeawayPreset(order.preset_id));
    },

    async twStartTakeaway() {
        const preset = this.twTakeawayPreset;
        if (!preset) {
            this.notification.add(_t("Nessun preset «Asporto» su questa cassa."), {
                type: "warning",
            });
            return;
        }
        let order = this.getOrder();
        const reuse =
            order &&
            order.state === "draft" &&
            !order.finalized &&
            !order.isRefund &&
            !order.table_id &&
            order.isEmpty();
        if (!reuse) {
            // Leaving a table: its unsent lines go to the kitchen, as when going back to the plan.
            this.twAutoSendToKitchen?.(order);
            order = this.addNewOrder({ preset_id: preset });
        }
        await this.selectPreset(preset, order);
        if (!order.floating_order_name) {
            order.floating_order_name = takeawayName(order);
        }
        if (this.router.state.current !== "ProductScreen") {
            this.navigate("ProductScreen", { orderUuid: order.uuid });
        }
    },

    async twSendBeforePayment(order = this.getOrder()) {
        if (!order || order.table_id || !this.twAutoSendToKitchen) {
            return;
        }
        const promise = this.twAutoSendToKitchen(order);
        if (promise) {
            await promise;
        }
    },

    async pay() {
        await this.twSendBeforePayment();
        return await super.pay(...arguments);
    },

    async validateOrderFast() {
        await this.twSendBeforePayment();
        return await super.validateOrderFast(...arguments);
    },
});

patch(Navbar.prototype, {
    get twShowTakeaway() {
        return Boolean(this.pos.config.module_pos_restaurant && this.pos.twTakeawayPreset);
    },
    /** Key label = the takeaway preset's name («ASPORTO -2.- CHF»): rename the preset to change it. */
    get twTakeawayLabel() {
        return (this.pos.twTakeawayPreset?.name || _t("Asporto")).toUpperCase();
    },
});
