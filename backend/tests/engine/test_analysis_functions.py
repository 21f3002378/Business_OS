# ruff: noqa: E501
"""The functions of the analysis, on fixed tables (sprint 44, S44-04). No database, no model."""

import json
import re
from datetime import date, timedelta

import pandas as pd
import pytest

from app.engine.catalog.paths import catalog_file
from app.engine.tools.analysis import functions as fx
from app.engine.tools.analysis.datasets import _typed, docs, values_of

# A Tuesday
TODAY = date(2026, 12, 15)


def sales(rows):
    """rows: (day, customer, channel, product, quantity, amount_in_rupees)"""
    frame = pd.DataFrame(
        [
            {
                "day": day,
                "customer": customer,
                "channel": channel,
                "product": product,
                "quantity": quantity,
                "amount": rupees * 100,
            }
            for day, customer, channel, product, quantity, rupees in rows
        ]
    )
    return _typed(docs()["sales"], frame)


def money(rows):
    """rows: (day, direction, category, rupees)"""
    frame = pd.DataFrame(
        [
            {
                "day": day,
                "direction": way,
                "category": cat,
                "customer": None,
                "amount": rupees * 100,
            }
            for day, way, cat, rupees in rows
        ]
    )
    return _typed(docs()["money"], frame)


def run(function, frame, dataset, settings, *, today=TODAY, language="en"):
    doc = docs()[dataset]
    values = {c.key: values_of(frame, c.key) for c in doc.columns if c.kind == "list"}
    problems = fx.check_choice(doc, function, settings, values)
    assert problems == [], problems
    return fx.run(function, frame, doc, settings, today=today, language=language)


def texts(result):
    return [line.text for line in result.facts]


def weekly(start_monday, amounts):
    return [
        (start_monday + timedelta(weeks=i), "A", "market", "Rose", 1, amount)
        for i, amount in enumerate(amounts)
    ]


# --- Periods ---------------------------------------------------------------------------------


def test_periods_start_weeks_on_monday_and_end_today():
    assert fx.period_range("last_7_days", TODAY) == (date(2026, 12, 9), TODAY)
    assert fx.period_range("last_8_weeks", TODAY) == (date(2026, 10, 26), TODAY)
    assert fx.period_range("this_month", TODAY) == (date(2026, 12, 1), TODAY)
    assert fx.period_range("last_month", TODAY) == (date(2026, 11, 1), date(2026, 11, 30))
    assert fx.period_range("last_quarter", TODAY) == (date(2026, 7, 1), date(2026, 9, 30))
    assert fx.period_range("all", TODAY) == (None, None)
    assert fx.previous_range("this_month", TODAY, "previous_period") == (
        date(2026, 11, 1),
        date(2026, 11, 15),
    )
    assert fx.previous_range("last_30_days", TODAY, "previous_period") == (
        date(2026, 10, 17),
        date(2026, 11, 15),
    )
    assert fx.previous_range("this_month", TODAY, "same_period_last_year")[0] == date(2025, 12, 1)


# --- Checking a choice -----------------------------------------------------------------------


def test_a_choice_outside_the_lists_is_refused():
    doc = docs()["sales"]
    check = lambda f, s: fx.check_choice(doc, f, s, {"product": ["Rose"]})  # noqa: E731
    assert check("magic", {})
    assert check("trend", {"measure": "product"})
    assert check("trend", {"measure": "amount", "period": "last_century"})
    assert check("top_n", {"measure": "amount"})  # by is needed
    assert check("top_n", {"by": "amount", "measure": "amount"})  # by is not a list column
    assert check("top_n", {"by": "product", "measure": "amount", "n": 99})
    assert check("top_n", {"by": "product", "measure": "amount", "only": {"product": "Nothing"}})
    assert check("funnel", {})  # sales has no steps
    assert check("trend", {"measure": "amount", "colour": "red"})
    assert not check("top_n", {"by": "product", "measure": "amount", "only": {"product": "Rose"}})
    assert check("compare_periods", {"measure": "amount", "period": "all"})
    assert check("forecast_simple", {"measure": "amount", "grain": "day"})


# --- The functions ---------------------------------------------------------------------------


def test_total_adds_up_and_counts():
    frame = sales(
        [
            (date(2026, 12, 1), "A", "market", "Rose", 2, 900),
            (date(2026, 12, 2), "B", "market", "Jar", 1, 450),
        ]
    )
    result = run("total", frame, "sales", {"measure": "amount", "period": "last_30_days"})
    assert texts(result) == ["Total amount in the last 30 days: ₹1,350."]
    counted = run("total", frame, "sales", {"how": "count"})
    assert texts(counted) == ["Number of records in all the records: 2."]
    by = run("total", frame, "sales", {"measure": "quantity", "by": "product"})
    assert by.table[0] == {"name": "Rose", "value": 2}


