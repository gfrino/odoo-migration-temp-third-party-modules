from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_round

# Campi del cliente che il modulo a schermo legge e scrive (stessi nomi nel JS).
PARTNER_FIELDS = ("company_name", "street", "zip", "city", "phone", "contact_name", "email")


def _default_year(env):
    today = fields.Date.context_today(env["tw.ad.contract"])
    # Da ottobre si vendono già le uscite dell'anno dopo.
    return today.year + 1 if today.month >= 10 else today.year


class TwAdContract(models.Model):
    _name = "tw.ad.contract"
    _description = "Contratto pubblicità riviste"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(string="Numero", required=True, copy=False, readonly=True, default="/")
    state = fields.Selection(
        [("draft", "Bozza"), ("quoted", "Preventivo creato"), ("cancel", "Annullato")],
        string="Stato",
        default="draft",
        required=True,
        tracking=True,
    )
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    user_id = fields.Many2one("res.users", string="Stipulato da", default=lambda self: self.env.user, tracking=True)

    partner_id = fields.Many2one("res.partner", string="Cliente", tracking=True, index=True)
    company_name = fields.Char(string="Azienda")
    street = fields.Char(string="Via")
    zip = fields.Char(string="CAP")
    city = fields.Char(string="Località")
    phone = fields.Char(string="Telefono")
    contact_name = fields.Char(string="Persona responsabile")
    email = fields.Char(string="E-mail")

    year = fields.Integer(string="Anno delle uscite", default=lambda self: _default_year(self.env), required=True)
    line_ids = fields.One2many("tw.ad.contract.line", "contract_id", string="Riviste", copy=True)

    draft_requested = fields.Boolean(string="Bozza richiesta")
    banner_link = fields.Char(string="Link per banner")
    exclusive_position = fields.Boolean(string="PE · Posizionamento esclusivo sotto testo")
    advertorial = fields.Boolean(string="RP · Realizzazione pubbliredazionale")

    amount_list = fields.Monetary(string="Importo totale", compute="_compute_amounts", store=True)
    amount_discounted = fields.Monetary(string="Importo scontato", help="Lasciare vuoto se vale il listino.")
    amount_final = fields.Monetary(string="Importo del contratto", compute="_compute_amounts", store=True)
    issue_count = fields.Integer(string="Uscite", compute="_compute_amounts", store=True)
    payment_note = fields.Char(string="Pagamento")
    place = fields.Char(string="Luogo")
    date_signed = fields.Date(string="Data", default=fields.Date.context_today)
    note = fields.Text(string="Note")

    sale_order_id = fields.Many2one("sale.order", string="Preventivo", copy=False, readonly=True)

    @api.depends("line_ids.subtotal", "line_ids.issue_count", "amount_discounted")
    def _compute_amounts(self):
        for contract in self:
            contract.amount_list = sum(contract.line_ids.mapped("subtotal"))
            contract.issue_count = sum(contract.line_ids.mapped("issue_count"))
            contract.amount_final = contract.amount_discounted or contract.amount_list

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                vals["name"] = self.env["ir.sequence"].next_by_code("tw.ad.contract") or "/"
        return super().create(vals_list)

    @api.depends("name", "company_name", "partner_id")
    def _compute_display_name(self):
        for contract in self:
            client = contract.partner_id.display_name or contract.company_name
            contract.display_name = f"{contract.name} · {client}" if client else contract.name

    # ------------------------------------------------------------------ modulo a schermo

    @api.model
    def get_form_data(self, contract_id=False):
        """Tutto quello che serve al modulo a schermo: listino, riviste, uscite e, se c'è, il contratto."""
        company = self.env.company
        formats = self.env["tw.ad.format"].search([])
        magazines = self.env["tw.ad.magazine"].search([])
        users = self.env["res.users"].search([("share", "=", False)], order="name")
        data = {
            "company": {
                "name": company.name,
                "street": company.street or "",
                "zip": company.zip or "",
                "city": company.city or "",
                "phone": company.phone or "",
                "email": company.email or "",
                "website": (company.website or "").replace("https://", "").replace("http://", "").rstrip("/"),
                "logo": f"/web/image/res.company/{company.id}/logo" if company.logo else False,
                "currency": company.currency_id.name,
                "instructions": company.tw_ad_material_instructions or "",
            },
            "formats": [
                {
                    "id": f.id,
                    "code": f.code,
                    "name": f.name,
                    "size": f.size or "",
                    "box": [f.preview_left, f.preview_top, f.preview_width, f.preview_height],
                    "prices": [[p.min_issues, p.price] for p in f.price_ids.sorted("min_issues")],
                }
                for f in formats
            ],
            "tiers": sorted({p.min_issues for p in formats.price_ids}),
            "magazines": [
                {
                    "id": m.id,
                    "name": m.name,
                    "color": m.color or "#1f4e8c",
                    "issues": [{"id": i.id, "name": i.name} for i in m.issue_ids.filtered("active")],
                }
                for m in magazines
            ],
            "users": [{"id": u.id, "name": u.name} for u in users],
            "defaults": {"user_id": self.env.user.id, "year": _default_year(self.env), "date_signed": fields.Date.to_string(fields.Date.context_today(self))},
            "contract": False,
        }
        if contract_id:
            contract = self.browse(contract_id).exists()
            if contract:
                contract.check_access("read")
                data["contract"] = contract._form_values()
        return data

    def _form_values(self):
        self.ensure_one()
        values = {f: self[f] or "" for f in PARTNER_FIELDS}
        values.update(
            {
                "id": self.id,
                "name": self.name,
                "state": self.state,
                "partner_id": self.partner_id.id or False,
                "partner_name": self.partner_id.display_name or "",
                "user_id": self.user_id.id or False,
                "year": self.year,
                "draft_requested": self.draft_requested,
                "banner_link": self.banner_link or "",
                "exclusive_position": self.exclusive_position,
                "advertorial": self.advertorial,
                "amount_discounted": self.amount_discounted or 0.0,
                "payment_note": self.payment_note or "",
                "place": self.place or "",
                "date_signed": fields.Date.to_string(self.date_signed) if self.date_signed else "",
                "note": self.note or "",
                "sale_order_id": self.sale_order_id.id or False,
                "sale_order_name": self.sale_order_id.name or "",
                "lines": [
                    {"magazine_id": line.magazine_id.id, "format_id": line.format_id.id or False, "issue_ids": line.issue_ids.ids}
                    for line in self.line_ids
                ],
            }
        )
        return values

    @api.model
    def search_partners(self, term, limit=8):
        """Clienti per il campo «Azienda»: nome, via, CAP, località, telefono, e-mail."""
        term = (term or "").strip()
        if len(term) < 2:
            return []
        partners = self.env["res.partner"].search(
            ["|", "|", ("name", "ilike", term), ("email", "ilike", term), ("phone", "ilike", term)], limit=limit
        )
        result = []
        for partner in partners:
            company = partner.commercial_partner_id
            contact = partner if partner != company else partner.child_ids.filtered(lambda c: c.type == "contact")[:1]
            result.append(
                {
                    "id": partner.id,
                    "label": partner.display_name,
                    "company_name": company.name or "",
                    "street": company.street or "",
                    "zip": company.zip or "",
                    "city": company.city or "",
                    "phone": partner.phone or company.phone or "",
                    "contact_name": contact.name if contact and not contact.is_company else "",
                    "email": partner.email or company.email or "",
                }
            )
        return result

    @api.model
    def save_from_form(self, values):
        """Salva il modulo a schermo (nuovo o esistente). Ritorna i valori salvati."""
        contract = self.browse(values.get("id") or []).exists()
        if contract and contract.state != "draft":
            raise UserError(self.env._("Il contratto %s ha già un preventivo: non si può più cambiare.", contract.name))
        vals = {f: (values.get(f) or "").strip() or False for f in PARTNER_FIELDS}
        if not vals["company_name"]:
            raise UserError(self.env._("Scrivi il nome dell'azienda."))
        vals.update(
            {
                "partner_id": values.get("partner_id") or False,
                "user_id": values.get("user_id") or self.env.user.id,
                "year": int(values.get("year") or _default_year(self.env)),
                "draft_requested": bool(values.get("draft_requested")),
                "banner_link": (values.get("banner_link") or "").strip() or False,
                "exclusive_position": bool(values.get("exclusive_position")),
                "advertorial": bool(values.get("advertorial")),
                "amount_discounted": float(values.get("amount_discounted") or 0.0),
                "payment_note": (values.get("payment_note") or "").strip() or False,
                "place": (values.get("place") or "").strip() or False,
                "date_signed": values.get("date_signed") or False,
                "note": (values.get("note") or "").strip() or False,
            }
        )
        lines = [(5, 0, 0)]
        for line in values.get("lines") or []:
            issue_ids = [int(i) for i in line.get("issue_ids") or []]
            if line.get("format_id") and issue_ids:
                lines.append(
                    (0, 0, {"magazine_id": int(line["magazine_id"]), "format_id": int(line["format_id"]), "issue_ids": [(6, 0, issue_ids)]})
                )
        vals["line_ids"] = lines
        if contract:
            contract.write(vals)
        else:
            contract = self.create(vals)
        return contract._form_values()

    @api.model
    def save_and_quote(self, values):
        """Salva il modulo e crea il preventivo; ritorna l'azione che apre il preventivo."""
        saved = self.save_from_form(values)
        return self.browse(saved["id"]).action_create_quotation()

    # ------------------------------------------------------------------ cliente e preventivo

    def _ensure_partner(self):
        """Il cliente scelto, aggiornato solo nei campi vuoti; oppure un'azienda nuova con la persona responsabile."""
        self.ensure_one()
        Partner = self.env["res.partner"]
        address = {"street": self.street, "zip": self.zip, "city": self.city, "phone": self.phone, "email": self.email}
        if self.partner_id:
            company = self.partner_id.commercial_partner_id
            missing = {k: v for k, v in address.items() if v and not company[k]}
            if missing:
                company.write(missing)
            return self.partner_id
        country = self.env.ref("base.ch", raise_if_not_found=False)
        company = Partner.create(
            dict(address, name=self.company_name, is_company=True, country_id=country.id if country else False)
        )
        partner = company
        if self.contact_name:
            partner = Partner.create(
                {"name": self.contact_name, "parent_id": company.id, "type": "contact", "email": self.email, "phone": self.phone}
            )
        self.partner_id = partner
        return partner

    def action_create_quotation(self):
        self.ensure_one()
        if self.sale_order_id:
            return self._action_open_order()
        if not self.line_ids:
            raise UserError(self.env._("Scegli almeno un formato e un'uscita in una rivista."))
        partner = self._ensure_partner()
        order_lines = []
        for line in self.line_ids:
            product = line.magazine_id.product_id or self.env.ref("tw_magazine_ad_contract.product_ad_insertion")
            order_lines.append((0, 0, {"display_type": "line_section", "name": line.magazine_id.name}))
            fmt = line.format_id
            fmt_label = f"Formato {fmt.code} · {fmt.name}" + (f" ({fmt.size})" if fmt.size else "")
            for issue in line.issue_ids.sorted(lambda i: (i.sequence, i.id)):
                order_lines.append(
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "name": f"{line.magazine_id.name} · {issue.long_name or issue.name} {self.year}\n{fmt_label}",
                            "product_uom_qty": 1,
                            "price_unit": line.unit_price,
                        },
                    )
                )
        discount = self.amount_list - self.amount_final
        if self.amount_discounted and float_compare(discount, 0.0, precision_digits=2) > 0:
            order_lines.append(
                (
                    0,
                    0,
                    {
                        "product_id": self.env.ref("tw_magazine_ad_contract.product_ad_discount").id,
                        "name": self.env._("Sconto concordato (listino %(list)s, scontato %(final)s)", list=self._fmt(self.amount_list), final=self._fmt(self.amount_final)),
                        "product_uom_qty": 1,
                        "price_unit": -float_round(discount, precision_digits=2),
                    },
                )
            )
        notes = []
        if self.draft_requested:
            notes.append(self.env._("Bozza richiesta"))
        if self.banner_link:
            notes.append(self.env._("Link per banner: %s", self.banner_link))
        if self.exclusive_position:
            notes.append(self.env._("PE · Posizionamento esclusivo sotto testo"))
        if self.advertorial:
            notes.append(self.env._("RP · Realizzazione pubbliredazionale"))
        if self.payment_note:
            notes.append(self.env._("Pagamento: %s", self.payment_note))
        if self.note:
            notes.append(self.note)
        if self.company_id.tw_ad_material_instructions:
            notes.append(self.company_id.tw_ad_material_instructions)
        if notes:
            order_lines.append((0, 0, {"display_type": "line_note", "name": "\n".join(notes)}))
        order = self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "user_id": self.user_id.id or self.env.user.id,
                "company_id": self.company_id.id,
                "origin": self.name,
                "tw_ad_contract_id": self.id,
                "order_line": order_lines,
            }
        )
        self.write({"sale_order_id": order.id, "state": "quoted"})
        self.message_post(body=self.env._("Preventivo %s creato.", order.name))
        return self._action_open_order()

    def _fmt(self, amount):
        return f"{self.currency_id.name} {amount:,.2f}".replace(",", "'")

    def _action_open_order(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "res_id": self.sale_order_id.id,
            "views": [[False, "form"]],
            "target": "current",
        }

    def action_open_order(self):
        self.ensure_one()
        return self._action_open_order()

    def action_open_form(self):
        """Apre il contratto nel modulo a schermo."""
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "tw_magazine_ad_contract.contract_form",
            "name": self.name,
            "params": {"contract_id": self.id},
        }

    def action_cancel(self):
        self.write({"state": "cancel"})

    def action_draft(self):
        self.filtered(lambda c: not c.sale_order_id).write({"state": "draft"})


