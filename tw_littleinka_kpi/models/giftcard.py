import re
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


def normalize_code(value):
    return re.sub(r'[\s-]', '', value)


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


class GiftcardSettings(models.Model):
    _name = 'tw.littleinka.kpi.giftcard.settings'
    _description = 'Impostazioni buoni regalo online'
    name = fields.Char(default='Buoni regalo online', required=True)
    whole_francs = fields.Boolean('Converti solo i franchi interi', default=True)
    customer_invalid_limit = fields.Integer('Tentativi non validi per account / ora', default=10, required=True)
    sede_invalid_limit = fields.Integer('Tentativi non validi per sede / ora', default=500, required=True)

    @api.constrains('customer_invalid_limit', 'sede_invalid_limit')
    def _check_limits(self):
        if any(s.customer_invalid_limit < 1 or s.sede_invalid_limit < 1 for s in self):
            raise ValidationError(self.env._('I limiti devono essere maggiori di zero.'))


class GiftcardAttempt(models.Model):
    _name = 'tw.littleinka.kpi.giftcard.attempt'
    _description = 'Tentativo conversione buono regalo'
    _order = 'create_date desc, id desc'
    customer_ref = fields.Char('Account online', required=True, index=True, readonly=True)
    sede_id = fields.Many2one('tw.littleinka.kpi.sede', required=True, ondelete='restrict', index=True, readonly=True)
    company_id = fields.Many2one(related='sede_id.company_id', store=True, index=True)
    masked_code = fields.Char('Codice mascherato', readonly=True)
    status = fields.Char('Esito', required=True, index=True, readonly=True)
    _customer_window = models.Index('(customer_ref, create_date)')
    _sede_window = models.Index('(sede_id, create_date)')


