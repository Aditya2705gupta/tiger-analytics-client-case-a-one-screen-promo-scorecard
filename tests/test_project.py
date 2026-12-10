import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import text

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from generate_dataset import generate  # noqa: E402
from helpers import SCHEMA, engine, load, queries, run, write_app_data  # noqa: E402

neon = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (ROOT / ".env").exists(),
                          reason="needs DATABASE_URL (Neon)")


def test_data_reproduces():
    first = {p.name: p.read_text() for p in generate().glob("*.csv")}
    assert first == {p.name: p.read_text() for p in generate().glob("*.csv")}


def test_queries_are_named():
    assert queries(), "sql/queries.sql has no '-- name:' queries"


@neon
def test_every_query_runs_on_neon():
    generate()
    load()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"


@neon
def test_flags_match_the_known_truth():
    r = run("check_against_truth").iloc[0]
    assert r.wrong_red == 0 and r.wrong_green == 0


@neon
def test_prototype_scores_like_the_sql():
    write_app_data()
    js = ('const score=require("./app/score.js");const d=require("./app/data.json").views.scorecard;'
          'console.log(JSON.stringify(d.map(p=>({...score(p,true),sql:p.flag,sqlNet:p.net_margin}))))')
    rows = json.loads(subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    assert len(rows) == 48
    for r in rows:
        assert r["flag"] == r["sql"] and abs(r["net"] - r["sqlNet"]) < 0.01


# Three hand-made scenarios through the same SQL views. One SKU: price $4, cost $2, so $2 margin a unit; 1,000
# units in an ordinary week. Everything happens in one transaction that is rolled back.
def scenario(promos, special_weeks, weeks=20):
    """promos: (id, start week number, weeks, discount, fee). special_weeks: {week number: units}."""
    day = lambda i: pd.Timestamp("2026-01-05") + pd.Timedelta(weeks=i)
    frames = {
        "sales_weekly": pd.DataFrame([{"week_start": day(i).date().isoformat(), "retailer": "R", "sku_id": "S",
                                       "units": special_weeks.get(i, 1000)} for i in range(weeks)]),
        "sku_costs": pd.DataFrame([{"sku_id": "S", "valid_from": "2026-01-05", "net_price": 4.0, "unit_cost": 2.0}]),
        "promotions": pd.DataFrame([{"promo_id": p, "retailer": "R", "brand": "B", "mechanic": "M", "weeks": n,
                                     "start_week": day(s).date().isoformat(), "discount_pct": d, "fixed_fee": f}
                                    for p, s, n, d, f in promos]),
        "promo_skus": pd.DataFrame([{"promo_id": p[0], "sku_id": "S"} for p in promos]),
    }
    test_schema = SCHEMA[:50] + "_scenario"  # Postgres cuts names at 63 characters
    with engine().connect() as con:
        tx = con.begin()
        try:
            con.execute(text(f'CREATE SCHEMA "{test_schema}"'))
            con.execute(text(f'SET LOCAL search_path TO "{test_schema}"'))
            for name, df in frames.items():
                df.to_sql(name, con, schema=test_schema, index=False)
            con.execute(text((ROOT / "sql" / "views.sql").read_text()))
            return pd.read_sql(text("SELECT * FROM promo_scorecard ORDER BY promo_id"), con)
        finally:
            tx.rollback()


@neon
def test_scenario_deep_discount_raises_sales_and_loses_money():
    # 2 weeks at 25% off, 1,600 units a week. Extra margin 1,200 x $2 = 2,400; discount 3,200 x $1 = 3,200; fee 500.
    r = scenario([("A", 10, 2, 0.25, 500)], {10: 1600, 11: 1600}).iloc[0]
    assert r.uplift == pytest.approx(0.6)
    assert r.net_margin == pytest.approx(2400 - 3200 - 500)
    assert r.flag == "Lost money"


@neon
def test_scenario_quiet_weeks_after_turn_profit_into_loss():
    # Display only, 1,600 a week: 2,400 - 1,000 fee = +1,400. The next two weeks sell 500 each: -2,000. Net -600.
    r = scenario([("A", 10, 2, 0.0, 1000)], {10: 1600, 11: 1600, 12: 500, 13: 500}).iloc[0]
    assert r.net_margin - r.after_margin == pytest.approx(1400)
    assert r.net_margin == pytest.approx(-600)
    assert r.flag == "Lost money"


@neon
def test_scenario_no_ordinary_weeks_is_not_scored():
    # Three-week promotions back to back from week 3: the first and second have only three ordinary weeks before them.
    r = scenario([("A", 3, 3, 0.1, 100), ("B", 6, 3, 0.1, 100)], {})
    assert list(r.flag) == ["Not scored", "Not scored"]
    assert r.net_margin.isna().all()