def test_trend_marks_the_period_not_finished_as_so_far():
    # Weeks of 26 Oct to 7 Dec are over; the week of 14 Dec goes on
    frame = sales(weekly(date(2026, 10, 26), [100, 100, 100, 100, 100, 100, 200, 300]))
    result = run(
        "trend", frame, "sales", {"measure": "amount", "grain": "week", "period": "last_8_weeks"}
    )
    lines = texts(result)
    assert lines[0].startswith("Amount by week: the first full week (26 Oct) was ₹100")
    assert "the last full week (7 Dec) was ₹200" in lines[0]
    assert "That is ₹100 more, 100% more." in lines
    assert any(each == "The week of 14 Dec is not finished yet: ₹300 so far." for each in lines)
    assert result.table[-1]["so_far"] is True and result.table[0]["so_far"] is False
    assert result.chart["type"] == "line" and len(result.chart["labels"]) == 8
    assert result.chart["so_far_last"] is True


def test_trend_cut_by_the_period_does_not_count_the_first_part_week():
    frame = sales([(date(2026, 12, 10), "A", "market", "Rose", 1, 80)])
    result = run(
        "trend", frame, "sales", {"measure": "amount", "grain": "week", "period": "last_7_days"}
    )
    # The window starts on a Wednesday: the week of 7 Dec is cut at its start and not full
    assert result.chart["labels"][0] == "7 Dec"
    assert not any("first full week" in each for each in texts(result))


def test_compare_periods_says_the_change_in_percent():
    frame = money(
        [
            (date(2026, 11, 5), "in", "Sales", 3890),
            (date(2026, 12, 5), "in", "Sales", 4520),
            (date(2026, 12, 6), "out", "Rent", 999),
        ]
    )
    result = run(
        "compare_periods",
        frame,
        "money",
        {"measure": "amount", "only": {"direction": "in"}, "period": "this_month"},
    )
    assert texts(result) == [
        "Amount this month so far: ₹4,520.",
        "The period before: ₹3,890.",
        "That is ₹630 more, 16% more.",
    ]
    assert result.chart["labels"] == ["The period before", "This month so far"]


def test_compare_periods_from_nothing_and_unchanged():
    frame = money([(date(2026, 12, 5), "in", "Sales", 100)])
    result = run("compare_periods", frame, "money", {"measure": "amount", "period": "this_month"})
    assert "The period before had nothing." in texts(result)
    same = money([(date(2026, 11, 5), "in", "Sales", 100), (date(2026, 12, 5), "in", "Sales", 100)])
    assert "That did not change." in texts(
        run("compare_periods", same, "money", {"measure": "amount", "period": "this_month"})
    )


def test_top_n_lowest_first():
    frame = sales(
        [
            (date(2026, 12, 1), "A", "market", "Rose", 12, 100),
            (date(2026, 12, 2), "A", "market", "Jar", 4, 100),
            (date(2026, 12, 3), "A", "market", "Gift", 20, 100),
            (date(2026, 12, 4), "A", "market", "Lamp", 1, 100),
        ]
    )
    settings = {
        "by": "product",
        "measure": "quantity",
        "n": 2,
        "lowest": True,
        "period": "last_30_days",
    }
    result = run("top_n", frame, "sales", settings)
    assert [row["name"] for row in result.table] == ["Lamp", "Jar"]
    assert result.chart["lowest_first"] is True
    assert texts(result)[0] == "Lamp: 1, 2.7% of all pieces in the last 30 days."
    top = run("top_n", frame, "sales", settings | {"lowest": False})
    assert top.table[0]["name"] == "Gift"


def test_share_puts_the_rest_into_others_after_six():
    names = ["a", "b", "c", "d", "e", "f", "g", "h"]
    frame = sales(
        [(date(2026, 12, 1), "A", "market", name, 1, 100 - i) for i, name in enumerate(names)]
    )
    result = run("share", frame, "sales", {"by": "product", "measure": "amount"})
    assert len(result.table) == 6 and result.table[-1]["name"] == "Others"
    assert sum(row["share"] for row in result.table) == pytest.approx(100, abs=0.1)
    assert result.chart["type"] == "donut"
    assert any(each.startswith("All the others together") for each in texts(result))
    few = run("share", frame.head(3), "sales", {"by": "product", "measure": "amount"})
    assert len(few.table) == 3 and few.chart["type"] == "donut"


def test_moving_average_smooths_the_weeks():
    frame = sales(weekly(date(2026, 10, 5), [100, 200, 300, 400, 100, 100, 100, 100, 100]))
    result = run(
        "moving_average",
        frame,
        "sales",
        {"measure": "amount", "grain": "week", "window": 4, "period": "last_12_months"},
    )
    assert "moving average of 4 weeks is" in texts(result)[0]
    assert len(result.chart["series"]) == 2


