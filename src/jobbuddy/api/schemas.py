"""Typed request and response models.

These are the contract between the back end and the React front end: `npm run gen:api` turns the
OpenAPI document FastAPI builds from them into frontend/src/api/schema.d.ts, so a field renamed here
breaks the front-end build instead of failing silently in the browser.

Response models allow extra keys (`Open`): analytics returns plain dicts and a new column must not be
dropped on the way out just because nobody declared it yet. Declare a field here when the UI uses it.
"""
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Open(BaseModel):
    model_config = ConfigDict(extra="allow")


class Ok(BaseModel):
    ok: bool = True


# ---------------------------------------------------------------- jobs
class JobRow(Open):
    id: int
    title: str
    url: str
    careers_url: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    posted_date: Optional[str] = None
    first_seen: Optional[str] = None
    verdict: str
    filter_bucket: Optional[str] = None
    flags: Optional[str] = None
    score: Optional[float] = None
    skill_match: Optional[float] = None
    applicants: Optional[str] = None
    applicants_n: Optional[int] = None
    sponsorship: Optional[str] = None
    employer_type: Optional[str] = None
    shape: Optional[str] = None
    link_status: Optional[str] = None
    user_state: str = ""
    ai_verdict: Optional[str] = None
    ai_score: Optional[int] = None
    ai_summary: Optional[str] = None
    work_mode: Optional[str] = None
    remote_scope: Optional[str] = None
    visa: Optional[str] = None
    access: Optional[str] = None
    dup_group: Optional[int] = None
    dup_primary: Optional[int] = None
    dup_count: int = 0
    company_id: int
    company: str
    industry: Optional[str] = None
    applied_before: int = 0
    history: Optional[str] = None
    history_on: Optional[str] = None
    followed: int = 0
    linkedin_url: Optional[str] = None


class JobsPage(BaseModel):
    total: int
    rows: list[JobRow]
    hide: list[str]
    sort: str
    tag_counts: dict[str, int]


class Description(BaseModel):
    text: str
    source: Optional[str] = None
    guard: Optional[str] = None
    fetched_at: Optional[str] = None


class SkillChip(BaseModel):
    skill: str
    label: str
    category: str
    required: bool
    have: bool


class Observation(BaseModel):
    seen_at: Optional[str] = None
    applicants_n: Optional[int] = None
    link_status: Optional[str] = None


class SameJob(Open):
    id: int
    title: str
    url: str
    location: Optional[str] = None
    posted_date: Optional[str] = None
    first_seen: Optional[str] = None
    employer_type: Optional[str] = None
    dup_primary: Optional[int] = None
    company: str


class JobDetail(JobRow):
    last_seen: Optional[str] = None
    filter_reason: Optional[str] = None
    evidence: Optional[str] = None
    ai_tier: Optional[str] = None
    checked_at: Optional[str] = None
    closed_at: Optional[str] = None
    judgement: Optional[str] = None
    judgement_tier: Optional[str] = None
    user_note: Optional[str] = None
    access_note: Optional[str] = None
    ai_json: Optional[str] = None
    ai_model: Optional[str] = None
    judged_at: Optional[str] = None
    company_careers: Optional[str] = None
    ats: Optional[str] = None
    description: Optional[Description] = None
    skills: list[SkillChip] = []
    observations: list[Observation] = []
    same_job: list[SameJob] = []


UserState = Literal["", "saved", "applied", "dismissed", "interviewing"]


class JobUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_state: Optional[UserState] = None
    user_note: Optional[str] = Field(None, max_length=4000)


class AiAnswer(Open):
    verdict: str
    fit_score: Optional[int] = None
    one_line: Optional[str] = None
    strengths: list[str] = []
    gaps: list[str] = []
    dealbreakers: list[str] = []
    from_home: Optional[str] = None
    worth_a_move: Optional[str] = None


class JudgeResult(BaseModel):
    ok: bool = True
    answer: AiAnswer


# ---------------------------------------------------------------- companies
class CompanyRow(Open):
    id: int
    name: str
    industry: Optional[str] = None
    linkedin_url: Optional[str] = None
    careers_url: Optional[str] = None
    ats: Optional[str] = None
    employer_type: Optional[str] = None
    followed: int = 0
    applied_before: int = 0
    history: Optional[str] = None
    history_on: Optional[str] = None
    n: int = 0
    open_now: Optional[int] = None
    last_posted: Optional[str] = None
    countries: Optional[str] = None
    follow_score: float = 0
    why: list[str] = []


