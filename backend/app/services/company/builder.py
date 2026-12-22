"""From an owner's description to a proposed company, by code (decisions D58 to D64).

A model, or the owner with ticks, only says which of our parts this business needs. The same
reading and the same answers always give the same proposal, and the hard limits come from our
own file: no answer can take them away.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import ValidationFailedError
from app.core.words import says
from app.engine.catalog.workflow_files import workflows_of
from app.engine.packs import registered_packs
from app.services.company.building_blocks import (
    BuildingBlocks,
    DepartmentBlock,
    Job,
    Limit,
    MemberBlock,
    building_blocks,
    department_name,
    fits,
)
from app.services.company.posts import processes_needing
from app.services.company.specs import get_job
from app.services.company.templates import CompanyTemplate, TemplateMember, get_template
from app.services.talk.person_words import department_key_for

MOST_PEOPLE = 20
LINE, DEPARTMENT, LIMIT = "line", "department", "limit"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- What is known about the business -----------------------------------------------------


class ReadLine(_Strict):
    key: str
    # "clay pots", in the owner's words
    what: str | None = None


class Said(_Strict):
    yes: bool
    words: str | None = None


class ReadPerson(_Strict):
    name: str | None = None
    job: str
    department: str | None = None


class Reading(_Strict):
    """What the text says, after code checked it against the text."""

    lines: list[ReadLine] = Field(default_factory=list)
    # Only what the text speaks about, yes or no
    departments: dict[str, Said] = Field(default_factory=dict)
    limits: list[str] = Field(default_factory=list)
    people: list[ReadPerson] = Field(default_factory=list)
    goods: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    # Services outside the app that the owner uses, such as a marketplace
    outside: list[str] = Field(default_factory=list)
    company_name: str | None = None
    # The owner has not started yet
    planned: bool = False


@dataclass(frozen=True)
class Question:
    """Answered with yes or no. The key says what the answer is about."""

    key: str
    group: str
    text: str
    # The kinds of business this question fits; none: it fits every kind (S30-03)
    lines: tuple[str, ...] = ()


Answers = dict[str, bool]


# --- The proposal -------------------------------------------------------------------------


@dataclass(frozen=True)
class ProposedDepartment:
    key: str
    name: str
    reason: str
    # The reason is in the owner's own words
    quoted: bool
    included: bool
    always: bool
    without: str | None
    # Limits that come with it, also when the owner adds it
    limits: list[Limit]


@dataclass(frozen=True)
class ProposedJob:
    needs: list[str]
    work: list[str]


@dataclass(frozen=True)
class ProposedMember:
    key: str
    name: str
    title: str
    department: str
    # The first one whose departments are all there; none of them: not created
    jobs: list[ProposedJob]
    # The processes that wait while nobody holds this post (D124)
    stops_without: list[str] = field(default_factory=list)
    # Only the CEO: always there
    must: bool = False
    # Only a person can hold it: an AI employee cannot (S18-03)
    person_only: bool = False


@dataclass(frozen=True)
class ProposedLine:
    key: str
    label: str


@dataclass(frozen=True)
class Proposal:
    company_name: str | None
    lines: list[ProposedLine]
    departments: list[ProposedDepartment]
    members: list[ProposedMember]
    people: list[ReadPerson]
    limits: list[Limit]
    outside: list[str] = field(default_factory=list)
    planned: bool = False


def key_of(group: str, name: str) -> str:
    return f"{group}:{name}"


def all_questions() -> list[Question]:
    """What the owner can tick when no AI reads the text: the kinds of business first, then
    only what fits them. A department that comes with a kind of business (a service, a
    workshop) is never asked about: ticking the kind brings it (S30-03)."""
    blocks = building_blocks()
    return [
        *(Question(key_of(LINE, line.key), LINE, line.question) for line in blocks.lines),
        *(
            _ask_department(block)
            for block in blocks.departments
            if block.ask and block.presence != "always" and not block.template_only
        ),
        *(_ask_limit(limit) for limit in blocks.limits),
    ]


def _ask_department(block: DepartmentBlock) -> Question:
    lines = tuple(block.ask.lines) if block.ask else ()
    return Question(key_of(DEPARTMENT, block.key), DEPARTMENT, block.question, lines)


def _ask_limit(limit: Limit) -> Question:
    return Question(key_of(LIMIT, limit.key), LIMIT, limit.question, tuple(limit.ask_for_lines))


def open_questions(reading: Reading, text: str) -> list[Question]:
    """What the text left open, the most important first: dangers, then departments."""
    blocks = building_blocks()
    lines = [line.key for line in reading.lines]
    chosen = _included(blocks, reading, {}, text)
    set_already = _limits(blocks, reading, {}, text, included=chosen)
    asked = [
        _ask_limit(limit)
        for limit in blocks.limits
        if limit.key not in set_already and set(limit.ask_for_lines) & set(lines)
    ]
    by_rank = sorted(
        (block for block in blocks.departments if block.ask), key=lambda block: block.ask.rank
    )
    asked += [
        _ask_department(block)
        for block in by_rank
        if block.key not in chosen
        and block.key not in reading.departments
        and (not block.ask.lines or set(block.ask.lines) & set(lines))
    ]
    return asked[: blocks.most_questions]


def check_answers(answers: Answers, asked: list[Question], *, by_hand: bool) -> Answers:
    """Only answers to what was asked. By hand, at least one line of business is needed."""
    keys = {question.key for question in asked}
    unknown = sorted(set(answers) - keys)
    if unknown:
        raise ValidationFailedError(
            "This answer does not belong to these questions.",
            code="unknown_question",
            fields=[{"field": unknown[0], "message": "We did not ask this."}],
        )
    if by_hand and not any(answers.get(key_of(LINE, li.key)) for li in building_blocks().lines):
        raise ValidationFailedError(
            "Please tick at least one thing that your business does.",
            code="no_business",
            fields=[{"field": "lines", "message": "Tick at least one."}],
        )
    if by_hand:
        # An empty box is not a no: who ticks only "classes" still needs somebody for them
        return {key: True for key in sorted(keys) if answers.get(key)}
    return {key: bool(answers.get(key)) for key in sorted(keys)}


def propose(reading: Reading, answers: Answers, text: str) -> Proposal:
    blocks = building_blocks()
    lines = _lines(blocks, reading, answers)
    included = _included(blocks, reading, answers, text)
    limits = _limits(blocks, reading, answers, text, included=included)
    line_keys = {line.key for line in lines}
    workflows = [c.workflow for c in blocks.workflows if fits(c, included, line_keys)]
    return Proposal(
        company_name=reading.company_name,
        lines=[_proposed_line(blocks, line) for line in lines],
        departments=[
            _proposed_department(blocks, block, reading, lines, included)
            for block in blocks.departments
            if block.key in included or not block.template_only
        ],
        members=[
            found
            for member in blocks.members
            if not member.catalog_only
            and (found := _proposed_member(member, {line.key for line in lines}, workflows))
        ],
        people=[
            person
            if person.department in included
            else person.model_copy(update={"department": None})
            for person in reading.people[:MOST_PEOPLE]
        ],
        limits=[blocks.limit(key) for key in limits],
        outside=reading.outside,
        planned=reading.planned,
    )


def _lines(blocks: BuildingBlocks, reading: Reading, answers: Answers) -> list[ReadLine]:
    ticked = [
        ReadLine(key=line.key)
        for line in blocks.lines
        if answers.get(key_of(LINE, line.key)) and line.key not in {li.key for li in reading.lines}
    ]
    return [*reading.lines, *ticked]


def _included(blocks: BuildingBlocks, reading: Reading, answers: Answers, text: str) -> set[str]:
    """The departments this business needs.

    What the owner said wins over what a business of this kind usually has.
    """
    answered = {
        block.key: answers[key_of(DEPARTMENT, block.key)]
        for block in blocks.departments
        if key_of(DEPARTMENT, block.key) in answers
    }
    said = {key: each.yes for key, each in reading.departments.items()} | answered
    found = {block.key for block in blocks.departments if block.presence != "if_needed"}
    found |= {key for key, yes in said.items() if yes}
    for line in _lines(blocks, reading, answers):
        found |= set(blocks.line(line.key).departments)
    found = {key for key in found if said.get(key, True)}
    for limit in _limits(blocks, reading, answers, text, included=found):
        # Also against a no: where there is danger, there are rules to keep
        found |= set(blocks.limit(limit).brings)
    for block in blocks.departments:
        if block.key in found:
            found |= {key for key in block.brings if said.get(key, True)}
    return found | {block.key for block in blocks.departments if block.presence == "always"}


def _limits(
    blocks: BuildingBlocks, reading: Reading, answers: Answers, text: str, *, included: set[str]
) -> list[str]:
    """Any one of these is enough: the model, the owner's answer, or a word in the text."""
    return [
        limit.key
        for limit in blocks.limits
        if limit.key in reading.limits
        or answers.get(key_of(LIMIT, limit.key))
        or included & set(limit.from_departments)
        or speaks_of(limit, text)
    ]


