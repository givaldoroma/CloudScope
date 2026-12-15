import unittest
from cloudscope.formats import DataError
from cloudscope.projections import simulate


class ProjectionTests(unittest.TestCase):
    def spec(self, **changes):
        return dict(currency='USD', reference_date='2026-01-01', opening_balance='10.000000000000000001',
                    expires_on=None, daily_spend='3', horizon_days=4, contributions=[], **changes) if not changes else self.spec() | changes

    def test_exact_daily_drawdown_and_no_negative_balance(self):
        result = simulate(self.spec())
        self.assertEqual(result['summary']['closing_balance'], '0.000000000000000000')
        self.assertEqual(result['summary']['uncovered_amount'], '1.999999999999999999')
        self.assertEqual(result['summary']['first_uncovered_date'], '2026-01-05')
        self.assertEqual(result['daily'][0]['date'], '2026-01-02')
        self.assertEqual(result['daily'][2]['closing_balance'], '1.000000000000000001')
        self.assertEqual(result['kind'], 'projected')

    def test_contribution_before_consumption_and_expiry_separate_from_spend(self):
        result = simulate(self.spec(opening_balance='10', expires_on='2026-01-04', contributions=[
            {'id': 'demo-add', 'date': '2026-01-03', 'amount': '5', 'source_reference': 'Hipótese fictícia'}]))
        self.assertEqual(result['daily'][1]['closing_balance'], '9.000000000000000000')
        self.assertEqual(result['daily'][2]['expired_unused'], '9.000000000000000000')
        self.assertEqual(result['summary']['zero_balance_reason'], 'expiry')
        self.assertEqual(result['summary']['first_uncovered_date'], '2026-01-04')
        self.assertEqual(result['summary']['projected_consumption'], '12.000000000000000000')

    def test_zero_rate_and_unknown_are_different(self):
        self.assertEqual(simulate(self.spec(daily_spend='0'))['summary']['closing_balance'], '10.000000000000000001')
        for key in ('opening_balance', 'daily_spend', 'currency'):
            with self.subTest(key=key), self.assertRaises(DataError):
                simulate(self.spec(**{key: None}))

    def test_bad_amounts_dates_and_unsupported_inputs_rejected(self):
        for value in ('NaN', 'Infinity', '1e9999999', '1e-9999999', '0.0000000000000000001', '-1', 1.2, True):
            with self.subTest(value=value), self.assertRaises(DataError):
                simulate(self.spec(daily_spend=value))
        for changes in ({'horizon_days': True}, {'horizon_days': 367}, {'reference_date': '2026-02-30'}, {'currency': 'usd'}, {'contributions': {}}, {'unexpected': 'secret'}):
            with self.subTest(changes=changes), self.assertRaises(DataError):
                simulate(self.spec(**changes))

    def test_duplicate_out_of_horizon_and_post_expiry_contributions_rejected(self):
        event = {'id': 'demo', 'date': '2026-01-03', 'amount': '1', 'source_reference': 'Plano'}
        for events in ([event, event], [dict(event, date='2026-01-01')], [dict(event, date='2026-02-01')], [dict(event, source_reference='')]):
            with self.assertRaises(DataError): simulate(self.spec(contributions=events))
        with self.assertRaises(DataError): simulate(self.spec(expires_on='2026-01-03', contributions=[event]))

    def test_leap_day_and_expiry_do_not_renew_funds(self):
        result = simulate(self.spec(reference_date='2028-02-28', expires_on='2028-03-01', horizon_days=3, daily_spend='1'))
        self.assertEqual(result['daily'][0]['date'], '2028-02-29')
        self.assertEqual(result['daily'][1]['closing_balance'], '0.000000000000000000')
        self.assertEqual(result['daily'][2]['uncovered_amount'], '1.000000000000000000')