class CompanyPosting(Open):
    id: int
    title: str
    url: str
    location: Optional[str] = None
    first_seen: Optional[str] = None
    verdict: str
    score: Optional[float] = None
    closed_at: Optional[str] = None
    user_state: str = ""


class CompanySkill(BaseModel):
    skill: str
    n: int
    label: str
    have: bool


class Application(Open):
    company: Optional[str] = None
    role: Optional[str] = None
    url: Optional[str] = None
    applied_on: Optional[str] = None
    outcome: Optional[str] = None
    decided_on: Optional[str] = None
    decision: Optional[str] = None
    days_to_decision: Optional[int] = None


class CompanyDetail(Open):
    id: int
    name: str
    industry: Optional[str] = None
    employer_type: Optional[str] = None
    linkedin_url: Optional[str] = None
    careers_url: Optional[str] = None
    ats: Optional[str] = None
    followed: int = 0
    applied_before: int = 0
    history: Optional[str] = None
    history_on: Optional[str] = None
    note: Optional[str] = None
    postings: list[CompanyPosting] = []
    skills: list[CompanySkill] = []
    applications: list[Application] = []


class CompanyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    followed: Optional[bool] = None
    hidden: Optional[bool] = None
    note: Optional[str] = Field(None, max_length=4000)


class Target(Open):
    id: int
    name: str
    industry: Optional[str] = None
    linkedin_url: Optional[str] = None
    careers_url: Optional[str] = None
    ats: Optional[str] = None
    followed: int = 0
    history: Optional[str] = None
    history_on: Optional[str] = None
    roles: int
    open_now: Optional[int] = None
    last_posted: Optional[str] = None
    countries: Optional[str] = None
    score: float
    why: list[str]
    cooldown: Optional[str] = None
    action: Literal["apply now", "watch", "wait"]


# ---------------------------------------------------------------- overview / skills / history
class WeekPoint(BaseModel):
    week: str
    triaged: int
    matches: int


class CountryCount(BaseModel):
    code: str
    name: str
    n: int


class FunnelReason(BaseModel):
    bucket: str
    label: str
    n: int


class Funnel(BaseModel):
    total: int
    matches: int
    reasons: list[FunnelReason]


class Overview(Open):
    postings: int
    matches: int
    matches_7d: int
    matches_month: int
    open_matches: int
    companies: int
    hiring_companies: int
    followed: int
    saved: int
    description_coverage: float
    applications: int
    flagged_open: int
    rejected_companies: int
    last_run: Optional[dict[str, Any]] = None
    first_data: Optional[str] = None
    current_employer: str


class OverviewPage(BaseModel):
    overview: Overview
    weekly: list[WeekPoint]
    countries: list[CountryCount]
    funnel: Funnel


class SkillStat(Open):
    skill: str
    label: str
    category: str
    have: bool
    postings: int
    share: float
    required_share: float
    recent_share: Optional[float] = None
    prior_share: Optional[float] = None
    trend: Optional[float] = None
    priority: Optional[float] = None


class SkillStats(BaseModel):
    sample: int
    recent_sample: int
    prior_sample: int
    skills: list[SkillStat]


class SkillMonths(BaseModel):
    months: list[str]
    base: list[int]
    series: dict[str, list[float]]


class SkillsPage(BaseModel):
    stats: SkillStats
    priorities: list[SkillStat]
    months: SkillMonths
    categories: list[str]


class HistoryApplication(Application):
    id: int
    company_id: Optional[int] = None
    open_now: int = 0


class HiringAgain(BaseModel):
    company_id: int
    company: Optional[str] = None
    outcome: Optional[str] = None
    last: str
    open_now: int
    stale: bool


class HistorySummary(Open):
    applications: int
    companies: int
    outcomes: dict[str, int]
    labels: dict[str, str]
    answered: float
    interview_rate: float
    median_days_to_decision: Optional[int] = None
    median_days_to_rejection: Optional[int] = None
    first: Optional[str] = None
    last: Optional[str] = None


class HistoryPage(BaseModel):
    summary: HistorySummary
    months: list[dict[str, Any]]
    hiring_again: list[HiringAgain]
    rows: list[HistoryApplication]