def speaks_of(limit: Limit, text: str) -> bool:
    words = "|".join(re.escape(word) for word in limit.words)
    return says(f"(?:{words})s?", text)


def _proposed_line(blocks: BuildingBlocks, line: ReadLine) -> ProposedLine:
    block = blocks.line(line.key)
    return ProposedLine(line.key, f"{block.with_what}: {line.what}" if line.what else block.label)


def _proposed_department(
    blocks: BuildingBlocks,
    block: DepartmentBlock,
    reading: Reading,
    lines: list[ReadLine],
    included: set[str],
) -> ProposedDepartment:
    said = reading.departments.get(block.key)
    words = said.words if said and said.yes and block.key in included else None
    return ProposedDepartment(
        key=block.key,
        name=department_name(block, [line.key for line in lines]),
        reason=words or block.reason,
        quoted=words is not None,
        included=block.key in included,
        always=block.presence == "always",
        without=block.without,
        limits=[limit for limit in blocks.limits if block.key in limit.from_departments],
    )


def _proposed_member(
    member: MemberBlock, lines: set[str], workflows: list[str]
) -> ProposedMember | None:
    """None: there is nothing to do for this employee in such a business."""
    if member.person_only:
        if not member.applies(lines):
            return None
        return ProposedMember(
            key=member.key,
            name=member.name,
            title=member.title,
            department=member.department,
            jobs=[ProposedJob(needs=[], work=[member.does or ""])],
            stops_without=processes_needing(member.key, workflows),
            person_only=True,
        )
    jobs = member.jobs_in(lines)
    if not jobs:
        return None
    return ProposedMember(
        key=member.key,
        name=member.name,
        title=member.title,
        department=member.department,
        jobs=[
            ProposedJob(
                needs=job.needs,
                work=[work.title for work in get_job(job.role, job.also).task_types],
            )
            for job in jobs
        ],
        stops_without=processes_needing(member.key, workflows),
        must=member.key == building_blocks().head.key,
    )


