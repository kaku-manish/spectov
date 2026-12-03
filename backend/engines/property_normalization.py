"""Configurable property normalization and cardinality registry."""

from dataclasses import dataclass
import json
from pathlib import Path
import re


@dataclass(frozen=True)
class PropertySpec:
    """Canonical property definition including aliases, cardinality, scope, and value typing."""

    canonical_name: str
    aliases: tuple[str, ...]
    cardinality: str = "single_valued"  # "single_valued" | "multi_valued"
    context_scoped: bool = True
    time_dependent: bool = True
    value_type: str = "string"  # "version" | "string" | "number" | "date"


DEFAULT_PROPERTY_SPECS: tuple[PropertySpec, ...] = (
    PropertySpec(
        canonical_name="python_version",
        aliases=(
            "python version",
            "python runtime",
            "python runtime version",
            "python programming language version",
            "version of python",
            "python_runtime",
            "python_runtime_version",
            "python",
        ),
        cardinality="single_valued",
        value_type="version",
    ),
    PropertySpec(
        canonical_name="java_version",
        aliases=(
            "java version",
            "java runtime",
            "java runtime version",
            "java programming language version",
            "version of java",
            "jdk version",
            "java_runtime",
            "java",
        ),
        cardinality="single_valued",
        value_type="version",
    ),
    PropertySpec(
        canonical_name="nodejs_version",
        aliases=(
            "nodejs version",
            "node.js version",
            "node version",
            "node runtime",
            "node runtime version",
            "nodejs runtime",
            "version of node",
            "version of nodejs",
            "node_js_version",
            "nodejs",
        ),
        cardinality="single_valued",
        value_type="version",
    ),
    PropertySpec(
        canonical_name="database_version",
        aliases=(
            "database version",
            "database",
            "db",
            "db version",
            "database engine",
            "engine version",
            "engine_version",
            "postgres version",
            "postgresql version",
            "sql version",
            "mysql version",
            "sqlite version",
        ),
        cardinality="single_valued",
        value_type="version",
    ),
    PropertySpec(
        canonical_name="framework_version",
        aliases=("framework version", "fastapi version", "framework"),
        cardinality="single_valued",
        value_type="version",
    ),
    PropertySpec(
        canonical_name="operating_system",
        aliases=(
            "operating system",
            "os",
            "os version",
            "os release",
            "os_release",
            "linux distribution",
        ),
        cardinality="single_valued",
        value_type="version",
    ),
    PropertySpec(
        canonical_name="queue_backend",
        aliases=("queue backend", "message queue", "broker"),
        cardinality="single_valued",
    ),
    PropertySpec(
        canonical_name="eviction_policy",
        aliases=("eviction policy", "cache eviction"),
        cardinality="single_valued",
    ),
    PropertySpec(
        canonical_name="oncall_rotation",
        aliases=("oncall rotation", "on-call rotation"),
        cardinality="single_valued",
    ),
    PropertySpec(
        canonical_name="employee_role",
        aliases=(
            "employee role",
            "employee designation",
            "role",
            "job title",
            "job designation",
            "title",
            "position",
            "designation",
        ),
        cardinality="single_valued",
    ),
    PropertySpec(
        canonical_name="employment_company",
        aliases=(
            "employment company",
            "company",
            "company name",
            "employer",
            "organization",
            "works at",
            "works_at",
            "joined company",
        ),
        cardinality="single_valued",
    ),
    PropertySpec(
        canonical_name="location",
        aliases=(
            "location",
            "city",
            "region",
            "office location",
            "hosted in",
            "cloud region",
        ),
        cardinality="single_valued",
    ),
    PropertySpec(
        canonical_name="project_deadline",
        aliases=(
            "project deadline",
            "project completion deadline",
            "completion deadline",
            "deadline",
            "due date",
            "target date",
            "delivery date",
        ),
        cardinality="single_valued",
        value_type="date",
    ),
    PropertySpec(
        canonical_name="preferred_language",
        aliases=(
            "preferred language",
            "preferred programming language",
            "programming language preference",
            "favorite language",
            "language preference",
            "prefers language",
        ),
        cardinality="multi_valued",
    ),
    PropertySpec(
        canonical_name="known_skill",
        aliases=(
            "known skill",
            "knows",
            "knows language",
            "programming skill",
            "skill",
            "skills",
            "language skill",
            "knows programming language",
        ),
        cardinality="multi_valued",
    ),
    PropertySpec(
        canonical_name="service_status",
        aliases=(
            "service status",
            "lifecycle stage",
            "lifecycle_stage",
            "health status",
            "operational status",
        ),
        cardinality="single_valued",
    ),
)

