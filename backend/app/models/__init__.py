"""All models, imported here so Alembic and the app see every table."""

from app.models.admin import AdminLog, AppSetting
from app.models.analysis import AnalysisResult, AnalysisSheet
from app.models.attendance import AttendanceDay
from app.models.auth import Role, User
from app.models.chat import ChatMember, ChatMessage, ChatRead, ChatRoom
from app.models.company import Company, CompanyPack, CompanyPlan, Membership
from app.models.contact import Contact
from app.models.control import Approval, Policy
from app.models.credits import CreditEntry, CreditPrice, CreditRequest, Wallet
from app.models.definitions import Definition
from app.models.errors import ErrorNote
from app.models.files import CompanyFile, CompanyFilePiece
from app.models.forms import CompanyForm, WrongResult
from app.models.history import AuditEntry, Event
from app.models.imports import ImportBatch
from app.models.invitation import Invitation
from app.models.ledger import LedgerEntry
from app.models.lists import CustomList, CustomRow
from app.models.management import ManagementProposal
from app.models.media import MediaFile, MediaMachine, MediaTranscript
from app.models.org import Department, Member
from app.models.push import PushSubscription
from app.models.talk import TalkMessage, TalkNote
from app.models.work import (
    Run,
    RunStep,
    Task,
    TaskDependency,
    Trigger,
    Workflow,
    WorkflowRun,
)
from app.models.workforce import EmployeeSpec
from app.models.written import WrittenDown

__all__ = [
    "AnalysisResult",
    "AnalysisSheet",
    "AdminLog",
    "AttendanceDay",
    "AppSetting",
    "Approval",
    "AuditEntry",
    "ImportBatch",
    "Company",
    "CompanyFile",
    "CompanyFilePiece",
    "MediaFile",
    "MediaMachine",
    "MediaTranscript",
    "CompanyForm",
    "WrongResult",
    "CompanyPack",
    "CompanyPlan",
    "Contact",
    "CustomList",
    "CustomRow",
    "CreditEntry",
    "CreditPrice",
    "CreditRequest",
    "Definition",
    "Department",
    "EmployeeSpec",
    "ErrorNote",
    "Event",
    "LedgerEntry",
    "ManagementProposal",
    "Member",
    "Membership",
    "Workflow",
    "WorkflowRun",
    "PushSubscription",
    "Policy",
    "Role",
    "Wallet",
    "Run",
    "RunStep",
    "ChatMember",
    "ChatMessage",
    "ChatRead",
    "ChatRoom",
    "TalkMessage",
    "TalkNote",
    "Task",
    "TaskDependency",
    "Trigger",
    "User",
    "Invitation",
    "WrittenDown",
]
