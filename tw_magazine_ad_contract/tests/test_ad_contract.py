from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAdContract(TransactionCase):
    def test_price_tiers_and_quotation(self):
        Contract = self.env["tw.ad.contract"]
        fmt_m = self.env.ref("tw_magazine_ad_contract.format_m")
        self.assertEqual(fmt_m._price_for(1), 320)
        self.assertEqual(fmt_m._price_for(2), 320)
        self.assertEqual(fmt_m._price_for(5), 260)
        self.assertEqual(fmt_m._price_for(6), 240)
        self.assertEqual(fmt_m._price_for(12), 220)

        rivista = self.env.ref("tw_magazine_ad_contract.magazine_rivista")
        issues = rivista.issue_ids.sorted("sequence")
        picked = issues.filtered(lambda i: i.name in ("GEN", "MAR", "MAG", "LUG–AGO", "OTT", "DIC"))
        data = Contract.get_form_data()
        self.assertEqual(len(data["formats"]), 11)
        self.assertEqual(data["tiers"], [1, 3, 6, 11])

        saved = Contract.save_from_form(
            {
                "company_name": "Prova Pubblicità SA",
                "street": "Via Test 6",
                "zip": "6600",
                "city": "Locarno",
                "phone": "091 000 00 00",
                "contact_name": "Mario Prova",
                "email": "mario@example.com",
                "draft_requested": True,
                "banner_link": "www.example.com",
                "amount_discounted": 1320,
                "note": "Spazio online omaggio",
                "lines": [{"magazine_id": rivista.id, "format_id": fmt_m.id, "issue_ids": picked.ids}],
            }
        )
        contract = Contract.browse(saved["id"])
        self.assertEqual(contract.issue_count, 6)
        self.assertEqual(contract.amount_list, 6 * 240)
        self.assertEqual(contract.amount_final, 1320)

        contract.action_create_quotation()
        order = contract.sale_order_id
        self.assertTrue(order)
        self.assertEqual(contract.state, "quoted")
        self.assertEqual(order.partner_id.name, "Mario Prova")
        self.assertEqual(order.partner_id.parent_id.name, "Prova Pubblicità SA")
        product_lines = order.order_line.filtered(lambda l: not l.display_type)
        self.assertEqual(len(product_lines), 7)  # 6 uscite + sconto
        self.assertAlmostEqual(order.amount_untaxed, 1320, places=2)
        self.assertIn("Gennaio 2027", " ".join(product_lines.mapped("name")).replace(str(contract.year), "2027"))
        self.assertEqual(order.tw_ad_contract_id, contract)
