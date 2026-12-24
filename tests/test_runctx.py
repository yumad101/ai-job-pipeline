from pipeline.runctx import HARD_MAX, make_settings, parse_locations, select

P = {"daily_cap": 10, "lookback_hours": 26}


def test_defaults_match_morning_run():
    s = make_settings(P)
    assert (s["max"], s["min"], s["mode"], s["loc"], s["lookback_hours"]) == (10, 0, "fresh", None, 26)


def test_clamps_and_bad_input():
    s = make_settings(P, max_=999, min_=-3, mode="drop tables", lookback="lots")
    assert s["max"] == HARD_MAX and s["min"] == 0 and s["mode"] == "fresh" and s["lookback_hours"] == 26
    s = make_settings(P, max_=5, min_=50)
    assert s["min"] == 5 and s["mode"] == "both"          # min can't exceed max; min implies backlog top-up
    assert make_settings(P, lookback=1)["lookback_hours"] == 6
    assert make_settings(P, lookback=10_000)["lookback_hours"] == 168


def test_locations():
    assert parse_locations(None) is None and parse_locations("") is None
    assert parse_locations("Anywhere") == "any"
    assert parse_locations('"New York, Seattle , remote"') == ["new york", "seattle", "remote"]
    assert len(parse_locations("a,b,c,d,e,f,g")) == 5


def test_select_fresh_only_respects_max_and_floor():
    s = make_settings(P, max_=2)
    picked, info = select({"a": 90, "b": 80, "c": 70, "d": 30}, {"x": 99}, s)
    assert picked == ["a", "b"] and info["from_backlog"] == 0


def test_select_both_tops_up_to_min_from_backlog():
    s = make_settings(P, max_=10, min_=4)
    picked, info = select({"a": 90, "d": 30}, {"x": 70, "y": 60, "z": 20}, s)
    assert picked == ["a", "x", "y"]                      # d and z are under the fit floor
    assert info["shortfall"] == 1 and info["from_backlog"] == 2


def test_select_backlog_mode_ignores_fresh():
    s = make_settings(P, max_=2, mode="backlog")
    picked, _ = select({"a": 95}, {"x": 70, "y": 60, "w": 65}, s)
    assert picked == ["x", "w"]
