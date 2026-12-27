import pandas as pd
import pytest

from docs.comparisons.panel_audit import compare, crosswalk, raw_index


def test_same_overlap_can_hide_replaced_partners():
    raw = [('t1', 'a'), ('t1', 'b'), ('t2', 'c'), ('t2', 'd'), ('t2', 'e')]
    before = crosswalk(raw, {'t2': {'c': 'a', 'd': 'b'}})
    after = crosswalk(raw, {'t2': {'c': 'b', 'd': 'a'}})
    report, lost, gained = compare(before, after)
    assert len(lost) == len(gained) == 2
    assert report.changed.sum() == 4
    assert report.renamed.sum() == 2


def test_observation_changes_and_pure_rename():
    before = crosswalk([('x', 'a'), ('y', 'b'), ('z', 'c')], {'y': {'b': 'a'}, 'z': {'c': 'a'}})
    after = crosswalk([('x', 'a'), ('y', 'b'), ('z', 'd')], {'x': {'a': 'b'}})
    report, lost, gained = compare(before, after)
    assert not lost and not gained
    assert report.renamed.sum() == 2
    assert report.status.value_counts().to_dict() == {'common': 2, 'added': 1, 'dropped': 1}


@pytest.mark.parametrize('keys,mapping', [
    ([('x', 'a'), ('x', 'a')], {}),
    ([('x', 'a'), ('x', 'b')], {'x': {'b': 'a'}}),
    ([('x', None)], {}),
])
def test_refuse_ambiguous_records(keys, mapping):
    with pytest.raises(ValueError):
        crosswalk(keys, mapping)


def test_market_does_not_define_household():
    full = crosswalk([('x', 'a')], {'x': {'a': 'b'}})
    index = pd.MultiIndex.from_tuples([('b', 'x', 'North'), ('b', 'x', 'East')],
                                     names=['i', 't', 'm'])
    with pytest.raises(ValueError):
        raw_index(pd.Series([1, 2], index=index), full)
    assert raw_index(pd.Series([1], index=index[:1]), full).index.tolist() == [('x', 'a')]


def test_double_claim_in_json_fails_before_last_value_can_win(tmp_path):
    from docs.comparisons.panel_audit import load_mapping

    path = tmp_path / 'updated_ids.json'
    path.write_text('{"x": {"a": "b", "a": "c"}}')
    with pytest.raises(ValueError, match='duplicate'):
        load_mapping(path)


def test_predecessors_match_same_later_interview_and_earlier_wave():
    from docs.comparisons.panel_audit import predecessor_changes

    old = {(('1', 'a'), ('2', 'c')), (('1', 'a'), ('3', 'd'))}
    new = {(('1', 'b'), ('2', 'c')), (('2', 'c'), ('3', 'd'))}
    index = pd.MultiIndex.from_tuples([('1', 'a'), ('1', 'b'), ('2', 'c'), ('3', 'd')])
    values = pd.DataFrame({'market': ['North', 'West', 'West', 'West'],
                           'Rural': [1, 0, 0, 0], 'w': [0., 1., 1.5, 2.]}, index=index)
    changes = predecessor_changes(old, new, values)
    assert len(changes) == 1
    row = changes.iloc[0]
    assert row['adjacent']
    assert (row.market_old, row.market_new) == (False, True)
    assert (row.Rural_old, row.Rural_new) == (False, True)
    assert (row.gap_old, row.gap_new) == (1.5, 0.5)
    assert predecessor_changes(old, set(), values).empty
