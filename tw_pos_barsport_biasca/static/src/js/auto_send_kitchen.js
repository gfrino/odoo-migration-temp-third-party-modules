/**
 * L'Aperitivo Biasca: unsent lines go to the kitchen printers by themselves.
 *
 * When the waiter leaves a table (back to the floor plan, another table,
 * another order, the orders list), the lines not yet sent are sent exactly
 * as the «Ordine» button does (sendOrderInPreparationUpdateLastChange), so
 * nobody has to press it. Each order is sent once at a time; printer or
 * network errors never stop the navigation.
 */
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { logPosMessage } from "@point_of_sale/app/utils/pretty_console_log";

// Screens where leaving the order must NOT send it (lines are being moved).
const NO_AUTO_SEND_SCREENS = ["SplitBillScreen"];
// Navigations that mean "the waiter left this table".
const LEAVE_SCREENS = ["FloorScreen", "TicketScreen"];
// unsetTable waits at most this long for the send before syncing.
const MAX_WAIT_MS = 8000;

patch(PosStore.prototype, {
    twNeedsKitchenSend(order) {
        if (!order || !this.config.module_pos_restaurant) {
            return false;
        }
        if (order.finalized || order.state !== "draft" || order.isRefund) {
            return false;
        }
        if (this.isOrderTransferMode || this.twTransferDepth) {
            return false;
        }
        if (NO_AUTO_SEND_SCREENS.includes(this.router?.state?.current)) {
            return false;
        }
        if (order.uiState?.twKitchenSending) {
            return false;
        }
        // Same condition that shows the «Ordine» button.
        return this.getCategoryCount(order).length > 0;
    },

    twAutoSendToKitchen(order) {
        if (!this.twNeedsKitchenSend(order)) {
            return;
        }
        order.uiState.twKitchenSending = true;
        // The synchronous start runs while `order` is still the current one.
        const promise = (async () => {
            try {
                await this.sendOrderInPreparationUpdateLastChange(order);
                this.addPendingOrder([order.id]);
            } catch (error) {
                logPosMessage(
                    "Store",
                    "twAutoSendToKitchen",
                    "Automatic send to the kitchen failed",
                    "#ff6f00",
                    [error]
                );
                this.notification.add(
                    _t(
                        "Ordine %s NON inviato in cucina. Riapri il tavolo e premi «Ordine».",
                        order.getName()
                    ),
                    { type: "danger", sticky: true }
                );
            } finally {
                order.uiState.twKitchenSending = false;
            }
        })();
        this.twKitchenSendPromise = promise;
        return promise;
    },

    navigate(routeName, routeParams = {}) {
        if (LEAVE_SCREENS.includes(routeName)) {
            this.twAutoSendToKitchen(this.getOrder());
        }
        return super.navigate(...arguments);
    },

    setOrder(order) {
        const previous = this.getOrder();
        if (previous && previous.uuid !== order?.uuid) {
            this.twAutoSendToKitchen(previous);
        }
        return super.setOrder(...arguments);
    },

    async unsetTable() {
        // Let the send update the order before the floor plan syncs it.
        const pending = this.twKitchenSendPromise;
        if (pending) {
            await Promise.race([
                pending,
                new Promise((resolve) => setTimeout(resolve, MAX_WAIT_MS)),
            ]);
        }
        return await super.unsetTable(...arguments);
    },

    async transferOrder() {
        this.twTransferDepth = (this.twTransferDepth || 0) + 1;
        try {
            return await super.transferOrder(...arguments);
        } finally {
            this.twTransferDepth--;
        }
    },

    async mergeTableOrders() {
        this.twTransferDepth = (this.twTransferDepth || 0) + 1;
        try {
            return await super.mergeTableOrders(...arguments);
        } finally {
            this.twTransferDepth--;
        }
    },
});