def test_forecast_is_always_labelled_a_guess_and_never_below_zero():
    # Falling by ₹60 a week from ₹300: a straight line would go below zero
    frame = sales(weekly(date(2026, 10, 26), [300, 240, 180, 120, 60, 0, 0]))
    result = run(
        "forecast_simple", frame, "sales", {"measure": "amount", "grain": "week", "ahead": 4}
    )
    assert result.guess is True
    assert all(value >= 0 for value in result.chart["series"][1]["values"])
    assert result.chart["series"][1]["guess"].count(True) == 4
    assert all("rough guess" in each.lower() for each in texts(result))
    assert result.chart["series"][1]["label"] == "A rough guess"


def test_forecast_follows_a_straight_line():
    frame = sales(weekly(date(2026, 10, 26), [100, 200, 300, 400, 500, 600, 700]))
    result = run(
        "forecast_simple", frame, "sales", {"measure": "amount", "grain": "week", "ahead": 2}
    )
    # The weeks of 26 Oct to 7 Dec (7) are over; the next ones continue the line: 800 and 900
    values = [
        v
        for v, g in zip(
            result.chart["series"][1]["values"], result.chart["series"][1]["guess"], strict=True
        )
        if g
    ]
    assert [round(each / 100) for each in values] == [800, 900]


def test_forecast_with_too_few_periods_says_not_enough():
    frame = sales(weekly(date(2026, 11, 23), [100, 100]))
    result = run("forecast_simple", frame, "sales", {"measure": "amount", "grain": "week"})
    assert result.empty and result.guess
    assert "not enough history for even a rough guess" in texts(result)[0]


def test_outliers_use_the_median_not_the_mean():
    amounts = [100, 102, 98, 101, 99, 100, 5000]
    frame = sales(
        [(date(2026, 12, 1), "A", "market", f"p{i}", 1, value) for i, value in enumerate(amounts)]
    )
    result = run("outliers", frame, "sales", {"measure": "amount", "by": "product"})
    assert texts(result) == ["p6: ₹5,000 is far from the usual ₹100."]
    calm = run("outliers", frame.head(6), "sales", {"measure": "amount", "by": "product"})
    assert texts(calm) == ["No value is far from the usual ₹100."]


def test_pareto_counts_how_many_make_80_percent():
    amounts = [500, 300, 100, 50, 30, 20]
    frame = sales(
        [(date(2026, 12, 1), "A", "market", f"p{i}", 1, value) for i, value in enumerate(amounts)]
    )
    result = run("pareto", frame, "sales", {"by": "product", "measure": "amount"})
    assert texts(result)[0] == "2 of 6 make 80% of all amount in all the records."
    assert result.table[1]["running"] == 80.0


def test_funnel_counts_each_stage_and_the_share_from_the_one_before():
    doc = docs()["orders"]
    day = pd.Timestamp
    frame = _typed(
        doc,
        pd.DataFrame(
            [
                {
                    "day": day(2026, 12, 1),
                    "client": "A",
                    "asked": day(2026, 12, 1),
                    "quoted": day(2026, 12, 2),
                    "accepted": day(2026, 12, 3),
                    "delivered": day(2026, 12, 8),
                    "paid": day(2026, 12, 9),
                },
                {
                    "day": day(2026, 12, 2),
                    "client": "B",
                    "asked": day(2026, 12, 2),
                    "quoted": day(2026, 12, 3),
                    "accepted": day(2026, 12, 4),
                    "delivered": None,
                    "paid": None,
                },
                {
                    "day": day(2026, 12, 3),
                    "client": "C",
                    "asked": day(2026, 12, 3),
                    "quoted": day(2026, 12, 4),
                    "accepted": None,
                    "delivered": None,
                    "paid": None,
                },
                {
                    "day": day(2026, 12, 4),
                    "client": "D",
                    "asked": day(2026, 12, 4),
                    "quoted": None,
                    "accepted": None,
                    "delivered": None,
                    "paid": None,
                },
            ]
        ),
    )
    result = fx.run("funnel", frame, doc, {"period": "last_90_days"}, today=TODAY)
    assert texts(result) == [
        "Asked: 4.",
        "Quoted: 3, 75% of the step before.",
        "Accepted: 2, 67% of the step before.",
        "Delivered: 1, 50% of the step before.",
        "Paid: 1, 100% of the step before.",
    ]
    assert result.chart["labels"] == ["Asked", "Quoted", "Accepted", "Delivered", "Paid"]


