from types import SimpleNamespace

import pandas as pd

from src import lsms_inputs as inputs


def test_legacy_country_keeps_parquet_and_existing_api(monkeypatch):
    def country(name, use_parquet=False):
        assert (name, use_parquet) == ('Uganda', True)
        return SimpleNamespace(food_expenditures=lambda: 'legacy expenditures')

    monkeypatch.setattr(inputs.ll, 'Country', country)
    uga = inputs.uganda_country()
    assert inputs.uganda_table(uga, 'food_expenditures', basis='total') == 'legacy expenditures'


def test_new_country_uses_regional_markets_and_retains_source(monkeypatch):
    def country(name):
        assert name == 'Uganda'
        return SimpleNamespace(food_expenditures=expenditures)

    def expenditures(market, basis):
        assert (market, basis) == ('Region', 'total')
        index = pd.MultiIndex.from_tuples(
            [('2005-06', 'Central', 'a', 'Maize (cobs)', 'produced'),
             ('2005-06', None, 'b', 'Maize (cobs)', 'purchased')],
            names=['t', 'm', 'i', 'j', 's'],
        )
        return pd.DataFrame({'Expenditure': [12, 8]}, index=index)

    monkeypatch.setattr(inputs.ll, 'Country', country)
    frame = inputs.uganda_table(inputs.uganda_country(), 'food_expenditures', basis='total')
    assert frame.index.names == ['i', 't', 'm', 'j', 's']
    assert frame.index.tolist() == [('a', '2005-06', 'Central', 'Maize (cobs)', 'produced')]
    assert frame['Expenditure'].tolist() == [12]
    summary = inputs.uganda_table(inputs.uganda_country(), 'food_expenditures',
                                  basis='total', keep_unlabelled=True)
    assert summary.index.get_level_values('m').isna().sum() == 1


def test_current_shocks_keep_coping_values_and_move_shock_to_column(monkeypatch):
    monkeypatch.setattr(inputs, 'legacy_lsms', lambda: False)
    index = pd.MultiIndex.from_tuples(
        [('a', '2005-06', 'Central', 'Drought')], names=['i', 't', 'm', 'Shock'],
    )
    frame = pd.DataFrame({'AffectedIncome': [1], 'HowCoped0': ['Worked in self-employment']}, index=index)
    country = SimpleNamespace(shocks=lambda market: frame)
    result = inputs.shock_records(country)
    assert result.index.names == ['i', 't', 'm']
    assert result.iloc[0].to_dict() == {
        'EffectedIncome': 1, 'HowCoped0': 'Worked in self-employment', 'Shock': 'Drought',
    }


def test_current_reported_prices_keep_the_source_distinction(monkeypatch):
    monkeypatch.setattr(inputs, 'legacy_lsms', lambda: False)

    def food_prices(market, units):
        assert (market, units) == ('Region', 'kgprice')
        index = pd.MultiIndex.from_tuples(
            [('a', '2005-06', 'Central', 'Maize', 'Heap', 'purchased'),
             ('a', '2005-06', 'Central', 'Maize', 'Heap', 'produced')],
            names=['i', 't', 'm', 'j', 'u', 's'],
        )
        return pd.DataFrame({'Price': [12, 8]}, index=index)

    result = inputs.food_prices(SimpleNamespace(food_prices=food_prices))
    assert result.index.get_level_values('u').tolist() == ['Heap']
    assert result.iloc[0].to_dict() == {'market': 12, 'farmgate': 8}
