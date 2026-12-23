"""The two tables of the analysis (sprint 44, S44-05)."""

from app.services.accounts.data_export import company_tables, exported_tables


def test_new_tables_are_in_the_export_and_in_delete_everything():
    assert {"analysis_results", "analysis_sheets"} <= {each.name for each in company_tables()}
    assert {"analysis_results", "analysis_sheets"} <= {each.name for each in exported_tables()}


def test_a_result_and_a_sheet_can_be_kept(ctx, company_id, owner_id):
    from app.extensions import db
    from app.models.analysis import AnalysisResult, AnalysisSheet

    result = AnalysisResult(
        company_id=company_id,
        question="Are my sales going up?",
        asked_by="owner",
        user_id=owner_id,
        state="answered",
        sentences=["Sales went up."],
    )
    sheet = AnalysisSheet(
        company_id=company_id,
        name="Market days",
        file_name="market_days.xlsx",
        columns=[{"key": "day", "label": "Day", "kind": "date"}],
        rows=[["2026-01-02"]],
        row_count=1,
        user_id=owner_id,
    )
    db.session.add_all([result, sheet])
    db.session.commit()
    assert result.plain is False and sheet.state == "active"
