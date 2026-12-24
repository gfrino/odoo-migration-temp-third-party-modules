from odoo import api, models


class PosCategory(models.Model):
    _inherit = 'pos.category'

    @api.model
    def _load_pos_data_fields(self, config):
        """The till must know which categories hold variations («Cipolla -»).

        The field belongs to tw_possible_print_driver, which is not a dependency.
        """
        result = super()._load_pos_data_fields(config)
        if 'tw_kitchen_modifier' in self._fields and 'tw_kitchen_modifier' not in result:
            result = [*result, 'tw_kitchen_modifier']
        return result
