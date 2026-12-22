from odoo import fields, models

DEFAULT_INSTRUCTIONS = (
    "Inviare testo e foto per e-mail con 4 settimane d'anticipo sulla data di pubblicazione."
)


class ResCompany(models.Model):
    _inherit = "res.company"

    tw_ad_material_instructions = fields.Text(
        string="Istruzioni per il materiale",
        default=DEFAULT_INSTRUCTIONS,
        help="Testo mostrato sul contratto pubblicità e riportato nel preventivo.",
    )
