from pipeline.run import _leadership_note
from pipeline.sources.ats_boards import _ashby_salary
from pipeline.sources.pay import parse_salary


def test_parse_salary_formats():
    assert parse_salary("$180,000 - $233,000") == (180000, 233000)
    assert parse_salary("$180K – $233K") == (180000, 233000)
    assert parse_salary("$95.5k/yr") == (95500, None)
    assert parse_salary("$45 - $60 per hour") == (None, None)
    assert parse_salary("") == (None, None)


def test_ashby_prefers_structured_salary():
    comp = {"summaryComponents": [
        {"compensationType": "Equity", "interval": "NONE", "minValue": 0.1},
        {"compensationType": "Salary", "interval": "1 YEAR", "minValue": 180000, "maxValue": 233000}]}
    assert _ashby_salary(comp, "") == (180000, 233000)
    assert _ashby_salary({}, "$180K – $233K") == (180000, 233000)
    gbp = {"summaryComponents": [{"compensationType": "Salary", "interval": "1 YEAR", "currencyCode": "GBP",
                                  "minValue": 120000, "maxValue": 140000}]}
    assert _ashby_salary(gbp, "£120K – £140K") == (None, None)


def test_leadership_note():
    lead = {"leadership": {"reason": "JD asks for workshops"}}
    assert _leadership_note({"leadership": None}, {"trims": []}) == "omitted (JD does not ask for it)"
    assert _leadership_note(lead, {"trims": []}) == "included (JD asks for workshops)"
    assert _leadership_note(lead, {"trims": ["coursework", "leadership_section"]}) == \
        "picked (JD asks for workshops), then trimmed for one page"