class TwAdContractLine(models.Model):
    _name = "tw.ad.contract.line"
    _description = "Rivista del contratto pubblicità"
    _order = "contract_id, sequence, id"

    contract_id = fields.Many2one("tw.ad.contract", required=True, ondelete="cascade", index=True)
    currency_id = fields.Many2one(related="contract_id.currency_id")
    sequence = fields.Integer(related="magazine_id.sequence", store=True)
    magazine_id = fields.Many2one("tw.ad.magazine", string="Rivista", required=True, ondelete="restrict")
    format_id = fields.Many2one("tw.ad.format", string="Formato", required=True, ondelete="restrict")
    issue_ids = fields.Many2many("tw.ad.issue", string="Uscite", domain="[('magazine_id', '=', magazine_id)]")
    issue_count = fields.Integer(string="N. uscite", compute="_compute_price", store=True)
    unit_price = fields.Monetary(string="Prezzo per uscita", compute="_compute_price", store=True)
    subtotal = fields.Monetary(string="Totale", compute="_compute_price", store=True)

    # Il listino cambiato non tocca i contratti già fatti: il prezzo si ricalcola solo cambiando formato o uscite.
    @api.depends("format_id", "issue_ids")
    def _compute_price(self):
        for line in self:
            count = len(line.issue_ids)
            line.issue_count = count
            line.unit_price = line.format_id._price_for(count) if line.format_id else 0.0
            line.subtotal = line.unit_price * count
