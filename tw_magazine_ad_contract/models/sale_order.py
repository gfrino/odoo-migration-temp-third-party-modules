from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    tw_ad_contract_id = fields.Many2one("tw.ad.contract", string="Contratto pubblicità", copy=False, index="btree_not_null")

    def action_open_ad_contract(self):
        self.ensure_one()
        return self.tw_ad_contract_id.action_open_form()
