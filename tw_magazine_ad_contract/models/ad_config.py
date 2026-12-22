from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TwAdMagazine(models.Model):
    _name = "tw.ad.magazine"
    _description = "Rivista"
    _order = "sequence, id"

    name = fields.Char(string="Rivista", required=True)
    sequence = fields.Integer(default=10)
    color = fields.Char(string="Colore del titolo", default="#1f4e8c", help="Colore esadecimale, es. #c0392b")
    periodicity = fields.Selection(
        [("monthly", "Mensile"), ("bimonthly", "Bimestrale"), ("other", "Altro")],
        string="Periodicità",
        default="monthly",
        required=True,
    )
    issue_ids = fields.One2many("tw.ad.issue", "magazine_id", string="Uscite")
    product_id = fields.Many2one(
        "product.product",
        string="Prodotto per il preventivo",
        domain=[("sale_ok", "=", True)],
        default=lambda self: self.env.ref("tw_magazine_ad_contract.product_ad_insertion", raise_if_not_found=False),
        help="Prodotto usato sulle righe del preventivo (conto ricavi e IVA).",
    )
    active = fields.Boolean(default=True)


class TwAdIssue(models.Model):
    _name = "tw.ad.issue"
    _description = "Uscita di una rivista"
    _order = "magazine_id, sequence, id"

    magazine_id = fields.Many2one("tw.ad.magazine", string="Rivista", required=True, ondelete="cascade", index=True)
    name = fields.Char(string="Sigla", required=True, help="Come sul modulo, es. GEN, LUG–AGO")
    long_name = fields.Char(string="Nome nel preventivo", help="es. Gennaio, Luglio–Agosto")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    @api.depends("name", "magazine_id.name")
    def _compute_display_name(self):
        for issue in self:
            issue.display_name = f"{issue.magazine_id.name} · {issue.name}" if issue.magazine_id else issue.name


class TwAdFormat(models.Model):
    _name = "tw.ad.format"
    _description = "Formato pubblicitario"
    _order = "sequence, code, id"

    code = fields.Char(string="Lettera", required=True, size=4)
    name = fields.Char(string="Formato", required=True, help="es. 1/8 pag, 2ª cop, Pavé cop SX")
    size = fields.Char(string="Misure", help="es. 92,5 x 65 mm")
    sequence = fields.Integer(default=10)
    price_ids = fields.One2many("tw.ad.format.price", "format_id", string="Listino", copy=True)
    # Anteprima: la parte blu dentro la pagina, in percentuale della pagina.
    preview_left = fields.Integer(string="Anteprima: da sinistra %", default=0)
    preview_top = fields.Integer(string="Anteprima: dall'alto %", default=0)
    preview_width = fields.Integer(string="Anteprima: larghezza %", default=100)
    preview_height = fields.Integer(string="Anteprima: altezza %", default=100)
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint("unique(code)", "Esiste già un formato con questa lettera.")

    @api.depends("code", "name")
    def _compute_display_name(self):
        for fmt in self:
            fmt.display_name = f"{fmt.code} · {fmt.name}" if fmt.code else fmt.name

    def _price_for(self, count):
        """Prezzo per uscita con «count» uscite nella stessa rivista: la fascia più alta raggiunta."""
        self.ensure_one()
        if count <= 0:
            return 0.0
        tiers = self.price_ids.filtered(lambda p: p.min_issues <= count).sorted("min_issues")
        if not tiers:
            tiers = self.price_ids.sorted("min_issues")[:1]
        return tiers[-1].price if tiers else 0.0


class TwAdFormatPrice(models.Model):
    _name = "tw.ad.format.price"
    _description = "Prezzo del formato per numero di uscite"
    _order = "format_id, min_issues"

    format_id = fields.Many2one("tw.ad.format", string="Formato", required=True, ondelete="cascade", index=True)
    min_issues = fields.Integer(string="Da uscite", required=True, default=1, help="Vale da questo numero di uscite per rivista in su")
    price = fields.Float(string="Prezzo per uscita (CHF)", digits="Product Price", required=True)

    _tier_unique = models.Constraint("unique(format_id, min_issues)", "Questa fascia di uscite esiste già per il formato.")

    @api.depends("min_issues", "price")
    def _compute_display_name(self):
        for tier in self:
            tier.display_name = f"{tier.min_issues}× {tier.price:,.0f}".replace(",", "'")

    @api.constrains("min_issues", "price")
    def _check_values(self):
        for tier in self:
            if tier.min_issues < 1:
                raise ValidationError(self.env._("Il numero di uscite parte da 1."))
            if tier.price < 0:
                raise ValidationError(self.env._("Il prezzo non può essere negativo."))
