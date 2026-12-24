/**
 * L'Aperitivo Biasca: equal dishes stay on separate lines.
 *
 * Variations («Pizza piccola», «Cipolla -») are products of their own that belong
 * to the dish rung up just before them. Odoo adds a product already on the order to
 * its existing line: two «Pizza giorno» became «2 x Pizza giorno» with the variations
 * of both mixed underneath, and the kitchen could not tell them apart.
 *
 * - Dishes (products sent to a kitchen printer) never merge.
 * - A variation merges only with the same variation of the same dish.
 * - Everything else (drinks, coffees) merges as in standard Odoo.
 */
import { patch } from "@web/core/utils/patch";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";

// Same rule as the kitchen ticket (tw_possible_print_driver, TW_MODIFIER_NAME_PREFIXES)
const MODIFIER_NAME_PREFIXES = ["+", "-", "±"];

function isModifierCategory(category) {
    for (let current = category; current; current = current.parent_id) {
        if (current.tw_kitchen_modifier && current.tw_kitchen_modifier !== "no") {
            return true;
        }
    }
    return false;
}

patch(PosOrderline.prototype, {
    /** The line is a variation of the dish before it. */
    get twIsModifier() {
        const product = this.product_id;
        const name = (product?.name || "").trimStart();
        return (
            MODIFIER_NAME_PREFIXES.some((prefix) => name.startsWith(prefix)) ||
            (product?.pos_categ_ids || []).some(isModifierCategory)
        );
    },

    /** The line is a dish: it goes to a kitchen printer and is not a variation. */
    get twIsDish() {
        const kitchenCategories = this.config.printerCategories;
        return (
            !this.twIsModifier &&
            (this.product_id?.parentPosCategIds || []).some((id) => kitchenCategories.has(id))
        );
    },

    /** The line a variation belongs to: the closest one before it that is not a variation. */
    get twModifiedLine() {
        const lines = this.order_id?.lines || [];
        for (let index = lines.indexOf(this) - 1; index >= 0; index--) {
            if (!lines[index].twIsModifier) {
                return lines[index];
            }
        }
        return undefined;
    },

    canBeMergedWith(orderline) {
        if (this.twIsDish) {
            return false;
        }
        if (
            this.twIsModifier &&
            (this.order_id !== orderline.order_id ||
                this.twModifiedLine !== orderline.twModifiedLine)
        ) {
            return false;
        }
        return super.canBeMergedWith(...arguments);
    },
});
