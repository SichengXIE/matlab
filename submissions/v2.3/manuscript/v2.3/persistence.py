"""Repeat the signed stale-permit probe in temporary journals on macOS."""
import json
import platform
import sqlite3
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'quantum_avionics/reproduce'))
from uav_tase_manuscript_20261028.analysis import gate_comparison as gate

def run():
    if platform.system() != 'Darwin':
        raise RuntimeError('This fullfsync comparison requires macOS')
    connect = sqlite3.connect
    rows = []
    configs = set()
    def configured(*args, **kwargs):
        db = connect(*args, **kwargs)
        if enabled:
            db.execute('PRAGMA fullfsync=ON')
        db.execute('PRAGMA synchronous=FULL')
        settings = tuple(db.execute('PRAGMA '+k).fetchone()[0]
                         for k in ('journal_mode','synchronous','fullfsync'))
        assert settings == ('delete',2,enabled), settings
        configs.add(settings)
        return db

    with gate.provider_session('ACCEPT') as provider:
        for rep in range(12):
            for copies in (0,32,256):
                for enabled in (rep % 2, 1 - rep % 2):
                    with patch.object(sqlite3, 'connect', configured):
                        row = gate.stale_effect_probe(provider, copies)
                    rows.append(dict(rep=rep,fullfsync=enabled,**row))
    print(json.dumps(dict(platform=platform.platform(),sqlite=sqlite3.sqlite_version,
                          settings=sorted(configs),rows=rows,
                          summaries=[{k:gate.interval([r[k] for r in rows if r['fullfsync']==f])
                                      for k in ('wall_commit_ms','wall_first_effect_rejection_ms')}
                                     for f in (0,1)]),indent=2))

if __name__ == '__main__':
    run()
