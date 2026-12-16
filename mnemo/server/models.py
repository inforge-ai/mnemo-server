from pydantic import BaseModel, Field, model_validator
from typing import Optional, Literal
from uuid import UUID
from datetime import datetime

# ── Agents ──

class AgentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    persona: Optional[str] = Field(default=None, max_length=2000)
    domain_tags: list[str] = Field(default=[], max_length=20)
    metadata: dict = {}

class AgentResponse(BaseModel):
    id: UUID
    name: str
    persona: Optional[str]
    domain_tags: list[str]
    metadata: dict
    created_at: datetime
    status: str
    address: Optional[str] = None

class AgentCreateResponse(AgentResponse):
    """Returned only at agent registration — includes the one-time agent key."""
    agent_key: Optional[str] = None

# ── Remember (primary interface) ──

OriginClass = Literal[
    "user_stated", "professional", "measurement", "document", "agent_inference", "unspecified",
]


class RememberRequest(BaseModel):
    """The simple interface. Agent just says what happened.

    v2 Phase 1: provenance fields and `wait` (default true: the response
    lists the stored atoms). `speaker` defaults to the calling agent's name.
    """
    text: str = Field(..., min_length=1, max_length=50_000)
    domain_tags: list[str] = Field(default=[], max_length=20)
    remembered_on: Optional[datetime] = None
    speaker: Optional[str] = Field(None, min_length=1, max_length=200)
    addressee: Optional[str] = Field(None, min_length=1, max_length=200)
    channel: Optional[str] = Field(None, min_length=1, max_length=200)
    origin_class: OriginClass = "unspecified"
    wait: bool = True
    # v2 Phase 2: this note resolves the open conflict between these two atoms
    # (it closes the conflict and supersedes neither side).
    resolves: Optional[list[UUID]] = Field(None, min_length=2, max_length=2)


class SupersedeRequest(BaseModel):
    """Exactly one of by_atom_id / text."""
    by_atom_id: Optional[UUID] = None
    text: Optional[str] = Field(None, min_length=3, max_length=50_000)
    reason: str = Field(..., min_length=1, max_length=2000)


class SupersedeResponse(BaseModel):
    edge_id: UUID
    old_atom_id: UUID
    by_atom_id: UUID
    status: str
    store_id: Optional[UUID] = None


class UndoRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=2000)


class UndoResponse(BaseModel):
    edge_id: UUID
    undone: Literal["replaces", "same"]
    restored_atom_id: UUID


class ConflictAtom(BaseModel):
    id: UUID
    text_content: str
    kind: Optional[str] = None
    confidence_expected: float
    origin_class: str


class ConflictResponse(BaseModel):
    id: UUID
    opened_at: datetime
    resolved_at: Optional[datetime] = None
    resolved_by_atom_id: Optional[UUID] = None
    origins_differ: bool
    atoms: list[ConflictAtom]


class ConflictListResponse(BaseModel):
    conflicts: list[ConflictResponse]


class StoredRelation(BaseModel):
    """A relation decided for a stored atom (v2 Phase 2). In shadow mode it is
    recorded only (`mode: "shadow"`): no edge, nothing hidden. In annotate mode
    (Phase 2 close) it is an edge, and still nothing is hidden or merged.
    possibly_*: the model chose same / replaces / conflict but the decision rule
    did not accept it."""
    relation: Literal["same", "replaces", "refines", "conflict", "possibly_same", "possibly_replaces",
                      "possibly_conflict", "review"]
    target_atom_id: UUID
    decision_id: UUID
    edge_id: Optional[UUID] = None
    mode: Literal["shadow", "annotate", "enforce"]


class StoredAtom(BaseModel):
    """One atom of a store: newly created, or an existing atom it merged into."""
    id: UUID
    atom_type: str
    text_content: str
    remembered_on: Optional[datetime] = None
    source_quote: Optional[str] = None
    merged_into_existing: bool = False
    flags: list[str] = []
    # v2 Phase 2
    kind: Optional[str] = None
    kind_p: Optional[float] = None
    valid_from: Optional[datetime] = None
    date_precision: Optional[str] = None
    status: Optional[str] = None
    relations: list[StoredRelation] = []


class RememberResponse(BaseModel):
    """wait=true success. (wait=false returns status/store_id/source_id only;
    failure returns status="failed" with `error`, HTTP 502 or 500.)"""
    status: str
    store_id: UUID
    source_id: Optional[UUID] = None
    atoms_created: int = 0
    duplicates_merged: int = 0
    atoms: list[StoredAtom] = []
    relations_pending: list[UUID] = []
    warnings: list[str] = []


class StoreJobResponse(BaseModel):
    store_id: UUID
    status: str
    atoms_created: int = 0
    created_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    source_id: Optional[UUID] = None
    atoms: list[StoredAtom] = []

# ── Lifecycle edges (surfaced in recall responses) ──

