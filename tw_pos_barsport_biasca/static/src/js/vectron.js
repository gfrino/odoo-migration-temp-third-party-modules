/** L'Aperitivo Biasca: Vectron-style till (category groups, colored keys). */
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";
import { onMounted } from "@odoo/owl";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { CategorySelector } from "@point_of_sale/app/components/category_selector/category_selector";
import { ProductCard } from "@point_of_sale/app/components/product_card/product_card";

function availableIds(config) {
    const ids = (config.limit_categories && config.iface_available_categ_ids) || [];
    return new Set(ids.map((c) => c.id));
}

function isVisible(config, category) {
    const ids = availableIds(config);
    return (!ids.size || ids.has(category.id)) && category.hasProductsToShow;
}

function sortBySequence(categories) {
    return [...categories].sort((a, b) => a.sequence - b.sequence || a.id - b.id);
}

function firstTab(config, root) {
    return sortBySequence(root.child_ids || []).find((c) => isVisible(config, c));
}

patch(PosStore.prototype, {
    setSelectedCategory(categoryId) {
        const category = categoryId ? this.models["pos.category"].get(categoryId) : null;
        if (category && !category.parent_id && category.child_ids?.length) {
            // Group key (BEVANDE / CUCINA): open its first tab, one tab at a time.
            const tab = firstTab(this.config, category);
            if (tab) {
                this.selectedCategory = tab;
                return;
            }
        }
        if (category && category.parent_id && category.id === this.selectedCategory?.id) {
            // Tapping the open tab again keeps it open.
            return;
        }
        return super.setSelectedCategory(...arguments);
    },
});

patch(CategorySelector.prototype, {
    setup() {
        super.setup(...arguments);
        onMounted(() => {
            if (!this.pos.selectedCategory?.id && !this.pos.searchProductWord?.trim()) {
                const root = this.twRoots()[0];
                if (root) {
                    this.pos.setSelectedCategory(root.id);
                }
            }
        });
    },
    twRoots() {
        let categories = this.pos.models["pos.category"].getAll();
        return sortBySequence(categories.filter((c) => !c.parent_id && isVisible(this.pos.config, c)));
    },
    twActiveRoot() {
        const selected = this.pos.selectedCategory;
        if (!selected?.id) {
            return null;
        }
        return selected.parent_id ? selected.allParents.at(-1) : selected;
    },
    twTabs() {
        const root = this.twActiveRoot();
        if (!root) {
            return [];
        }
        return sortBySequence(root.child_ids || []).filter((c) => isVisible(this.pos.config, c));
    },
    twIsOpen(category) {
        return this.pos.selectedCategory?.id === category.id;
    },
});

const OPEN_PRICE_PREFIX = "prezzo libero";

// Keys that get a picture on the card, matched by the start of the product name.
const ICON_KEYS = [{ prefix: "pizza piccola", icon: "pizza-small" }];

patch(ProductCard.prototype, {
    /** Category label of a «Prezzo libero <Categoria>» key, or "" for other products. */
    get twOpenPrice() {
        const name = (this.props.product?.name || this.props.name || "").trim();
        if (!name.toLowerCase().startsWith(OPEN_PRICE_PREFIX)) {
            return "";
        }
        return name.slice(OPEN_PRICE_PREFIX.length).trim() || " ";
    },
    /** Icon key of the product ("pizza-small"…), or "" when the key has no picture. */
    get twIcon() {
        const name = (this.props.product?.name || this.props.name || "").trim().toLowerCase();
        return ICON_KEYS.find((key) => name.startsWith(key.prefix))?.icon || "";
    },
    get twColor() {
        const product = this.props.product;
        const category = product?.pos_categ_ids?.[0];
        return category?.color ?? this.props.color ?? 0;
    },
    get twPrice() {
        const product = this.props.product;
        if (this.props.isComboPopup || !product || this.twOpenPrice || !product.list_price) {
            return "";
        }
        try {
            return product.displayPriceUnit;
        } catch {
            return "";
        }
    },
});

// ---------- Orders screen: "Refund all" fills every refundable line at full quantity ----------
patch(TicketScreen.prototype, {
    twRefundableLines(order) {
        return (order?.lines || []).filter((line) => {
            if (line.combo_parent_id) {
                return false; // combo children follow their parent
            }
            const detail = line.order_id?.uiState?.lineToRefund?.[line.uuid];
            return !detail?.destinationOrder && line.qty - line.refundedQty > 0;
        });
    },
    twCanRefundAll() {
        const order = this.getSelectedOrder();
        return Boolean(order?.finalized && this.twRefundableLines(order).length);
    },
    twRefundAll() {
        const order = this.getSelectedOrder();
        if (!order?.finalized) {
            return;
        }
        // Same rule as tw_pos_refund_access (when installed): refunds are reserved.
        if ("twPosCanRefund" in this.pos && !this.pos.twPosCanRefund) {
            this.dialog.add(AlertDialog, {
                title: _t("Storno riservato"),
                body: _t("Chiedi a un operatore autorizzato o a un amministratore del POS."),
            });
            return;
        }
        for (const line of this.twRefundableLines(order)) {
            const refundable = line.qty - line.refundedQty;
            const detail = this.getToRefundDetail(line);
            detail.qty = refundable;
            for (const comboLine of line.combo_line_ids || []) {
                this.getToRefundDetail(comboLine).qty = (comboLine.qty / line.qty) * refundable;
            }
        }
        this.numberBuffer.reset();
    },
});
