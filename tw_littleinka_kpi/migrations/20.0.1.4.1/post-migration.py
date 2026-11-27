from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    settings = env.ref('tw_littleinka_kpi.giftcard_settings', raise_if_not_found=False)
    if settings and settings.sede_invalid_limit == 50:
        settings.sede_invalid_limit = 500