class LifecycleEdge(BaseModel):
    """Surfaced in recall responses for atoms that participate in
    tension_with or narrows relationships. supersedes edges are filtered
    server-side and never surface here."""
    related_atom_id: UUID
    relationship: Literal["tension_with", "narrows"]
    reasoning: str | None = None
    weight: float = Field(ge=0.0, le=1.0)

# ── Atoms (power-user interface) ──

class AtomCreate(BaseModel):
    atom_type: Literal["episodic", "semantic", "procedural"]
    text_content: str = Field(..., min_length=1, max_length=10_000)
    structured: dict = {}
    confidence: Optional[Literal["high", "medium", "low", "uncertain"]] = None
    source_type: str = Field(default="direct_experience", max_length=50)
    source_ref: Optional[UUID] = None
    domain_tags: list[str] = Field(default=[], max_length=20)
    # Ticket 4b: when the event/observation happened (episodic atoms only).
    remembered_on: Optional[datetime] = None

class HiddenBy(BaseModel):
    relation: Literal["replaces", "same"]
    by_atom_id: UUID
    edge_id: UUID


class AtomResponse(BaseModel):
    id: UUID
    agent_id: UUID
    atom_type: str
    text_content: str
    structured: dict
    confidence_expected: float
    confidence_effective: float
    relevance_score: Optional[float] = None
    source_type: str
    domain_tags: list[str]
    created_at: datetime
    last_accessed: Optional[datetime]
    access_count: int
    is_active: bool
    # Confidence metadata — populated at verbosity=full only
    confidence_alpha: Optional[float] = None
    confidence_beta: Optional[float] = None
    # Graph-aware recall provenance (Ticket 2): "vector" = direct embedding
    # match, "graph" = pulled in via 1-hop edge expansion from a vector match.
    # `via` is set only when match_type == "graph" and points to the vector
    # match that was the expansion source.
    match_type: Optional[Literal["vector", "graph", "conflict_partner"]] = None
    via: Optional[UUID] = None
    # When the event/observation happened (Ticket 4b, episodic atoms only).
    # Distinct from created_at — that's when mnemo stored the atom. NULL for
    # semantic/procedural atoms and for episodic atoms stored before 4b.
    remembered_on: Optional[datetime] = None
    # v2 Phase 1 provenance: the source row and its origin class. NULL for
    # atoms stored before Phase 1 and for explicit /atoms stores.
    source_id: Optional[UUID] = None
    origin_class: Optional[str] = None
    # Lifecycle relationships (tension_with / narrows) — populated by the
    # recall path when the atom participates in such edges. supersedes edges
    # are filtered server-side and never appear here.
    lifecycle_edges: list[LifecycleEdge] | None = None
    # v2 Phase 2: kind, validity and status; what hid an atom (only when hidden
    # atoms are requested); the open conflict an atom is part of.
    kind: Optional[str] = None
    valid_from: Optional[datetime] = None
    date_precision: Optional[str] = None
    status: Optional[str] = None
    hidden_by: Optional[HiddenBy] = None
    conflict_id: Optional[UUID] = None
    # Phase 2 close (annotate mode): ids of atoms linked to this one by v2 edges
    # (decided_by relation_v2 / relation_v2_backfill / agent, not retired).
    # Informational only: nothing is filtered on them. Absent when empty.
    superseded_by: Optional[list[UUID]] = None          # `replaces` edges into this atom
    possibly_superseded_by: Optional[list[UUID]] = None  # `possibly_replaces` edges into this atom
    same_as: Optional[list[UUID]] = None                 # `same` edges, either direction
    conflicts_with: Optional[list[UUID]] = None          # `conflict` edges, either direction

# ── Retrieval ──

class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    domain_tags: Optional[list[str]] = None
    min_confidence: float = Field(default=0.1, ge=0.0, le=1.0)
    min_similarity: float = Field(
        default=0.25,
        ge=0.0,
        le=1.0,
        description="Minimum cosine similarity floor (calibrated for EmbeddingGemma-300M).",
    )
    max_results: int = Field(default=10, ge=1, le=50)
    expand_graph: bool = True
    expansion_depth: int = Field(default=1, ge=0, le=2)  # Ticket 2 scopes graph expansion to 1-hop.
    include_superseded: bool = False
    # v2 Phase 1: SQL-side filters on COALESCE(remembered_on, created_at)
    # (since inclusive, until exclusive) and atom type.
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    atom_types: Optional[list[Literal["episodic", "semantic", "procedural"]]] = Field(
        default=None, min_length=1, max_length=3,
    )
    similarity_drop_threshold: Optional[float] = Field(
        default=0.15,
        ge=0.0,
        le=1.0,
        description="Stop returning results when score drops by this fraction from previous",
    )
    verbosity: str = Field(
        default="full",
        pattern="^(full|summary|truncated)$",
    )
    max_content_chars: int = Field(
        default=200,
        ge=50,
        le=5000,
        description="Character limit per atom when verbosity=truncated",
    )
    max_total_tokens: Optional[int] = Field(
        default=None,
        ge=50,
        le=10000,
        description="Approximate token budget for all returned content",
    )

    @model_validator(mode="after")
    def _window(self):
        if self.since and self.until and self.since >= self.until:
            raise ValueError("since must be earlier than until")
        return self


