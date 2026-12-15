import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from finance_reader import collect_finance


class FinanceReaderTests(unittest.TestCase):
    def reader(self, mode='normal'):
        identity, org, sub = object(), object(), object(); self.calls=[]; self.closed=0
        def request(path, method, **kwargs):
            self.calls.append((path,method,kwargs['query_params']))
            if mode in ('denied','auth'):
                error=Exception('SECRET_PAYMENT');error.status=401 if mode=='auth' else 403;error.code='NotAuthorized';raise error
            if path=='/organizationSubscription':
                raw=b'[{"id":"demo-sub","serviceName":"Ficticio","status":"ACTIVE","currency":{"isoCode":"USD"},"totalValue":100.000000000000000001,"buyerEmail":"SECRET_PAYMENT"}]'
                if mode=='large_integer':raw=raw.replace(b'100.000000000000000001',b'10000000000000000001')
                headers={'opc-next-page':'repeat'} if mode=='repeat' else {}
            else:
                identifier='demo-line-b' if kwargs['query_params'].get('page') else 'demo-line-a'
                amount='true' if mode=='bad_money' else '0.123456789123456789'
                raw=('[{"currency":{"isoCode":"USD"},"subscribedServices":[{"id":"'+identifier+'","status":"ACTIVE","availableAmount":'+amount+',"totalValue":"100.000000000000000001","usedAmount":"2.5","paymentNumber":"SECRET_PAYMENT"}]}]').encode()
                headers={'opc-next-page':'next'} if mode=='pagination' and not kwargs['query_params'].get('page') else {}
            def close():self.closed+=1
            return NS(data=NS(iter_content=lambda **x:iter([raw]),close=close),headers=headers)
        api=NS(base_client=NS(call_api=request))
        return NS(account_hash='0'*64,tenancy='demo-tenancy',region='us-ashburn-1',
                  client=lambda kind,region:NS(list_region_subscriptions=lambda tenant:NS(data=[NS(region_name='sa-saopaulo-1',is_home_region=True,status='READY')])) if kind is identity else api,
                  oci=NS(identity=NS(IdentityClient=identity),onesubscription=NS(OrganizationSubscriptionClient=org,SubscriptionClient=sub)))

    def collect(self, directory, mode='normal'):
        result=collect_finance(self.reader(mode),Path(directory));folder=Path(result['capture'])
        return result,json.loads((folder/'capture.json').read_text()),json.loads((folder/'records.json').read_text())

    def test_raw_decimal_precision_whitelist_and_get_only(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory)
            self.assertTrue(meta['capture_complete']);self.assertEqual(rows[1]['available_amount'],'0.123456789123456789')
            self.assertEqual(rows[0]['total_value'],'100.000000000000000001')
            self.assertNotIn('SECRET_PAYMENT',json.dumps(meta)+json.dumps(rows));self.assertEqual(self.closed,2)
            self.assertTrue(all(call[1]=='GET' for call in self.calls));self.assertFalse(meta['cloud_modified'])

    def test_pagination_is_complete_and_rows_not_duplicated(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory,'pagination')
            self.assertTrue(meta['capture_complete']);self.assertEqual(len(rows),3)
            self.assertEqual(len({row['record_id'] for row in rows}),3)

    def test_raw_integer_money_above_float_precision_is_exact(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory,'large_integer')
            self.assertTrue(meta['capture_complete']);self.assertEqual(rows[0]['total_value'],'10000000000000000001')

    def test_denied_repeated_page_and_bad_money_are_diagnostic_not_zero(self):
        for mode in ('denied','repeat','bad_money'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as directory:
                result,meta,rows=self.collect(directory,mode)
                self.assertFalse(meta['capture_complete']);self.assertEqual(result['status'],'diagnostic_only')
                self.assertNotIn('SECRET_PAYMENT',json.dumps(meta)+json.dumps(rows))

    def test_authentication_stops_without_publishing_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(Exception):self.collect(directory,'auth')
            self.assertEqual(list(Path(directory).rglob('capture.json')),[])
