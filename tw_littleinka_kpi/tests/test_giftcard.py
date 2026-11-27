import json
import subprocess
import sys
import os
import getpass
import time
from uuid import uuid4
from datetime import timedelta
from psycopg2.errors import SerializationFailure, DeadlockDetected

from odoo import api, fields, sql_db, SUPERUSER_ID
from odoo.tools import config
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.exceptions import AccessError, ValidationError


@tagged('post_install', '-at_install')
class TestGiftcard(TransactionCase):
    def setUp(self):
        super().setUp()
        self.Redemption = self.env['tw.littleinka.kpi.giftcard.redemption'].sudo()
        self.sede = self.env['tw.littleinka.kpi.sede'].create({'name': 'Gift test'})
        self.currency = self.env.ref('base.CHF')
        self.program = self.env['loyalty.program'].create({'name': 'Gift test', 'program_type': 'gift_card', 'currency_id': self.currency.id})
        self.card = self.env['loyalty.card'].with_context(action_no_send_mail=True).create({'program_id': self.program.id, 'code': 'test-1234-9876'})
        self.history = self.env['loyalty.history'].with_context(loyalty_no_mail=True)
        self.history.create({'card_id': self.card.id, 'issued': 100, 'description': 'Test issue'})

    def call(self, operation='redeem', **overrides):
        data = {'code': self.card.code, 'customer_ref': 'wp:100', 'idempotency_key': 'test-request'}
        data.update(overrides)
        return self.Redemption._api(operation, self.sede, data)

    def test_first_and_100_retries(self):
        first = self.call()
        self.assertEqual(first['status'], 'converted')
        self.assertEqual(first['amount_cents'], 10000)
        for i in range(100):
            repeated = self.call(idempotency_key='retry-%s' % i)
            self.assertEqual(repeated['status'], 'already_mine')
            self.assertEqual(repeated['redemption_id'], first['redemption_id'])
            self.assertEqual(repeated['converted_at'], first['converted_at'])
        self.assertEqual(self.card.points, 0)
        self.assertEqual(len(self.card.history_ids.filtered('used')), 1)
        other = self.call(customer_ref='wp:200')
        self.assertEqual(other, {'ok': False, 'status': 'linked_other'})

    def test_partial_cash_use_and_cents(self):
        self.history.create({'card_id': self.card.id, 'used': 30, 'description': 'Test cash use'})
        self.assertEqual(self.call()['amount_cents'], 7000)
        card2 = self.card.copy({'code': 'cent-1234-9876'})
        self.history.create({'card_id': card2.id, 'issued': 32.50, 'description': 'Test issue'})
        preview = self.call('check', code=card2.code)
        self.assertEqual(preview['status'], 'convertible')
        self.assertEqual(preview['convertible_cents'], 3200)
        self.assertEqual(card2.points, 32.50)
        result = self.call(code=' cent 1234 9876 ')
        self.assertEqual(result['balance_after_cents'], 50)
        self.assertEqual(card2.points, .50)

    def test_runtime_settings(self):
        self.env.ref('tw_littleinka_kpi.giftcard_settings').whole_francs = False
        self.history.create({'card_id': self.card.id, 'issued': .25, 'description': 'Test cents'})
        self.assertEqual(self.call()['amount_cents'], 10025)

    def test_invalid_exhausted_and_check_order(self):
        self.assertEqual(self.call(code='missing')['status'], 'invalid')
        self.card.active = False
        self.assertEqual(self.call()['status'], 'invalid')
        self.card.active = True
        # Existing expired cards cannot be created through the native expiry constraint.
        self.env.cr.execute('UPDATE loyalty_card SET expiration_date = %s WHERE id = %s', [fields.Date.today() - timedelta(days=1), self.card.id])
        self.card.invalidate_recordset()
        self.assertEqual(self.call()['status'], 'invalid')
        self.env.cr.execute('UPDATE loyalty_card SET expiration_date = NULL WHERE id = %s', [self.card.id])
        self.card.invalidate_recordset()
        self.history.create({'card_id': self.card.id, 'used': 100, 'description': 'Test spent'})
        self.assertEqual(self.call()['status'], 'exhausted')
        self.assertEqual(self.call('check')['balance_cents'], 0)
        # First validity check precedes the linked-account check.
        self.history.create({'card_id': self.card.id, 'issued': 1, 'description': 'Test topup'})
        self.call()
        self.card.active = False
        self.assertEqual(self.call(customer_ref='wp:200')['status'], 'invalid')

    def test_other_program(self):
        self.program.program_type = 'loyalty'
        self.assertEqual(self.call()['status'], 'invalid')

    def test_rate_limits_before_lookup(self):
        for _ in range(10):
            self.assertEqual(self.call(code='missing')['status'], 'invalid')
        self.assertEqual(self.call()['status'], 'rate_limited')
        self.assertEqual(self.card.points, 100)
        settings = self.env.ref('tw_littleinka_kpi.giftcard_settings')
        settings.sede_invalid_limit = 11
        self.assertEqual(self.call(code='missing', customer_ref='wp:200')['status'], 'invalid')
        self.assertEqual(self.call(customer_ref='wp:300')['status'], 'rate_limited')

    def test_confirm_reverse_and_acl(self):
        result = self.call()
        row = self.Redemption.browse(result['redemption_id'])
        for _ in range(2):
            self.assertEqual(self.call('confirm', redemption_id=row.id)['state'], 'credited')
        self.assertEqual(self.card.points, 0)
        user = self.env['res.users'].create({'name': 'Gift viewer', 'login': 'gift-viewer-test', 'group_ids': [(6, 0, [self.env.ref('tw_littleinka_kpi.group_kpi_user').id])]})
        with self.assertRaises(AccessError):
            row.with_user(user)._reverse('Test reversal')
        with self.assertRaises(ValidationError):
            row._reverse('  ')
        row._reverse('Test reversal')
        self.assertEqual(row.state, 'reversed')
        self.assertEqual(self.card.points, 100)
        reversal = self.card.history_ids.filtered(lambda h: h.issued and h.linked_loyalty_history_id == row.history_id)
        self.assertEqual(len(reversal), 1)
        row._reverse('Retry reversal')
        self.assertEqual(self.card.points, 100)
        self.assertEqual(self.call()['state'], 'reversed')
        self.assertEqual(self.call('confirm', redemption_id=row.id)['status'], 'reversed')
        self.assertEqual(self.call('list')['giftcards'][0]['masked_code'], '********9876')

    def test_two_concurrent_accounts(self):
        # Real independent connections, not the test framework's shared TestCursor.
        db = sql_db.db_connect(self.env.cr.dbname)
        transaction_type, registry = type(self.env.transaction), self.registry
        with db.cursor() as cr:
            cr.transaction = transaction_type(registry)
            cr.transaction._check_signaling(cr)
            env = api.Environment(cr, SUPERUSER_ID, {})
            sede = env['tw.littleinka.kpi.sede'].create({'name': 'Concurrent fixture'})
            program = env['loyalty.program'].create({'name': 'Concurrent fixture', 'program_type': 'gift_card', 'currency_id': env.ref('base.CHF').id})
            card = env['loyalty.card'].with_context(action_no_send_mail=True).create({'program_id': program.id, 'code': 'race-' + uuid4().hex})
            env['loyalty.history'].with_context(loyalty_no_mail=True).create({'card_id': card.id, 'issued': 32.50, 'description': 'Concurrent fixture'})
            sede2 = env['tw.littleinka.kpi.sede'].create({'name': 'Concurrent fixture two'})
            sede_ids, card_id, card_code = [sede.id, sede2.id], card.id, card.code
            cr.commit()
        # Independent Python registries avoid the global testing-registry mutex;
        # both workers still use real cursors against this isolated test database.
        worker_code = r"""
import json,sys,os
import odoo
from odoo import api, sql_db, SUPERUSER_ID
from odoo.tools import config
from odoo.orm.registry import Registry
from psycopg2.errors import SerializationFailure, DeadlockDetected
config.parse_config(['-c','/dev/null','--data-dir',os.environ['TW_KPI_TEST_DATA_DIR'],'--db_host',sys.argv[2],'--db_port',sys.argv[3],'--db_user',sys.argv[4],'--addons-path',sys.argv[5],'--log-level','critical'])
config['db_password']=os.environ.get('TW_KPI_TEST_DB_PASSWORD') or False
registry=Registry(sys.argv[1])
print('READY',flush=True)
sys.stdin.readline()
for retry in range(5):
    try:
        with registry.cursor() as cr:
            env=api.Environment(cr,SUPERUSER_ID,{})
            answer=env['tw.littleinka.kpi.giftcard.redemption']._api('redeem',env['tw.littleinka.kpi.sede'].browse(int(sys.argv[6])),{'code':sys.argv[7],'customer_ref':sys.argv[8],'idempotency_key':sys.argv[8]})
            cr.commit()
        print('RETRIES '+str(retry),flush=True)
        print('RESULT '+json.dumps(answer),flush=True)
        break
    except (SerializationFailure,DeadlockDetected):
        continue
else:
    raise AssertionError('Concurrent retry budget exhausted')
"""
        addons = config['addons_path']
        if not isinstance(addons, str):
            addons = ','.join(addons)
        child_env = dict(os.environ, TW_KPI_TEST_DB_PASSWORD=str(config['db_password'] or ''), TW_KPI_TEST_DATA_DIR=config['data_dir'])
        processes = [subprocess.Popen([sys.executable, '-c', worker_code, self.env.cr.dbname,
            config['db_host'] or '', str(config['db_port']), config['db_user'] or getpass.getuser(), addons,
            str(sid), card_code, 'wp:%s' % customer], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=child_env)
            for sid, customer in zip(sede_ids, (901, 902))]
        try:
            for process in processes:
                self.assertEqual(process.stdout.readline().strip(), 'READY')
            with db.cursor() as gate:
                gate.execute('SELECT id FROM loyalty_card WHERE id = %s FOR UPDATE', [card_id])
                for process in processes:
                    process.stdin.write('GO\n')
                    process.stdin.flush()
                deadline = time.monotonic() + 15
                blocked = 0
                while time.monotonic() < deadline:
                    gate.execute('SELECT pg_stat_clear_snapshot()')
                    gate.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock' AND query LIKE 'SELECT id FROM loyalty_card%'")
                    blocked = gate.fetchone()[0]
                    if blocked >= 2:
                        break
                    time.sleep(.02)
                self.assertGreaterEqual(blocked, 2, 'Both transactions must contend on the card row')
                gate.commit()
            answers, retries = [], []
            for process in processes:
                stdout, stderr = process.communicate(timeout=45)
                self.assertEqual(process.returncode, 0, stderr)
                line = next(line for line in stdout.splitlines() if line.startswith('RESULT '))
                answers.append(json.loads(line[7:])['status'])
                retries.append(int(next(line[8:] for line in stdout.splitlines() if line.startswith('RETRIES '))))
            self.assertCountEqual(answers, ['converted', 'linked_other'])
            self.assertGreater(max(retries), 0, 'The losing transaction must retry its stale snapshot')
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=10)
        with db.cursor() as cr:
            cr.transaction = transaction_type(registry)
            cr.transaction._check_signaling(cr)
            env = api.Environment(cr, SUPERUSER_ID, {})
            self.assertEqual(env['loyalty.card'].browse(card_id).points, .50)
            self.assertEqual(env['tw.littleinka.kpi.giftcard.redemption'].search_count([('card_id', '=', card_id)]), 1)
            self.assertEqual(env['loyalty.history'].search_count([('card_id', '=', card_id), ('used', '>', 0)]), 1)


