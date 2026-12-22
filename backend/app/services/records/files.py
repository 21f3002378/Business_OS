"""The files of a company: kept for the owner, and read by the head only when allowed (D145).

Nothing in a file is ever run. Only its text is taken out, in pieces, and only pieces of files
that the owner switched on are ever searched for an answer.
"""

from __future__ import annotations

import io
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import PurePath

from sqlalchemy import Text, cast, delete, func, select, update

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.files import CompanyFile, CompanyFilePiece
from app.models.org import Department
from app.models.work import Run, RunStep
from app.services.company.companies import get_company, origin_for

MOST_BYTES = 2 * 1024 * 1024
MOST_FILES = 30
MOST_PAGES = 50
MOST_LETTERS = 400_000
SECONDS_FOR_A_PDF = 15
PIECE = 1500
MOST_PIECES_AN_ANSWER = 3
LOOK_STEP = "look:files"

MIME = {
    "pdf": "application/pdf",
    "txt": "text/plain",
    "md": "text/plain",
    "csv": "text/csv",
}


def _refuse(message: str) -> ValidationFailedError:
    return ValidationFailedError(message, fields=[{"field": "file", "message": message}])


def _clean_name(name: str) -> str:
    plain = " ".join(PurePath(name.replace("\\", "/")).name.split())
    plain = re.sub(r'[<>:"|?*\x00-\x1f]', "", plain).strip(". ")
    if not plain or len(plain) > 160:
        raise _refuse("The name of the file is empty or too long.")
    return plain


def read(name: str, content: bytes) -> tuple[str, str]:
    """The kind, found from the bytes, and the text of the file."""
    if not content:
        raise _refuse("The file is empty.")
    if len(content) > MOST_BYTES:
        raise _refuse("The file is larger than 2 MB. Choose a smaller one.")
    if content.startswith(b"%PDF-"):
        return "pdf", _pdf_text(content)
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = None
    if text is None or "\x00" in text:
        raise _refuse("This kind of file cannot be read. PDF, TXT, MD and CSV files can.")
    if not text.strip():
        raise _refuse("The file has no words in it.")
    ending = PurePath(name).suffix.casefold().lstrip(".")
    return ending if ending in ("md", "csv") else "txt", text[:MOST_LETTERS]


def _pdf_text(content: bytes) -> str:
    from pypdf import PdfReader

    until = time.monotonic() + SECONDS_FOR_A_PDF
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise _refuse("This PDF is locked with a password. Save it without one and try again.")
        if len(reader.pages) > MOST_PAGES:
            raise _refuse(f"This PDF has more than {MOST_PAGES} pages. Choose a shorter one.")
        parts: list[str] = []
        for page in reader.pages:
            if time.monotonic() > until:
                raise _refuse("This PDF takes too long to read. Choose a simpler one.")
            parts.append(page.extract_text() or "")
    except AppError:
        raise
    except Exception:
        raise _refuse("This PDF cannot be read. It may be broken.") from None
    text = "\n".join(parts).replace("\x00", "").strip()
    if not text:
        raise _refuse("There are no words in this PDF. It may be a photo or a scan.")
    return text[:MOST_LETTERS]


