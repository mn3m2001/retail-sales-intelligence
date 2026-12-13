"""Regression checks for the bundled M5 snapshot. Run python -m unittest -v."""
import json
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from train_model import attach_target_history, build_lag_features, load_base_dataframe

ROOT = Path(__file__).resolve().parent
ART = ROOT / 'artifacts'


class ForecastTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_base_dataframe(ROOT / 'sales.db')
        cls.state = pd.read_csv(ART / 'latest_item_store_state.csv', parse_dates=['last_date'])

    def test_prior_year_is_relative_to_target(self):
        lookup = self.data.set_index(['store_id', 'item_id', 'date']).units_sold
        self.assertTrue(lookup.index.is_unique)
        self.assertEqual(len(self.state), 1050)
        for row in self.state.itertuples():
            target = row.last_date + pd.Timedelta(weeks=1)
            self.assertEqual(row.next_lag52, lookup[row.store_id, row.item_id, target - pd.Timedelta(weeks=52)])
        example = self.state.query("store_id == 'CA_1' and item_id == 'FOODS_1_004'")
        self.assertEqual(example.next_lag52.item(), 154)

    def test_missing_history_is_not_substituted(self):
        missing = attach_target_history(self.state.head(1).drop(columns='next_lag52'), self.data.head(0))
        self.assertTrue(missing.next_lag52.isna().all())

    def test_saved_metrics(self):
        metrics = json.loads((ART / 'model_metrics.json').read_text())
        meta = metrics['metadata']
        data = build_lag_features(self.data).dropna(subset=['sell_price','mean4','lag52'])
        test = data[data.date >= meta['test_start']].copy()
        self.assertEqual(len(test), meta['test_rows'])
        self.assertEqual(test.date.nunique(), meta['test_weeks'])
        self.assertEqual(meta['test_weeks'], 55)
        b = joblib.load(ART / 'gb_model.joblib')
        for k, codes in b['id_codes'].items():
            test[k] = test[k].map(codes)
        err = b['model'].predict(test[b['feature_cols']]).clip(0) - test.units_sold
        result = next(m for m in metrics['models'] if m['model'] == 'Gradient Boosting')
        self.assertEqual(round(abs(err).mean(), 2), result['MAE'])
        self.assertEqual(round(np.sqrt((err**2).mean()), 2), result['RMSE'])
        self.assertEqual(round(1 - (err**2).sum() / ((test.units_sold-test.units_sold.mean())**2).sum(), 3), result['R2'])

    def test_app(self):
        a = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=90).run()
        self.assertFalse(a.exception)
        self.assertEqual(len(a.tabs), 4)
        self.assertTrue(any("55-Week Test Period" in m.value for m in a.markdown))
        self.assertEqual(sum("29.6" in m.value for m in a.markdown if "Predicted" in m.value and "Units" in m.value), 2)
        self.assertEqual(next(i.value for i in a.number_input if 'lag52' in i.label),154)
        self.assertEqual(next(i.value for i in a.slider if i.key and i.key.startswith('fc_event_')), 0)
        self.assertEqual(next(i.value for i in a.slider if i.key and i.key.startswith('fc_snap_')), 0)
        a.selectbox(key='fc_store').select('TX_1').run()
        self.assertFalse(a.exception)
        calendar = pd.read_csv(ROOT / 'data/calendar.csv')
        week = calendar[calendar.date.between('2016-05-21', '2016-05-27')]
        self.assertEqual(len(week), 7)
        self.assertEqual(next(i.value for i in a.slider if i.key and i.key.startswith('fc_snap_TX_1_')),
                         week.snap_TX.sum())
        a.selectbox(key='sim_store').select('TX_1').run()
        self.assertFalse(a.exception)


if __name__ == '__main__':
    unittest.main()
