"""S45-01: teams in the catalog. The loader is strict, the state and the credits are code."""

import json
import uuid

import pytest
from studio import USER

from app.core.scope import scoped
from app.engine.catalog.paths import catalog_dir
from app.engine.catalog.workflow_files import _cached_workflows
from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import AuditEntry
from app.models.org import Department
from app.services.company import posts, teams
from app.services.company.building_blocks import building_blocks
from app.services.company.specs import get_role
from conftest import csrf_headers, login, make_company, make_staff, make_user

SOCIAL = {
    "key": "social_media",
    "version": 1,
    "title": "Social media team",
    "about": "Plans and writes what the business posts.",
    "department": "marketing",
    "posts": [{"post": "marketing_lead", "required": True}, {"post": "social_writer"}],
    "first_week": [
        "{marketing_lead} lists the five things to say.",
        "{social_writer} takes three photos.",
    ],
}


def write_team(folder, **changes):
    team = SOCIAL | changes
    (folder / f"{team['key']}.json").write_text(json.dumps(team), encoding="utf-8")
    return folder


def test_every_team_file_loads_and_names_only_real_posts_workflows_and_rules(app):
    with app.app_context():
        found = teams.load_teams(catalog_dir("teams"))
        assert sorted(found) == ["finance", "sales", "social_media", "studio", "support"]
        blocks = {block.key: block for block in building_blocks().members}
        workflows = _cached_workflows(app.config["WORKFLOWS_DATA_DIR"])
        for team in found.values():
            assert team.required
            for key in team.post_keys:
                assert blocks[key].department == team.department, (team.key, key)
            assert set(team.workflows) <= set(workflows)
            assert set(team.rules) <= teams.rules_of(team, workflows, blocks)
        # The studio's head work is a real job
        assert get_role("studio_lead").schedules


def test_a_post_of_another_department_is_refused(app, tmp_path):
    with app.app_context():
        write_team(tmp_path, posts=[{"post": "sales_manager", "required": True}], first_week=[
            "{sales_manager} lists the enquiries.", "{sales_manager} writes."
        ])  # fmt: skip
        with pytest.raises(teams.TeamError, match="one team is one department"):
            teams.load_teams(tmp_path)


def test_an_unknown_machine_ability_or_placeholder_is_refused(app, tmp_path):
    with app.app_context():
        write_team(tmp_path, needs={"machine": ["teleport"]})
        with pytest.raises(teams.TeamError, match="no machine can do 'teleport'"):
            teams.load_teams(tmp_path)

        write_team(tmp_path, first_week=["{nobody} starts.", "{social_writer} writes."])
        with pytest.raises(teams.TeamError, match="not a post of this team"):
            teams.load_teams(tmp_path)

        write_team(tmp_path, rules=["social_writer.posting"])
        with pytest.raises(teams.TeamError, match="no rule 'social_writer.posting'"):
            teams.load_teams(tmp_path)

        write_team(tmp_path, workflows=["quote"])
        with pytest.raises(teams.TeamError, match="needs 'sales_manager'"):
            teams.load_teams(tmp_path)