def pieces_of(text: str) -> list[str]:
    """Parts of at most ``PIECE`` letters, cut at a line or a space where there is one."""
    found: list[str] = []
    rest = text.strip()
    while rest:
        if len(rest) <= PIECE:
            found.append(rest)
            break
        cut = rest.rfind("\n", PIECE // 2, PIECE)
        if cut < 0:
            cut = rest.rfind(" ", PIECE // 2, PIECE)
        if cut < 0:
            cut = PIECE
        found.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    return [each for each in found if each]


def all_files(company_id: uuid.UUID) -> list[CompanyFile]:
    return list(db.session.scalars(scoped(CompanyFile, company_id).order_by(CompanyFile.seq)))


def get_file(company_id: uuid.UUID, file_id: uuid.UUID, *, lock: bool = False) -> CompanyFile:
    query = scoped(CompanyFile, company_id).where(CompanyFile.id == file_id)
    found = db.session.scalar(query.with_for_update() if lock else query)
    if found is None:
        raise NotFoundError("We could not find that file.", code="file_not_found")
    return found


def _department(company_id: uuid.UUID, key: str | None) -> str | None:
    if not key:
        return None
    if db.session.scalar(scoped(Department, company_id).where(Department.key == key)) is None:
        raise ValidationFailedError("This company does not have that department.")
    return key


def add(
    company_id: uuid.UUID,
    name: str,
    content: bytes,
    *,
    department_key: str | None,
    actor: Actor,
) -> CompanyFile:
    """Keep a file. The AI may not read it until the owner switches that on."""
    name = _clean_name(name)
    kind, text = read(name, content)
    with transaction():
        company = get_company(company_id)
        count = len(all_files(company_id))
        if count >= MOST_FILES:
            raise AppError(
                f"There are {MOST_FILES} files already. Delete one first.",
                code="too_many_files",
                status=409,
            )
        origin = origin_for(company, actor)
        found = CompanyFile(
            id=uuid.uuid4(),
            company_id=company_id,
            name=name,
            kind=kind,
            size=len(content),
            department_key=_department(company_id, department_key),
            content=content,
            data_origin=origin,
        )
        db.session.add(found)
        db.session.flush()
        db.session.add_all(
            CompanyFilePiece(
                company_id=company_id,
                file_id=found.id,
                position=position,
                text=piece,
                data_origin=origin,
            )
            for position, piece in enumerate(pieces_of(text))
        )
        _note(found, "file.added", actor)
    announce(company_id, "file.added")
    return found


def change(
    company_id: uuid.UUID,
    file_id: uuid.UUID,
    *,
    actor: Actor,
    ai_may_read: bool | None = None,
    department_key: str | None = None,
    set_department: bool = False,
) -> CompanyFile:
    with transaction():
        found = get_file(company_id, file_id, lock=True)
        if ai_may_read is not None:
            found.ai_may_read = ai_may_read
        if set_department:
            found.department_key = _department(company_id, department_key)
        _note(found, "file.changed", actor)
    announce(company_id, "file.changed")
    return found


def remove(company_id: uuid.UUID, file_id: uuid.UUID, *, actor: Actor) -> None:
    """Really delete the file, its pieces, and what was kept of questions that looked in files."""
    with transaction():
        found = get_file(company_id, file_id, lock=True)
        _note(found, "file.deleted", actor)
        pieces, kept = CompanyFilePiece, CompanyFile
        db.session.execute(
            delete(pieces).where(pieces.company_id == company_id, pieces.file_id == file_id)
        )
        db.session.execute(delete(kept).where(kept.company_id == company_id, kept.id == file_id))
        looked = (
            select(Run.task_id)
            .join(RunStep, RunStep.run_id == Run.id)
            .where(RunStep.company_id == company_id, RunStep.name == LOOK_STEP)
        )
        runs = select(Run.id).where(Run.company_id == company_id, Run.task_id.in_(looked))
        db.session.execute(
            update(RunStep)
            .where(RunStep.company_id == company_id, RunStep.run_id.in_(runs))
            .values(input=None, output=None)
            .execution_options(synchronize_session=False)
        )
    announce(company_id, "file.deleted")


def _note(found: CompanyFile, action: str, actor: Actor) -> None:
    # The name may say something private, so the history keeps only its length
    details = {
        "file_id": found.id,
        "name_length": len(found.name),
        "size": found.size,
        "ai_may_read": bool(found.ai_may_read),
    }
    audit(
        found.company_id,
        action,
        actor=actor,
        target_type="file",
        target_id=found.id,
        details=details,
    )
    emit_event(found.company_id, action, details)


@dataclass(frozen=True)
class Found:
    name: str
    text: str


def any_to_read(company_id: uuid.UUID) -> bool:
    query = scoped(CompanyFile, company_id).where(CompanyFile.ai_may_read)
    return db.session.scalar(query.with_only_columns(CompanyFile.id).limit(1)) is not None


def search(company_id: uuid.UUID, question: str) -> list[Found]:
    """The best pieces for a question, from files the AI may read and from no others."""
    words = " ".join(re.sub(r"[&|!():*'\\<>\x00]", " ", question).split())[:500]
    if not words:
        return []
    every = cast(func.plainto_tsquery("simple", words), Text)
    query = func.to_tsquery("simple", func.replace(every, "&", "|"))
    both = CompanyFilePiece.words.op("||")(func.to_tsvector("simple", CompanyFile.name))
    rows = db.session.execute(
        select(CompanyFile.name, CompanyFilePiece.text)
        .join(CompanyFile, CompanyFile.id == CompanyFilePiece.file_id)
        .where(
            CompanyFilePiece.company_id == company_id,
            CompanyFile.company_id == company_id,
            CompanyFile.ai_may_read,
            both.op("@@")(query),
        )
        .order_by(func.ts_rank(both, query).desc(), CompanyFilePiece.position)
        .limit(MOST_PIECES_AN_ANSWER)
    ).all()
    return [Found(name, text) for name, text in rows]