_GENERIC_LANGUAGE_VERSION_PROPERTIES: frozenset[str] = frozenset(
    {
        "programming_language_version",
        "programming_language",
        "language_version",
        "runtime_version",
        "software_version",
        "version",
        "runtime",
    }
)

_LANGUAGE_EVIDENCE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("nodejs_version", re.compile(r"\b(?:node\.?js|nodejs)\b", re.IGNORECASE)),
    ("python_version", re.compile(r"\bpython\b", re.IGNORECASE)),
    ("java_version", re.compile(r"\b(?:java|jdk)\b(?!\s*script)", re.IGNORECASE)),
)

_LANGUAGE_PREFIX_BY_PROPERTY: dict[str, re.Pattern[str]] = {
    "python_version": re.compile(
        r"^(?:python(?:\s+(?:programming\s+language|runtime))?\s+)?(?:version|ver\.?|v)?\s*v?(\d+(?:\.\d+)*(?:[A-Za-z0-9._+-]*(?:\s+(?:LTS|alpha|beta|rc\d+))?))(?:\s+of\s+python)?$",
        re.IGNORECASE,
    ),
    "java_version": re.compile(
        r"^(?:(?:java|jdk)(?:\s+(?:programming\s+language|runtime))?\s+)?(?:version|ver\.?|v)?\s*v?(\d+(?:\.\d+)*(?:[A-Za-z0-9._+-]*(?:\s+(?:LTS|alpha|beta|ea|rc\d+))?))(?:\s+of\s+(?:java|jdk))?$",
        re.IGNORECASE,
    ),
    "nodejs_version": re.compile(
        r"^(?:(?:node\.?js|nodejs|node)(?:\s+(?:programming\s+language|runtime))?\s+)?(?:version|ver\.?|v)?\s*v?(\d+(?:\.\d+)*(?:[A-Za-z0-9._+-]*(?:\s+(?:LTS|alpha|beta|rc\d+))?))(?:\s+of\s+(?:node\.?js|nodejs|node))?$",
        re.IGNORECASE,
    ),
}


def _normalize_lookup_key(raw: str) -> str:
    cleaned = re.sub(r"[-_]+", " ", raw.strip().lower())
    return re.sub(r"\s+", " ", cleaned)