# --- The company the owner wants ----------------------------------------------------------


class ChosenPerson(_Strict):
    name: str | None = Field(default=None, max_length=120)
    job: str = Field(min_length=1, max_length=120)
    department: str | None = Field(default=None, max_length=64)


class Chosen(_Strict):
    """What the owner may decide. Anything else in a request is refused (decision D60)."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    company_name: str = Field(min_length=1, max_length=120)
    departments: list[str]
    # New names of AI employees, by their key
    names: dict[str, str] = Field(default_factory=dict)
    people: list[ChosenPerson] = Field(default_factory=list, max_length=MOST_PEOPLE)
    # May the AI read this real company? None: not asked, so not agreed (D68, D127)
    ai_reads: bool | None = None
    # Who holds each post besides the CEO: an AI employee, a person, or nobody yet (D124).
    # A post that is not named is held by an AI employee, as before
    posts: dict[str, Literal["ai", "person", "none"]] = Field(default_factory=dict)
    # The name of the person who holds a post, by its key; without one the title is used
    post_people: dict[str, str] = Field(default_factory=dict)


def first_fitting(jobs: list[Job], departments: set[str]) -> Job | None:
    """The first job whose departments are all there."""
    return next((job for job in jobs if set(job.needs) <= departments), None)


def build_template(proposal: Proposal, chosen: Chosen) -> CompanyTemplate:
    """Our own parts, put together as the owner wants them, and checked like every template."""
    blocks = building_blocks()
    kept = _kept_departments(blocks, chosen)
    lines = {line.key for line in proposal.lines}
    base = get_template(next(c for c in blocks.templates if fits(c, kept, lines)).template)
    workflows = [choice for choice in blocks.workflows if fits(choice, kept, lines)]
    names = {each.key: each.name for each in proposal.departments}
    members = _members(blocks, kept, lines, chosen)
    packs = {block.pack for block in blocks.departments if block.key in kept and block.pack}
    packs |= {choice.pack for choice in workflows if choice.pack}
    template = CompanyTemplate(
        **base.model_dump(exclude={"packs", "departments", "members", "workflows"}),
        packs=[{"key": key, "version": registered_packs()[key].version} for key in sorted(packs)],
        departments=[
            blocks.leadership,
            *(
                {"key": block.key, "name": names[block.key]}
                for block in blocks.departments
                # A department that the proposal does not hold cannot be kept
                if block.key in kept and block.key in names
            ),
        ],
        members=members,
        workflows=[choice.workflow for choice in workflows],
    )
    workflows_of(template, need_all=False)
    return template


def limits_of(proposal: Proposal, chosen: Chosen) -> list[dict]:
    """The limits as they are kept with the company: a later change of our file changes nothing.
    A department that the owner added can bring one, and none can be left out."""
    blocks = building_blocks()
    kept = _kept_departments(blocks, chosen)
    there = {limit.key for limit in proposal.limits}
    return [
        limit.model_dump(include={"key", "title", "text", "for_jobs"})
        for limit in blocks.limits
        if limit.key in there or kept & set(limit.from_departments)
    ]


def _kept_departments(blocks: BuildingBlocks, chosen: Chosen) -> set[str]:
    known = {block.key for block in blocks.departments}
    unknown = [key for key in chosen.departments if key not in known]
    if unknown:
        raise ValidationFailedError(
            "One of these departments is not in our list.",
            code="unknown_department",
            fields=[{"field": "departments", "message": f"There is no {unknown[0]}."}],
        )
    always = {block.key for block in blocks.departments if block.presence == "always"}
    return set(chosen.departments) | always


def _members(
    blocks: BuildingBlocks, kept: set[str], lines: set[str], chosen: Chosen
) -> list[TemplateMember]:
    jobs: dict[str, Job | None] = {
        member.key: None if member.catalog_only else first_fitting(member.jobs_in(lines), kept)
        for member in blocks.members
    }
    unknown = sorted(set(chosen.names) - set(jobs))
    if unknown:
        raise ValidationFailedError(
            "One of these employees is not in the proposal.",
            code="unknown_employee",
            fields=[{"field": "names", "message": f"There is no {unknown[0]}."}],
        )
    head = blocks.head.key
    holders = _holders(blocks, chosen, set(jobs))
    team = [
        _post_member(member, jobs[member.key], holders[member.key], chosen, kept, head)
        for member in blocks.members
        if holders[member.key] != "none"
        and (jobs[member.key] or (member.person_only and member.applies(lines)))
    ]
    team = _under_their_lead(blocks, team, head)
    jobs_without_name = Counter(
        _name(person.job) for person in chosen.people if not _name(person.name)
    )
    numbers: Counter = Counter()
    for number, person in enumerate(chosen.people, 1):
        if person.department and person.department not in kept:
            raise ValidationFailedError(
                f"{_name(person.name) or person.job} is in a department that you left out.",
                code="unknown_department",
                fields=[{"field": "people", "message": "Choose another department."}],
            )
        job = name = _name(person.job)
        # Nobody stands outside the chart: the words of the job choose among the kept ones
        department = person.department or department_key_for(job, kept)
        if _name(person.name):
            name = _name(person.name)
        elif jobs_without_name[job] > 1:
            # "Helper 1" and "Helper 2" until the owner writes their names
            numbers[job] += 1
            name = f"{job} {numbers[job]}"
        team.append(
            TemplateMember(
                key=f"person_{number}",
                kind="human",
                display_name=name,
                title=job,
                department=department,
                reports_to=head,
            )
        )
    _check_names(team)
    return team


def _under_their_lead(
    blocks: BuildingBlocks, team: list[TemplateMember], head: str
) -> list[TemplateMember]:
    """A post stands under the lead of its department, when that lead is in the team (S31-04).
    Only AI posts that the catalog gives a department; people of the template are not moved."""
    leads = {
        block.department: block.key
        for block in blocks.members
        if block.leads and block.key != head and any(each.key == block.key for each in team)
    }
    return [
        each.model_copy(update={"reports_to": leads[each.department]})
        if each.kind == "ai"
        and each.reports_to == head
        and each.department in leads
        and leads[each.department] != each.key
        else each
        for each in team
    ]


def _holders(blocks: BuildingBlocks, chosen: Chosen, there: set[str]) -> dict[str, str]:
    """Who holds each post: an AI employee unless the owner said a person, or nobody (D124)."""
    unknown = sorted(set(chosen.posts) - {member.key for member in blocks.members})
    if unknown:
        raise ValidationFailedError(
            "One of these posts is not in our list.",
            code="unknown_post",
            fields=[{"field": "posts", "message": f"There is no {unknown[0]}."}],
        )
    head = blocks.head.key
    if chosen.posts.get(head, "ai") != "ai":
        raise ValidationFailedError(
            "The CEO is always there.",
            code="ceo_is_a_must",
            fields=[{"field": "posts", "message": "The CEO cannot be left out."}],
        )
    only_people = [m.key for m in blocks.members if m.person_only]
    if any(chosen.posts.get(key) == "ai" for key in only_people):
        raise ValidationFailedError(
            "This post is for a person: an AI employee cannot take it.",
            code="post_person_only",
            fields=[{"field": "posts", "message": "Only a person can hold this post."}],
        )
    return {
        member.key: chosen.posts.get(member.key, "none" if member.person_only else "ai")
        for member in blocks.members
    }


def _post_member(
    member: MemberBlock,
    job: Job | None,
    holder: str,
    chosen: Chosen,
    kept: set[str],
    head: str,
) -> TemplateMember:
    if holder == "person":
        # A person who does this post already: no AI job, the post is theirs
        return TemplateMember(
            key=member.key,
            kind="human",
            display_name=_name(chosen.post_people.get(member.key)) or member.title,
            title=member.title,
            department=member.department if member.department in kept else None,
            reports_to=head,
        )
    assert job is not None  # a post for a person never gets here
    return TemplateMember(
        key=member.key,
        kind="ai",
        display_name=_name(chosen.names.get(member.key)) or member.name,
        title=member.title,
        department=member.department,
        reports_to=None if member.key == head else head,
        role=job.role,
        also=job.also,
        owner_contact=member.owner_contact,
    )


def _name(text: str | None) -> str | None:
    return " ".join((text or "").split()) or None


def _check_names(team: list[TemplateMember]) -> None:
    """Work is spoken of by name, so an AI employee never shares one."""
    names = [member.display_name.casefold() for member in team]
    for member in team:
        if member.kind == "ai" and names.count(member.display_name.casefold()) > 1:
            raise ValidationFailedError(
                f"Two people are called {member.display_name}. Please change one of the names.",
                code="same_name",
                fields=[{"field": "names", "message": "Every AI employee needs its own name."}],
            )
