"""Answer and Claim: the composer's output and the verifier's input (05_data_contracts.md 4.3).

The baseline and the engine both return this schema, so eval scoring is identical for both
(M04 pitfall: no free-text baseline against a JSON engine).

``Refusal`` is ``reason`` / ``found`` / ``missing`` (05_data_contracts.md 4.3, ADR-041): the
same shape for the composer, the M6 verifier's sufficiency refusal and the API response.
"""

from __future__ import annotations

import ast
import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

# expr may use only f:<fact_id>, numbers, + - * / and parentheses (4.3 rules), and ``**`` with a
# constant exponent (a CAGR root, ADR-052). A fact_id is a signed xxhash64, so the token carries an
# optional leading minus (ADR-046). ASCII digits only.
_FACT_RE = re.compile(r"f:(-?[0-9]+)")
_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1
_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.USub,
    ast.Constant,
    ast.Load,
)
# A fact token is parsed as this constant, so a token inside an exponent can be told from a number.
_TOKEN_SENTINEL = 10**39 + 7
MAX_EXPONENT = 100  # |exponent| at most; a CAGR root is 1/n for a few years
_REF_RE = re.compile(r"x[1-9][0-9]{0,2}")  # a calc input name


def _is_constant_tree(node: ast.expr, *, refs: bool = False) -> bool:
    """An exponent: numbers with + - * / and parentheses, and no fact token or input name."""
    if isinstance(node, ast.Constant):
        return node.value != _TOKEN_SENTINEL
    if isinstance(node, ast.UnaryOp):
        return isinstance(node.op, ast.USub) and _is_constant_tree(node.operand)
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, ast.Add | ast.Sub | ast.Mult | ast.Div) and all(
            _is_constant_tree(n) for n in (node.left, node.right)
        )
    return False


def check_arithmetic(py: str, expr: str, *, allow_names: bool = False) -> ast.Expression:
    """Parse ``py`` (``expr`` with each fact token already replaced by the sentinel constant, or
    with input names kept when ``allow_names``) and check it is pure arithmetic. Raises
    ValueError for anything else: calls, attributes, other operators, a non-numeric constant, a
    name outside ``x<n>``, a power whose exponent is not a constant."""
    try:
        tree = ast.parse(py, mode="eval")
    except (SyntaxError, ValueError) as err:  # ValueError: an absurdly long number literal
        raise ValueError(f"expr {expr!r} is not an arithmetic expression") from err
    for node in ast.walk(tree):
        if allow_names and isinstance(node, ast.Name):
            if not _REF_RE.fullmatch(node.id):
                raise ValueError(f"expr {expr!r} uses the name {node.id!r}; inputs are x1, x2, ...")
            continue
        if not isinstance(node, _ALLOWED_NODES):
            raise ValueError(f"expr {expr!r} uses {type(node).__name__}")
        if isinstance(node, ast.Constant) and (
            isinstance(node.value, bool) or not isinstance(node.value, int | float)
        ):
            raise ValueError(f"expr {expr!r} has a non-numeric constant")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if not _is_constant_tree(node.right):
                raise ValueError(f"expr {expr!r}: an exponent must be a constant number")
            exponent = _constant_value(node.right)
            if abs(exponent) > MAX_EXPONENT:
                raise ValueError(f"expr {expr!r}: exponent beyond +-{MAX_EXPONENT}")
    return tree


def _constant_value(node: ast.expr) -> float:
    if isinstance(node, ast.Constant):
        return float(node.value)  # type: ignore[arg-type]
    if isinstance(node, ast.UnaryOp):
        return -_constant_value(node.operand)
    assert isinstance(node, ast.BinOp)
    a, b = _constant_value(node.left), _constant_value(node.right)
    if isinstance(node.op, ast.Add):
        return a + b
    if isinstance(node.op, ast.Sub):
        return a - b
    if isinstance(node.op, ast.Mult):
        return a * b
    return a / b if b else float("inf")


def _check_expr(expr: str, fact_ids: list[int]) -> None:
    """Parse ``expr`` as arithmetic over f:<id> tokens and numbers; the ids it uses must equal
    ``fact_ids`` (as a set). Raises ValueError otherwise (empty, juxtaposed tokens, names, calls,
    other operators, an id outside signed 64 bits)."""
    # Each token becomes a padded sentinel literal: the structure is checked on pure arithmetic,
    # so any name left in the text (`f_5`, `abs`, `e3` after `f:1`) is a Name node and is rejected.
    py = _FACT_RE.sub(f" {_TOKEN_SENTINEL} ", expr).strip()
    check_arithmetic(py, expr)
    used = {int(i) for i in _FACT_RE.findall(expr)}
    if used != set(fact_ids):
        raise ValueError(f"expr {expr!r} uses facts {sorted(used)} but fact_ids={fact_ids}")
    if any(not _INT64_MIN <= i <= _INT64_MAX for i in used):
        raise ValueError(f"expr {expr!r} cites a fact id outside signed 64 bits")