class Country(BaseModel):
    code: str
    name: str


# ---------------------------------------------------------------- runs
class Run(Open):
    id: int
    kind: Optional[str] = None
    args: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    status: Optional[str] = None
    pooled: Optional[int] = None
    new: Optional[int] = None
    matches: Optional[int] = None
    flagged: Optional[int] = None             # not recorded by runs imported from the old tool
    filtered: Optional[int] = None


class JobStatus(BaseModel):
    kind: str
    running: bool
    exit: Optional[int] = None
    tail: str


class RunsPage(BaseModel):
    runs: list[Run]
    job: Optional[JobStatus] = None


class StartJob(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["run", "enrich", "recheck", "judge", "refilter"]
    days: Optional[int] = Field(None, ge=1, le=60)
    limit: Optional[int] = Field(None, ge=1, le=500)


class Started(BaseModel):
    ok: bool = True
    kind: str


class Digest(BaseModel):
    markdown: Optional[str] = None


# ---------------------------------------------------------------- settings
class SourceField(Open):
    key: str
    label: str
    type: Literal["bool", "int", "text", "lines", "rows"]
    min: Optional[int] = None
    max: Optional[int] = None
    columns: list[list[str]] = []


class SourceSchema(BaseModel):
    id: str
    label: str
    help: str
    fields: list[SourceField]


class Provider(BaseModel):
    id: str
    label: str
    available: bool
    message: str
    help: str
    models: list[str]
    default_model: str
    free_model: bool


class AiSettings(BaseModel):
    provider: str
    model: str
    auto_per_run: int
    criteria: str
    guide: str


class SettingsValues(BaseModel):
    sources: dict[str, dict[str, Any]]
    ai: AiSettings


class SettingsPage(BaseModel):
    values: SettingsValues
    sources_schema: list[SourceSchema]
    providers: list[Provider]
    default_criteria: str


class SettingsSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    section: Literal["sources", "ai"]
    value: dict[str, Any] = {}


class SettingsReset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    section: Literal["sources", "ai"]
    item: Optional[str] = None


class SettingsSaved(BaseModel):
    ok: bool = True
    value: dict[str, Any]


# ---------------------------------------------------------------- profile and app facts
class Option(BaseModel):
    id: str
    label: str
    group: str = ""
    hint: str = ""


class Meta(BaseModel):
    """What the UI needs to know before drawing anything: labels depend on the home country."""
    version: str
    configured: bool
    home_country: str
    home_name: str
    access_labels: dict[str, str]
    values_tags: list[Option]
    bucket_labels: dict[str, str]
    countries: list[Option]


class LanguagesModel(BaseModel):
    read: list[str] = []
    work: list[str] = []


class MarketsModel(BaseModel):
    relocate: list[str] = []
    weights: dict[str, int] = {}
    remote: int = 20
    remote_unclear: bool = True


class RolesModel(BaseModel):
    focus: list[str] = []
    require_focus_content: str = ""
    exclude_junior: bool = True
    exclude_management: bool = True
    exclude_title_words: list[str] = []
    phd: bool = False


class StackModel(BaseModel):
    primary: list[str] = []
    avoid: list[str] = []


class ProfileModel(BaseModel):
    """Mirrors profile.Profile, which does the real validation."""
    version: int = 1
    display_name: str = ""
    home_country: str = ""
    citizenships: list[str] = []
    current_employer: str = ""
    hidden_employers: list[str] = []
    languages: LanguagesModel
    markets: MarketsModel
    roles: RolesModel
    stack: StackModel
    values_flags: list[str] = []
    skills: list[str] = []
    interests: list[str] = []
    disinterests: list[str] = []
    blocked_sites: list[str] = []
    about: str = ""
    reapply_after_days: int = 182
    history_file: str = ""


class ProfileOptions(BaseModel):
    countries: list[Option]
    languages: list[Option]
    focus: list[Option]
    title_words: list[Option]
    stacks: list[Option]
    values: list[Option]
    skills: list[Option]


class ProfilePage(BaseModel):
    configured: bool
    profile: ProfileModel
    options: ProfileOptions


class ProfileSaved(BaseModel):
    ok: bool = True
    profile: ProfileModel
    history_problem: Optional[str] = None
    stored_postings: int = 0