@tagged('post_install', '-at_install')
class TestGiftcardHttp(HttpCase):
    def setUp(self):
        super().setUp()
        sede = self.env['tw.littleinka.kpi.sede'].create({'name': 'Gift HTTP fixture'})
        action = sede.action_generate_key()
        self.key = self.env['tw.littleinka.kpi.key.wizard'].browse(action['res_id']).key

    def post(self, operation, payload, key='default'):
        headers = {'Content-Type': 'application/json'}
        if key is not None:
            headers['Authorization'] = 'Bearer ' + (self.key if key == 'default' else key)
        return self.url_open('/tw_littleinka_kpi/v1/giftcards/' + operation, data=json.dumps(payload), headers=headers)

    def test_authentication_and_format(self):
        body = {'code': 'missing', 'customer_ref': 'wp:1'}
        for key in (None, 'wrong-key'):
            self.assertEqual(self.post('check', body, key).status_code, 401)
        self.assertEqual(self.post('check', body).json()['status'], 'invalid')
        self.assertEqual(self.post('check', {'code': 'x', 'customer_ref': 'email@example.test'}).status_code, 400)
        self.assertEqual(self.post('redeem', body).status_code, 400)
        self.assertEqual(self.post('check', {'code': 'https://example.test/card/x', 'customer_ref': 'wp:1'}).status_code, 400)

    def test_http_conversion_flow(self):
        program = self.env['loyalty.program'].create({'name': 'Gift HTTP fixture', 'program_type': 'gift_card', 'currency_id': self.env.ref('base.CHF').id})
        card = self.env['loyalty.card'].with_context(action_no_send_mail=True).create({'program_id': program.id, 'code': 'http-1234-9876'})
        self.env['loyalty.history'].with_context(loyalty_no_mail=True).create({'card_id': card.id, 'issued': 32.5, 'description': 'HTTP fixture'})
        body = {'code': 'http 1234 9876', 'customer_ref': 'wp:1', 'idempotency_key': 'http-fixture'}
        self.assertEqual(self.post('check', body).json()['convertible_cents'], 3200)
        result = self.post('redeem', body).json()
        self.assertEqual(result['status'], 'converted')
        self.assertEqual(result['balance_after_cents'], 50)
        self.assertEqual(self.post('redeem', body).json()['status'], 'already_mine')
        self.assertEqual(self.post('redeem', dict(body, customer_ref='wp:2')).json(), {'ok': False, 'status': 'linked_other'})
        confirmation = {'redemption_id': result['redemption_id'], 'customer_ref': 'wp:1'}
        for _ in range(2):
            self.assertEqual(self.post('confirm', confirmation).json()['state'], 'credited')
        listed = self.post('list', {'customer_ref': 'wp:1'}).json()['giftcards']
        self.assertEqual(listed[0]['balance_cents'], 50)
        self.assertEqual(listed[0]['masked_code'], '********9876')
