"""Exercise the Positron request path offline, using only synthetic inputs."""
import asyncio

import pandas as pd
import pytest

from src.shock_maps import render_shock_incidence as maps


def test_only_positron_tiles_receive_the_key():
    tile = maps.POSITRON + '5/11/9@2x.png'
    assert maps.tile_request(tile, 'dummy+key') == {'url': tile + '?key=dummy%2Bkey'}
    for unrelated in (tile.replace('https:', 'http:'),
                      tile.replace('.com/', '.com.example.org/'),
                      tile + '?query=1', maps.POSITRON + 'other.png',
                      'https://cdn.example.org/leaflet.js'):
        assert maps.tile_request(unrelated, 'dummy') == {}


def test_missing_or_empty_key_stops_before_browser(monkeypatch, tmp_path):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('LIBS', 'current')
    path = tmp_path / '.config/CovariateRiskSharing/carto-basemaps.key'
    path.parent.mkdir(parents=True)
    for token in (None, '', 'two values'):
        if token is not None:
            path.write_text(token)
        with pytest.raises(RuntimeError, match='CARTO Basemaps'):
            asyncio.run(maps._html_to_png(tmp_path / 'in.html', tmp_path / 'out.png'))


def test_saved_map_has_credits_and_no_key(monkeypatch, tmp_path):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('LIBS', 'current')
    path = tmp_path / '.config/CovariateRiskSharing/carto-basemaps.key'
    path.parent.mkdir(parents=True)
    path.write_text('offline-only-value\n')
    assert maps.carto_key() == 'offline-only-value'
    stats = pd.DataFrame(dict(lat=[0], lon=[0], Farmers=[1], Incidence=[.2], year=[2000]))
    html = maps.render_html(stats, 'flood', 'Flood', tmp_path).read_text()
    assert maps.POSITRON in html
    assert 'OpenStreetMap' in html and 'CARTO' in html
    assert 'offline-only-value' not in html and '?key=' not in html