def test_team_state_says_which_need_is_missing_and_why(app, ctx, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    studio = teams.team_state(company_id, "studio")
    assert not studio.needs_met and not studio.set_up
    reasons = [need.reason for need in studio.needs if not need.met]
    assert reasons[0] == "This team needs the video pack: it comes with the Studio department."
    assert (
        "No machine has been seen that can cut and render video. See Control, Machines." in reasons
    )
    assert studio.missing_need == reasons[0]
    # The workflows are not there yet, and say which posts they wait for
    talking = next(each for each in studio.workflows if each.key == "video_talking_head")
    assert not talking.installed and "studio_lead" in talking.missing_for

    db.session.add(
        CompanyPack(company_id=company_id, pack_key="video", version=1, data_origin="entered")
    )
    db.session.commit()
    studio = teams.team_state(company_id, "studio")
    assert all(need.met for need in studio.needs if need.kind == "pack")

    sales = teams.team_state(company_id, "sales")
    assert sales.needs_met and sales.set_up
    quote = next(each for each in sales.workflows if each.key == "quote")
    # The quote is led by the CEO and asks the Finance manager: they come from other teams
    assert {"post": "finance_manager", "team": "finance"} in quote.comes_from
    assert {"post": "ceo", "team": None} in quote.comes_from

    social = teams.team_state(company_id, "social_media")
    assert social.needs_met and not social.set_up and not social.department_there


def test_credits_a_month_is_code_from_schedules_and_runs(app, ctx, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    finance = posts.get_post(company_id, "finance_manager")
    assert finance.credits_a_month > 0
    assert teams.credits_a_month(company_id, "finance") == finance.credits_a_month

    # The sales team: its posts' schedules, and 8 quotes a month at the price of the quote's
    # leader and of each work step
    sales = sum(
        posts.get_post(company_id, key).credits_a_month for key in ("sales_manager", "receptionist")
    )
    from app.services.work import credits

    workflow = _cached_workflows(app.config["WORKFLOWS_DATA_DIR"])["quote"]
    one = credits.price_for(workflow.lead.task_type, "normal") + sum(
        credits.price_for(step.task_type, "normal") for step in workflow.work_steps
    )
    assert one > 0
    assert teams.credits_a_month(company_id, "sales") == sales + 8 * one
    # The social media team: one month plan, four weeks, two exports and one clip order a
    # month, each at the price of its leader and its work steps (S46-01, S46-07 to S46-10)
    runs = teams.get_team("social_media").runs_a_month
    assert runs == {"social_month": 1, "social_week": 4, "social_stats": 2, "social_clips": 1}
    files = _cached_workflows(app.config["WORKFLOWS_DATA_DIR"])

    def price(key: str) -> int:
        workflow = files[key]
        return credits.price_for(workflow.lead.task_type, "normal") + sum(
            credits.price_for(step.task_type, "normal") for step in workflow.work_steps
        )

    assert price("social_month") > 0
    social = sum(
        posts.get_post(company_id, key).credits_a_month for key in ("social_manager", "post_writer")
    )
    expected = social + sum(count * price(key) for key, count in runs.items())
    assert teams.credits_a_month(company_id, "social_media") == expected


def test_social_media_team_version_two_loads_with_its_workflows_and_rules(app):
    with app.app_context():
        social = teams.load_teams(catalog_dir("teams"))["social_media"]
        blocks = {block.key: block for block in building_blocks().members}
        assert social.version == 2
        assert social.post_keys == ["social_manager", "post_writer", "social_writer"]
        assert social.required == ["social_manager"]
        assert not blocks["social_manager"].person_only and blocks["social_manager"].leads
        assert not blocks["post_writer"].person_only
        assert blocks["social_writer"].person_only
        # marketing_lead left the team; it stays in the catalog for people
        assert "marketing_lead" in blocks
        assert "social_month" in social.workflows
        assert {"social_month.monthly", "post_writer.post_due"} <= set(social.rules)
        assert social.runs_a_month["social_month"] == 1


def _social_rows(company_id):
    return db.session.scalars(
        scoped(CompanyPack, company_id).where(CompanyPack.pack_key == "social")
    ).all()


def test_a_company_with_marketing_gets_the_social_pack_with_the_next_post(
    app, ctx, owner_id, monkeypatch
):
    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    # A company of the time before sprint 46: Marketing is there, and no pack came with it
    db.session.add(
        Department(
            id=uuid.uuid4(), company_id=company_id, key="marketing", name="Marketing",
            sort_order=9, data_origin="entered",
        )
    )  # fmt: skip
    db.session.commit()
    assert _social_rows(company_id) == []

    posts.add_ai_post(company_id, "social_manager", name=None, actor=USER)
    db.session.commit()
    assert len(_social_rows(company_id)) == 1
    added = db.session.scalars(
        scoped(AuditEntry, company_id).where(AuditEntry.action == posts.PACK_ADDED)
    ).all()
    assert [each.details for each in added] == [{"pack": "social", "department": "marketing"}]
    # The next post adds no second row and no second line in the log
    posts.add_ai_post(company_id, "post_writer", name=None, actor=USER)
    db.session.commit()
    assert len(_social_rows(company_id)) == 1
    assert (
        len(
            db.session.scalars(
                scoped(AuditEntry, company_id).where(AuditEntry.action == posts.PACK_ADDED)
            ).all()
        )
        == 1
    )


def test_with_marketing_lead_and_zoya_held_the_first_lead_stays_the_head(
    app, ctx, owner_id, monkeypatch
):
    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    meera = posts.mark_person(company_id, "marketing_lead", name="Meera", actor=USER)
    writer = posts.mark_person(company_id, "social_writer", name="Ravi", actor=USER)
    zoya = posts.add_ai_post(company_id, "social_manager", name=None, actor=USER)
    nikhil = posts.add_ai_post(company_id, "post_writer", name=None, actor=USER)
    db.session.commit()
    ceo = posts.holder_of(company_id, "ceo")
    # Both heads report to the CEO; the first one held stays the head of the others
    assert meera.reports_to_id == ceo.id and zoya.reports_to_id == ceo.id
    assert writer.reports_to_id == meera.id
    assert nikhil.reports_to_id == meera.id


def call(client, company_id):
    response = client.get(f"/api/v1/companies/{company_id}/teams", headers=csrf_headers(client))
    return response.status_code, response.get_json()


def test_teams_route_is_for_the_owner_only(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    login(client)
    status, body = call(client, company_id)
    assert status == 200
    found = {team["key"]: team for team in body["teams"]}
    assert set(found) == {"finance", "sales", "social_media", "studio", "support"}
    assert found["studio"]["missing_need"].startswith("This team needs the video pack")
    assert found["sales"]["set_up"] and found["sales"]["credits_a_month"] > 0

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, company_id)
    login(client, "staff@example.com")
    assert call(client, company_id)[0] == 403


def test_another_company_does_not_see_the_teams(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    assert call(client, company_id)[0] == 404
