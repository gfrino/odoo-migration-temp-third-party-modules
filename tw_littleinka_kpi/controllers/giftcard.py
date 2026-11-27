import re
import logging
from psycopg2.errors import SerializationFailure, DeadlockDetected
from odoo import http
from odoo.http import request
from .main import LittleInkaKpiController
from ..models.giftcard import normalize_code

_logger = logging.getLogger(__name__)


class GiftcardController(LittleInkaKpiController):
    @http.route(['/tw_littleinka_kpi/v1/giftcards/check', '/tw_littleinka_kpi/v1/giftcards/redeem', '/tw_littleinka_kpi/v1/giftcards/confirm', '/tw_littleinka_kpi/v1/giftcards/list'], type='http', auth='none', methods=['POST'], csrf=False, save_session=False, readonly=False)
    def giftcards(self, **kwargs):
        sede = self._authenticate()
        if not sede:
            return self._reply({'ok': False, 'status': 'unauthorized'}, 401)
        try:
            data = self._body()
        except RecursionError:
            data = None
        operation = request.httprequest.path.rsplit('/', 1)[-1]
        if not self._valid_giftcard_body(operation, data):
            return self._reply({'ok': False, 'status': 'bad_request'}, 400)
        try:
            # Roll back the entire conversion if any step fails, including its ledger row.
            with request.env.cr.savepoint():
                result = request.env['tw.littleinka.kpi.giftcard.redemption'].sudo()._api(operation, sede, data)
            return self._reply(result)
        except (SerializationFailure, DeadlockDetected):
            raise  # Odoo retries the entire HTTP transaction with a fresh snapshot.
        except Exception:
            _logger.exception('Gift card request failed for sede %s', sede.id)
            return self._reply({'ok': False, 'status': 'unavailable'})

    def _valid_giftcard_body(self, operation, data):
        if not isinstance(data, dict) or not isinstance(data.get('customer_ref'), str) or not re.fullmatch(r'wp:[1-9][0-9]{0,19}', data['customer_ref']):
            return False
        if operation in ('check', 'redeem'):
            code = data.get('code')
            if not isinstance(code, str) or len(code) > 256 or not re.fullmatch(r'[A-Za-z0-9]{1,128}', normalize_code(code)):
                return False
        if operation == 'redeem':
            key = data.get('idempotency_key')
            if not isinstance(key, str) or not key.strip() or len(key) > 128:
                return False
        if operation == 'confirm' and (type(data.get('redemption_id')) is not int or data['redemption_id'] < 1):
            return False
        return True