def _to_snake_case(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", raw.strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned


class PropertyNormalizationEngine:
    """Maps natural-language property phrases to canonical snake_case property names."""

    def __init__(
        self,
        specs: tuple[PropertySpec, ...] = DEFAULT_PROPERTY_SPECS,
        custom_aliases_path: Path | None = None,
    ) -> None:
        self._alias_to_spec: dict[str, PropertySpec] = {}
        self._canonical_to_spec: dict[str, PropertySpec] = {}

        for spec in specs:
            self._register_spec(spec)

        if custom_aliases_path and custom_aliases_path.exists():
            self._load_custom_specs(custom_aliases_path)

    def _register_spec(self, spec: PropertySpec) -> None:
        self._canonical_to_spec[spec.canonical_name] = spec
        self._alias_to_spec[_normalize_lookup_key(spec.canonical_name)] = spec
        for alias in spec.aliases:
            self._alias_to_spec[_normalize_lookup_key(alias)] = spec

    def _load_custom_specs(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        for canonical, entry in data.items():
            if isinstance(entry, dict):
                aliases = tuple(entry.get("aliases", []))
                cardinality = entry.get("cardinality", "single_valued")
            else:
                aliases = tuple(entry or [])
                cardinality = "single_valued"
            self._register_spec(
                PropertySpec(
                    canonical_name=canonical,
                    aliases=aliases,
                    cardinality=cardinality,
                )
            )

    def normalize(self, raw_property: str | None) -> tuple[str | None, str]:
        """Return (canonical_property_name, cardinality) without coercing unknown properties."""
        if raw_property is None or not str(raw_property).strip():
            return (None, "unknown")

        lookup = _normalize_lookup_key(str(raw_property))
        matched = self._alias_to_spec.get(lookup)
        if matched is not None:
            return (matched.canonical_name, matched.cardinality)

        snake = _to_snake_case(str(raw_property))
        if not snake:
            return (None, "unknown")

        matched_canonical = self._canonical_to_spec.get(snake)
        if matched_canonical is not None:
            return (matched_canonical.canonical_name, matched_canonical.cardinality)

        return (snake, "unknown")

    def disambiguate_with_evidence(
        self,
        raw_property: str | None,
        *,
        value: str | None = None,
        raw_text: str | None = None,
        evidence_text: str | None = None,
    ) -> tuple[str | None, str]:
        """Resolve generic language/runtime version properties using extracted evidence without false coercion."""
        canonical, cardinality = self.normalize(raw_property)
        if canonical is None:
            return (None, "unknown")

        if canonical in _GENERIC_LANGUAGE_VERSION_PROPERTIES:
            # Check value first, then focused evidence_text, then raw_text only when unambiguous.
            for probe in (value, evidence_text, raw_text):
                if not probe or not str(probe).strip():
                    continue
                probe_text = str(probe)
                matched_langs = [
                    target_prop
                    for target_prop, pattern in _LANGUAGE_EVIDENCE_RULES
                    if pattern.search(probe_text)
                ]
                if len(matched_langs) == 1:
                    spec = self._canonical_to_spec.get(matched_langs[0])
                    return (matched_langs[0], spec.cardinality if spec else "single_valued")
                if len(matched_langs) > 1 and probe is value:
                    return (matched_langs[0], "single_valued")

        return (canonical, cardinality)

    def normalize_value(
        self,
        canonical_property: str | None,
        raw_value: object,
    ) -> str | None:
        """Normalize version strings cleanly (e.g., 'Python 3.12' -> '3.12') while keeping '3.10' as string."""
        if raw_value is None:
            return None
        if isinstance(raw_value, bool):
            return "true" if raw_value else "false"
        text = " ".join(str(raw_value).strip().split())
        if not text:
            return None

        if canonical_property in _LANGUAGE_PREFIX_BY_PROPERTY:
            pattern = _LANGUAGE_PREFIX_BY_PROPERTY[canonical_property]
            match = pattern.match(text)
            if match:
                return match.group(1).strip()

        return text

    def normalize_fact(
        self,
        raw_property: str | None,
        *,
        value: object = None,
        raw_text: str | None = None,
        evidence_text: str | None = None,
    ) -> tuple[str | None, str | None, str]:
        """Return (canonical_property, canonical_value, cardinality) consistently."""
        val_str = self.normalize_value(None, value)
        prop, cardinality = self.disambiguate_with_evidence(
            raw_property,
            value=val_str,
            raw_text=raw_text,
            evidence_text=evidence_text,
        )
        norm_val = self.normalize_value(prop, value)
        return (prop, norm_val, cardinality)

    def list_known_properties(self) -> list[dict[str, object]]:
        """Expose registered canonical properties, cardinalities, scope, and value types."""
        return [
            {
                "canonical_name": spec.canonical_name,
                "cardinality": spec.cardinality,
                "context_scoped": spec.context_scoped,
                "time_dependent": spec.time_dependent,
                "value_type": spec.value_type,
                "aliases": list(spec.aliases),
            }
            for spec in self._canonical_to_spec.values()
        ]

    def get_spec(self, property_name: str | None) -> PropertySpec | None:
        """Return matching PropertySpec for a raw or canonical property name."""
        if not property_name:
            return None
        canonical, _ = self.normalize(property_name)
        if canonical is None:
            return None
        return self._canonical_to_spec.get(canonical)

    def get_query_property_names(self, property_name: str | None) -> list[str]:
        """Return canonical + snake_case alias forms for querying both normalized and legacy records."""
        canonical, _ = self.normalize(property_name)
        if not canonical:
            return []
        names = [canonical]
        spec = self._canonical_to_spec.get(canonical)
        if spec:
            for alias in spec.aliases:
                snake = _to_snake_case(alias)
                if snake and snake not in names:
                    names.append(snake)
        return names

    def values_equal(
        self,
        canonical_property: str | None,
        val_a: object,
        val_b: object,
    ) -> bool:
        """Compare normalized values safely, preserving software versions as strings ('3.10' != '3.1')."""
        norm_a = self.normalize_value(canonical_property, val_a)
        norm_b = self.normalize_value(canonical_property, val_b)
        if norm_a is None or norm_b is None:
            return False
        spec = self.get_spec(canonical_property)
        if spec and spec.value_type == "number":
            try:
                return float(norm_a) == float(norm_b)
            except ValueError:
                pass
        # Never coerce version numbers (e.g. '3.10' vs '3.1') to float.
        left = " ".join(norm_a.strip().lower().split())
        right = " ".join(norm_b.strip().lower().split())
        if left == right:
            return True
        if canonical_property in {"database_version", "queue_backend", "cache_backend", "infrastructure"}:
            return self._canonical_tech_token(left) == self._canonical_tech_token(right)
        return False

    @staticmethod
    def _canonical_tech_token(val: str) -> str:
        """Map exact vendor shorthand variants cleanly (e.g. 'postgres' == 'postgresql') without merging versions."""
        synonyms = {
            "postgres": "postgresql",
            "pg": "postgresql",
            "mongo": "mongodb",
            "k8s": "kubernetes",
            "rabbit": "rabbitmq",
        }
        tokens = val.split()
        mapped = [synonyms.get(tok, tok) for tok in tokens]
        return " ".join(mapped)