class RetrieveResponse(BaseModel):
    """Unified response: vector and graph matches in one list, annotated
    with `match_type` per atom. Graph matches additionally carry `via`
    pointing to the vector match they were expanded from."""
    atoms: list[AtomResponse]
    total_retrieved: int

# ── Edges ──

class EdgeCreate(BaseModel):
    source_id: UUID
    target_id: UUID
    edge_type: Literal[
        "supports", "contradicts", "depends_on", "generalises",
        "specialises", "motivated_by", "evidence_for", "supersedes",
        "summarises", "related", "tension_with", "narrows",
    ]
    weight: float = Field(default=1.0, ge=0.0, le=1.0)

class EdgeResponse(BaseModel):
    id: UUID
    source_id: UUID
    target_id: UUID
    edge_type: str
    weight: float

# ── Views ──

class ViewCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    atom_filter: dict  # {"atom_types": [...], "domain_tags": [...]}

class ViewResponse(BaseModel):
    id: UUID
    owner_agent_id: UUID
    name: str
    description: Optional[str]
    alpha: float
    atom_filter: dict
    atom_count: int
    created_at: datetime

class SharedViewResponse(BaseModel):
    id: UUID
    owner_agent_id: UUID
    name: str
    description: Optional[str]
    alpha: float
    atom_filter: dict
    atom_count: int
    created_at: datetime
    grantor_id: Optional[UUID] = None
    source_address: Optional[str] = None
    granted_at: Optional[datetime] = None
    trusted: bool = False

class SharedRecallRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    from_agent: Optional[str] = None
    min_similarity: float = Field(default=0.15, ge=0.0, le=1.0)
    max_results: int = Field(default=5, ge=1, le=100)
    verbosity: str = Field(default="summary", pattern="^(full|summary|truncated)$")
    max_total_tokens: Optional[int] = Field(default=None, ge=50, le=10000)

class SkillExport(BaseModel):
    view_id: UUID
    name: str
    description: Optional[str]
    domain_tags: list[str]
    procedures: list[AtomResponse]
    supporting_facts: list[AtomResponse]
    metadata: dict
    rendered_markdown: str

# ── Capabilities ──

class GrantCreate(BaseModel):
    view_id: UUID
    grantee_id: UUID
    permissions: list[str] = ["read"]
    expires_at: Optional[datetime] = None

class CapabilityResponse(BaseModel):
    id: UUID
    view_id: UUID
    grantor_id: UUID
    grantee_id: UUID
    permissions: list[str]
    revoked: bool
    expires_at: Optional[datetime]
    created_at: datetime

class RevokeResponse(BaseModel):
    capability_id: UUID
    view_id: UUID
    grantee_id: UUID
    revoked: bool
    revoked_at: datetime
    was_already_revoked: bool

class OutboundCapabilityResponse(BaseModel):
    capability_id: UUID
    view_id: UUID
    view_name: str
    grantee_id: UUID
    grantee_address: Optional[str] = None
    permissions: list[str]
    revoked: bool
    revoked_at: Optional[datetime] = None
    granted_at: datetime

# ── Operators (admin) ──

class OperatorCreate(BaseModel):
    username: str
    org: str
    display_name: str
    email: str
    stripe_customer_id: str | None = None
    stripe_subscription_id: str | None = None

class OperatorResponse(BaseModel):
    uuid: str
    username: str
    org: str
    display_name: str
    email: str | None
    status: str
    agent_count: int | None = None
    created_at: datetime

# ── Stats ──

class AgentStats(BaseModel):
    agent_id: UUID
    total_atoms: int
    active_atoms: int
    atoms_by_type: dict[str, int]
    arc_atoms: int
    total_edges: int
    avg_effective_confidence: float
    active_views: int
    granted_capabilities: int
    received_capabilities: int
    address: Optional[str] = None
    # Cold-start enrichment fields
    topics: list[str] = []
    date_range: Optional[dict] = None
    most_accessed: list[dict] = []


# ── Recent (v2 Phase 1) ──

class RecentRequest(BaseModel):
    limit: int = Field(20, ge=1, le=100)
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    atom_types: Optional[list[Literal["episodic", "semantic", "procedural"]]] = Field(
        default=None, min_length=1, max_length=3,
    )
    domain_tags: Optional[list[str]] = Field(default=None, max_length=20)
    include_superseded: bool = False
    order_by: Literal["stored", "event"] = "stored"

    @model_validator(mode="after")
    def _window(self):
        if self.since and self.until and self.since >= self.until:
            raise ValueError("since must be earlier than until")
        return self


class RecentResponse(BaseModel):
    atoms: list[AtomResponse]
    total_returned: int


class AgentMeResponse(BaseModel):
    id: UUID
    name: str
    address: Optional[str] = None
    status: str