class ExprProvenance(BaseModel):
    type: Literal["expr"]  # required: a discriminator the model may omit breaks parsing
    expr: str
    fact_ids: list[int]

    @model_validator(mode="after")
    def _expr_grammar(self) -> ExprProvenance:
        _check_expr(self.expr, self.fact_ids)
        return self


CalcScale = Literal["units", "thousands", "millions", "billions", "percent"]
CalcUnit = Literal["USD", "ratio", "shares", "USD/shares"]
# How code writes a calc result (ADR-057); it must fit the claim's unit, and a missing one follows
# the unit (a ratio is then a percentage).
CalcDisplayUnit = Literal["percent", "multiple", "days", "usd", "shares", "usd_per_share"]


class CalcInput(BaseModel):
    """One input of a calc claim: a reported fact (``fact_id``), or a number the writer read in a
    passage (``chunk_id`` + ``quote`` + ``number`` + the ``scale`` the passage declares). The
    writer names inputs; code finds their values and applies the scale (ADR-052)."""

    ref: str  # x1, x2, ...: how the expression names this input
    fact_id: int | None = None
    chunk_id: str | None = None
    quote: str | None = None  # an exact substring of the chunk that holds the number
    number: str | None = None  # the number as printed inside the quote: "1,577", "(412)", "12.5"
    scale: CalcScale = "units"  # what the passage declares for that number

    @model_validator(mode="after")
    def _one_kind(self) -> CalcInput:
        if not _REF_RE.fullmatch(self.ref):
            raise ValueError(f"input name {self.ref!r} must look like x1, x2, ...")
        quoted = (self.chunk_id, self.quote, self.number)
        if self.fact_id is not None:
            if any(q is not None for q in quoted):
                raise ValueError(f"{self.ref}: a fact input carries no chunk, quote or number")
            if not _INT64_MIN <= self.fact_id <= _INT64_MAX:
                raise ValueError(f"{self.ref}: fact id outside signed 64 bits")
        elif any(q is None or not q.strip() for q in quoted):
            raise ValueError(f"{self.ref}: a quoted input needs chunk_id, quote and number")
        return self


class CalcProvenance(BaseModel):
    """A number computed by code from named inputs (ADR-052). ``expr`` is arithmetic over the
    input names; the writer never states the result: code evaluates it with Decimal."""

    type: Literal["calc"]
    expr: str
    inputs: list[CalcInput]
    display_unit: CalcDisplayUnit | None = None

    @model_validator(mode="after")
    def _grammar(self) -> CalcProvenance:
        if not self.inputs:
            raise ValueError("a calc needs at least one input")
        refs = [i.ref for i in self.inputs]
        if len(set(refs)) != len(refs):
            raise ValueError(f"calc inputs repeat a name: {refs}")
        tree = check_arithmetic(self.expr.strip(), self.expr, allow_names=True)
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        if used != set(refs):
            raise ValueError(f"expr {self.expr!r} uses {sorted(used)} but the inputs are {refs}")
        for node in ast.walk(tree):
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
                if any(isinstance(n, ast.Name) for n in ast.walk(node.right)):
                    raise ValueError(f"expr {self.expr!r}: an exponent must be a constant number")
        return self


class ChunkProvenance(BaseModel):
    type: Literal["chunk"]
    chunk_id: str
    quote: str


Provenance = Annotated[
    ExprProvenance | ChunkProvenance | CalcProvenance, Field(discriminator="type")
]


class Claim(BaseModel):
    id: str
    kind: Literal["numeric", "numeric_derived", "text"]
    text: str
    value: Decimal | None = None  # CLAUDE.md: values are Decimal, never float
    unit: str | None = None
    display: str | None = None
    primary: bool = False
    provenance: Provenance


class Refusal(BaseModel):
    """ADR-041. ``found``: what the filings support (for a verifier refusal, the text of each
    surviving verified claim; the claims stay in ``Answer.claims``). ``missing``: what was
    needed."""

    reason: str
    found: list[str] = []
    missing: list[str] = []


class Answer(BaseModel):
    answer_markdown: str
    claims: list[Claim] = []
    refusal: Refusal | None = None
    # Limits on an answer that was given (ADR-051): assumed period, "read from the filing text",
    # a restatement. A partial answer is claims + caveats, not a refusal.
    caveats: list[str] = []

    def primary_claim(self) -> Claim | None:
        """The claim numeric scoring reads: the one marked primary, else the first numeric one."""
        for claim in self.claims:
            if claim.primary:
                return claim
        return next((c for c in self.claims if c.kind != "text"), None)
