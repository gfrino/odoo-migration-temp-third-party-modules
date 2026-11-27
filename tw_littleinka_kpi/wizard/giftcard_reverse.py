from odoo import fields, models


class GiftcardReverse(models.TransientModel):
    _name = 'tw.littleinka.kpi.giftcard.reverse'
    _description = 'Annulla conversione buono regalo'
    redemption_id = fields.Many2one('tw.littleinka.kpi.giftcard.redemption', required=True, readonly=True)
    reason = fields.Text('Motivo', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.redemption_id._reverse(self.reason)
        return {'type': 'ir.actions.act_window_close'}