def test_repeat_customers_counts_orders_in_the_period():
    frame = sales(
        [
            (date(2026, 12, 1), "Asha", "market", "Rose", 1, 100),
            (date(2026, 12, 1), "Asha", "market", "Jar", 1, 50),  # the same order
            (date(2026, 12, 5), "Asha", "market", "Rose", 1, 100),
            (date(2026, 12, 6), "Bina", "market", "Rose", 1, 100),
            (date(2026, 10, 1), "Bina", "market", "Rose", 1, 100),  # outside the period
        ]
    )
    result = run("repeat_customers", frame, "sales", {"least_orders": 2, "period": "last_30_days"})
    assert [row["name"] for row in result.table] == ["Asha"]
    assert result.table[0]["orders"] == 2 and result.table[0]["amount"] == 25000
    assert (
        texts(result)[0]
        == "1 came back with 2 or more orders in the last 30 days. They brought 71% of all the money."
    )
    assert result.facts[1].contact is True and result.facts[1].about == "Asha"
    none = run("repeat_customers", frame, "sales", {"least_orders": 3, "period": "last_30_days"})
    assert texts(none) == ["Nobody came back with 3 or more orders in the last 30 days."]


def test_earnings_an_hour_leaves_out_rows_without_hours_and_says_how_many():
    doc = docs()["jobs"]
    rows = [
        ("Logo", 10_000, 2.0),
        ("Logo", 10_000, 3.0),
        ("Edit", 40_000, 4.0),
        ("Edit", 5_000, None),
        ("Edit", 5_000, None),
    ]
    frame = _typed(
        doc,
        pd.DataFrame(
            [
                {
                    "day": pd.Timestamp(2026, 12, 1),
                    "client": "X",
                    "service": s,
                    "quantity": 1,
                    "amount": a * 100,
                    "days": 3,
                    "rounds": 1,
                    "hours": h,
                }
                for s, a, h in rows
            ]
        ),
    )
    result = fx.run(
        "earnings_an_hour", frame, doc, {"by": "service", "period": "last_90_days"}, today=TODAY
    )
    assert result.table[0]["name"] == "Edit" and result.table[0]["per_hour"] == 10_000 * 100
    assert texts(result)[0] == "Edit: ₹10,000 an hour, from 4 hours of work."
    assert "Across all of them together: ₹6,667 an hour." in texts(result)
    assert result.note == "2 records had no hours and are left out."
    nothing = fx.run(
        "earnings_an_hour", frame.assign(hours=None), doc, {"by": "service"}, today=TODAY
    )
    assert nothing.empty


def test_money_stays_whole_paise_until_the_fact_line():
    frame = money([(date(2026, 12, 1), "in", "Sales", 1)])
    frame.loc[0, "amount"] = 12_345  # ₹123.45
    result = run("total", frame, "money", {"measure": "amount"})
    assert result.table[0]["value"] == 12_345 and isinstance(result.table[0]["value"], int)
    # Whole rupees from ₹100 up, paise below it
    assert texts(result)[0].endswith("₹123.")
    small = frame.copy()
    small.loc[0, "amount"] = 4_550
    assert texts(run("total", small, "money", {"measure": "amount"}))[0].endswith("₹45.50.")


def test_no_records_say_so_and_make_no_chart():
    result = run(
        "trend",
        sales([(date(2020, 1, 1), "A", "market", "Rose", 1, 5)]),
        "sales",
        {"measure": "amount", "period": "last_30_days"},
    )
    assert result.empty and texts(result) == ["There are no records for this in the chosen time."]
    assert result.chart["type"] == "table"


def test_every_function_in_the_data_file_has_code_and_the_other_way():
    assert set(fx.function_docs()) == set(fx.FUNCTIONS)


def test_fact_lines_in_hindi_have_the_same_numbers():
    frame = money(
        [
            (date(2026, 11, 5), "in", "Sales", 3890),
            (date(2026, 12, 5), "in", "Sales", 4520),
        ]
    )
    settings = {"measure": "amount", "only": {"direction": "in"}, "period": "this_month"}
    english = run("compare_periods", frame, "money", settings)
    hindi = run("compare_periods", frame, "money", settings, language="hi")
    digits = lambda result: [re.findall(r"₹?[\d,]+", line.text) for line in result.facts]  # noqa: E731
    assert digits(english) == digits(hindi)
    assert any(re.search(r"[\u0900-\u097f]", line.text) for line in hindi.facts)


def test_every_word_template_exists_in_both_languages_with_the_same_fields():
    words = json.loads(catalog_file("analysis", "words.json").read_text(encoding="utf-8"))["facts"]
    assert set(words["en"]) == set(words["hi"])
    field = re.compile(r"{(\w+)}")
    for key, english in words["en"].items():
        if isinstance(english, str):
            assert set(field.findall(english)) == set(field.findall(words["hi"][key])), key