class GiftcardRedemption(models.Model):
    _name = 'tw.littleinka.kpi.giftcard.redemption'
    _description = 'Conversione buono regalo online'
    _inherit = ['mail.thread']
    _rec_name = 'card_id'
    _order = 'create_date desc, id desc'
    card_id = fields.Many2one('loyalty.card', string='Buono', required=True, ondelete='restrict', readonly=True)
    customer_ref = fields.Char('Account online', required=True, index=True, readonly=True)
    sede_id = fields.Many2one('tw.littleinka.kpi.sede', string='Sede', required=True, ondelete='restrict', readonly=True)
    company_id = fields.Many2one(related='sede_id.company_id', store=True, index=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    amount = fields.Monetary('Importo convertito', required=True, readonly=True)
    initial_amount = fields.Monetary('Valore emesso', readonly=True)
    balance_before = fields.Monetary('Saldo prima', readonly=True)
    balance_after = fields.Monetary('Saldo dopo', readonly=True)
    history_id = fields.Many2one('loyalty.history', ondelete='restrict', readonly=True)
    idempotency_key = fields.Char(index=True, readonly=True)
    state = fields.Selection([('converted', 'Convertito'), ('credited', 'Accreditato online'), ('reversed', 'Annullato')], default='converted', required=True, readonly=True, tracking=True, index=True)
    _card_unique = models.Constraint('UNIQUE(card_id)', 'Questo buono è già stato convertito.')

    def _lock_card(self, card):
        self.env.cr.execute('SELECT id FROM loyalty_card WHERE id = %s FOR UPDATE', [card.id])
        card.invalidate_recordset()

    def _serialize_card_change(self, card):
        # A new tuple version forces a waiting Repeatable Read transaction to retry.
        # Only a ledger row changes the financial balance; never write card.points.
        self.env.cr.execute('UPDATE loyalty_card SET write_date = write_date WHERE id = %s', [card.id])

    def _reply(self, status, **values):
        return dict(ok=status in ('converted', 'convertible', 'already_mine', 'credited', 'listed'), status=status, **values)

    def _conversion_reply(self, row, status):
        return self._reply(status, redemption_id=row.id, amount_cents=cents(row.amount), initial_cents=cents(row.initial_amount), balance_after_cents=cents(row.balance_after), converted_at=fields.Datetime.to_string(row.create_date), state=row.state)

    def _api(self, operation, sede, data):
        """Private entry point. Controller authenticates the sede before calling with sudo."""
        customer = data['customer_ref']
        if operation == 'list':
            rows = self.search([('customer_ref', '=', customer), ('company_id', '=', sede.company_id.id)])
            return self._reply('listed', giftcards=[dict(
                self._conversion_reply(row, 'already_mine'),
                masked_code='********' + row.card_id.code[-4:],
                balance_cents=cents(row.card_id.points),
            ) for row in rows])
        if operation == 'confirm':
            row = self.browse(data['redemption_id']).exists()
            if not row or row.company_id != sede.company_id:
                return self._reply('invalid')
            self._lock_card(row.card_id)
            row.invalidate_recordset()
            if row.customer_ref != customer:
                return self._reply('linked_other')
            if row.state == 'reversed':
                return self._conversion_reply(row, 'reversed')
            if row.state != 'credited':
                self._serialize_card_change(row.card_id)
                row.write({'state': 'credited'})
            return self._conversion_reply(row, 'credited')

        # Serialize the rate-limit counters too, including simultaneous invalid scans.
        self.env.cr.execute('SELECT id FROM tw_littleinka_kpi_sede WHERE id = %s FOR UPDATE', [sede.id])
        self.env.cr.execute('UPDATE tw_littleinka_kpi_sede SET write_date = write_date WHERE id = %s', [sede.id])
        settings = self.env.ref('tw_littleinka_kpi.giftcard_settings').sudo()
        Attempt = self.env['tw.littleinka.kpi.giftcard.attempt']
        window = [('status', '=', 'invalid'), ('create_date', '>=', fields.Datetime.now() - timedelta(hours=1))]
        if (Attempt.search_count(window + [('customer_ref', '=', customer)], limit=settings.customer_invalid_limit) >= settings.customer_invalid_limit or
                Attempt.search_count(window + [('sede_id', '=', sede.id)], limit=settings.sede_invalid_limit) >= settings.sede_invalid_limit):
            Attempt.create({'customer_ref': customer, 'sede_id': sede.id, 'masked_code': '********' + normalize_code(data['code'])[-4:], 'status': 'rate_limited'})
            return self._reply('rate_limited')

        code = normalize_code(data['code'])
        cards = self.env['loyalty.card'].with_context(active_test=False).search([('tw_kpi_normalized_code', '=', code)], limit=2)
        status = 'invalid'
        result = None
        if len(cards) == 1:
            card = cards
            self._lock_card(card)
            if ((not card.company_id or card.company_id == sede.company_id) and card.program_type == 'gift_card' and card.active and card.program_id.active and card.currency_id.name == 'CHF' and
                    (not card.expiration_date or card.expiration_date >= fields.Date.today())):
                row = self.search([('card_id', '=', card.id)], limit=1)
                if row:
                    status = 'already_mine' if row.customer_ref == customer else 'linked_other'
                    result = self._conversion_reply(row, status) if status == 'already_mine' else self._reply(status)
                    if operation == 'check' and status == 'already_mine':
                        result.update(balance_cents=cents(card.points), convertible_cents=0, expiration_date=fields.Date.to_string(card.expiration_date) if card.expiration_date else None)
                else:
                    balance = max(0, cents(card.points))
                    amount = balance // 100 * 100 if settings.whole_francs else balance
                    if amount <= 0:
                        status = 'exhausted'
                        if operation == 'check':
                            result = self._reply(status, initial_cents=cents(sum(card.history_ids.mapped('issued'))), balance_cents=balance, convertible_cents=0, expiration_date=fields.Date.to_string(card.expiration_date) if card.expiration_date else None)
                    else:
                        issued = sum(card.history_ids.mapped('issued'))
                        if operation == 'check':
                            status = 'convertible'
                            result = self._reply(status, initial_cents=cents(issued), balance_cents=balance, convertible_cents=amount, expiration_date=fields.Date.to_string(card.expiration_date) if card.expiration_date else None)
                        else:
                            self._serialize_card_change(card)
                            row = self.create({'card_id': card.id, 'customer_ref': customer, 'sede_id': sede.id, 'currency_id': card.currency_id.id, 'amount': amount / 100, 'initial_amount': issued, 'balance_before': balance / 100, 'balance_after': (balance - amount) / 100, 'idempotency_key': data['idempotency_key']})
                            history = self.env['loyalty.history'].with_context(loyalty_no_mail=True).create({'card_id': card.id, 'used': amount / 100, 'description': 'Convertito in punti online', 'order_model': self._name, 'order_id': row.id})
                            row.history_id = history
                            card.invalidate_recordset(['points', 'history_ids'])
                            status = 'converted'
                            result = self._conversion_reply(row, status)
        Attempt.create({'customer_ref': customer, 'sede_id': sede.id, 'masked_code': '********' + code[-4:], 'status': status})
        return result or self._reply(status)

    def action_reverse(self):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('tw_littleinka_kpi.group_kpi_manager'):
            raise AccessError(self.env._('Solo un amministratore del modulo può annullare la conversione.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Annulla conversione'), 'res_model': 'tw.littleinka.kpi.giftcard.reverse', 'view_mode': 'form', 'target': 'new', 'context': {'default_redemption_id': self.id}}

    def _reverse(self, reason):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('tw_littleinka_kpi.group_kpi_manager'):
            raise AccessError(self.env._('Solo un amministratore del modulo può annullare la conversione.'))
        if not reason or not reason.strip():
            raise ValidationError(self.env._('Il motivo è obbligatorio.'))
        row = self.sudo()
        self._lock_card(row.card_id)
        row.invalidate_recordset()
        if row.state == 'reversed':
            return
        self._serialize_card_change(row.card_id)
        self.env['loyalty.history'].sudo().with_context(loyalty_no_mail=True).create({'card_id': row.card_id.id, 'issued': row.amount, 'linked_loyalty_history_id': row.history_id.id, 'description': 'Storno conversione online: ' + reason.strip(), 'order_model': self._name, 'order_id': row.id})
        row.card_id.invalidate_recordset(['points', 'history_ids'])
        row.write({'state': 'reversed'})
        row.message_post(body=self.env._('Conversione annullata. Motivo: %(reason)s. Rimuovere manualmente i punti online.', reason=reason.strip()))


class Giftcard(models.Model):
    _inherit = 'loyalty.card'
    tw_kpi_normalized_code = fields.Char(compute='_compute_tw_kpi_normalized_code', store=True, index=True)
    tw_kpi_redemption_ids = fields.One2many('tw.littleinka.kpi.giftcard.redemption', 'card_id', string='Conversione online', readonly=True, groups='tw_littleinka_kpi.group_kpi_user')

    @api.depends('code')
    def _compute_tw_kpi_normalized_code(self):
        for card in self:
            card.tw_kpi_normalized_code = normalize_code(card.code or '')
