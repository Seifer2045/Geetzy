"""The cron only calls /internal/sweep when public.sweep_due() says there is work. That SQL copies the sweep's time
limits; if they drift apart, work could wait (SQL limit longer) or the backend could be woken for nothing. Each limit in
the migration is tagged `-- <module>.<CONSTANT>`; this test checks every tag against the Python value."""
import re
from datetime import timedelta
from pathlib import Path

from app import pipeline
from app.reverse import service as analyzer
from app.studio import service as studio

MIGRATION = Path(__file__).resolve().parents[2] / "supabase" / "migrations" / "20261222000000_cron_savings.sql"
MODULES = {"pipeline": pipeline, "studio": studio, "analyzer": analyzer}
UNITS = {"second": 1, "minute": 60, "hour": 3600}


def _tagged_lines():
    sql = MIGRATION.read_text(encoding="utf-8")
    body = sql.split("function public.sweep_due()", 1)[1].split("$$;", 1)[0]
    return [m for m in re.finditer(r"^(?P<line>.*?)--\s*(?P<mod>\w+)\.(?P<name>[A-Z_]+)\s*$", body, re.M)]


def test_every_sweep_limit_matches_python():
    tags = _tagged_lines()
    assert len(tags) == 8  # every time limit is tagged (campaigns have none)
    for m in tags:
        value = getattr(MODULES[m["mod"]], m["name"])
        line = m["line"]
        if isinstance(value, timedelta):
            n, unit = re.search(r"interval '(\d+) (second|minute|hour)s?'", line).groups()
            assert int(n) * UNITS[unit] == value.total_seconds(), f"{m['mod']}.{m['name']}: SQL says {n} {unit}s"
        else:
            assert re.search(rf"<\s*{value}\)", line), f"{m['mod']}.{m['name']} = {value} not found in: {line.strip()}"


def test_the_cron_calls_the_backend_only_when_due():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "call_backend('/internal/sweep') where public.sweep_due()" in sql
    assert "cron.unschedule" in sql and "'geetzy-daily-stats'" in sql
