#!/usr/bin/env python3
"""Geometer Open Standard (geometer-spec) Validator.

Standard-library-only Python 3 validator that checks:
  1. JSON Schemas (charter/geometer-charter.v1.schema.json, proof/envelope.v1.schema.json)
  2. All example Charters under examples/ (strictly against the Charter JSON Schema
     plus semantic invariants like non-empty owner, system_of_record, exclusions,
     and G4 signing requirements)
  3. Cross-language Charter conformance vectors (charter/vectors.json positive
     canonical digests and negative rejection cases)
  4. Protocol schema (protocol/core.toml)
  5. Shared cross-language test vectors (protocol/fixtures/vectors.json and siblings)
  6. Proof assessment fixtures (proof/fixtures/assessment/ and evidence file digests)
  7. Standalone offline Review Worksheet (review/geometer-review.html)

Usage:
    python3 tools/validate.py

Exit codes:
    0 - All checks passed with zero errors
    1 - One or more validation errors were found
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

# Root of the geometer-spec repository (parent of tools/)
REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Strict JSON loader (rejects duplicate object keys, matching geo/2 rules)
# ---------------------------------------------------------------------------

def _no_duplicate_keys_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        obj[key] = value
    return obj


def load_json_strict(path: Path) -> Any:
    """Load a JSON file while rejecting duplicate keys."""
    text = path.read_text(encoding="utf-8")
    return json.loads(text, object_pairs_hook=_no_duplicate_keys_hook)


# ---------------------------------------------------------------------------
# Lightweight stdlib YAML 1.2 subset parser for .geometer.yaml files
#
# Supports:
#   - Comments starting with '#' (full-line or inline outside quotes)
#   - Nested indentation-based mappings (2+ spaces, no tabs)
#   - Block sequences ('- item') of scalars or nested mappings
#   - Inline arrays ('[a, b]')
#   - Quoted strings ("...", '...'), booleans (true/false), integers, decimals
#   - Rejects duplicate keys in any mapping
# ---------------------------------------------------------------------------

def _strip_yaml_comment(line: str) -> str:
    """Remove trailing '#' comment outside single or double quotes."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _parse_yaml_scalar(raw: str) -> Any:
    """Parse a YAML scalar or simple inline list."""
    val = raw.strip()
    if not val:
        return ""

    # Inline JSON-style array (e.g., [a, b, c] or [])
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(part) for part in inner.split(",")]

    # Double-quoted string
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        return json.loads(val)

    # Single-quoted string (YAML '' escapes a single quote)
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")

    # Booleans and null
    if val == "true":
        return True
    if val == "false":
        return False
    if val in ("null", "~"):
        return None

    # Integer
    if re.fullmatch(r"-?(0|[1-9][0-9]*)", val):
        return int(val)

    # Plain unquoted string
    return val


def _split_yaml_key_value(content: str, line_no: int) -> tuple[str, str]:
    """Split 'key: value' respecting quotes."""
    in_single = False
    in_double = False
    for idx, ch in enumerate(content):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            if idx + 1 == len(content) or content[idx + 1].isspace():
                key = content[:idx].strip()
                rest = content[idx + 1 :].strip()
                if not key:
                    raise ValueError(f"Line {line_no}: empty mapping key")
                return key, rest
    raise ValueError(f"Line {line_no}: expected 'key: value', got {content!r}")


def parse_yaml_stdlib(text: str) -> Any:
    """Parse a clean YAML 1.2 document using only the Python standard library."""
    lines: list[tuple[int, int, str]] = []
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        if "\t" in raw_line[: len(raw_line) - len(raw_line.lstrip(" \t"))]:
            raise ValueError(f"Line {line_no}: tabs are not allowed for YAML indentation")
        cleaned = _strip_yaml_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        lines.append((line_no, indent, cleaned[indent:]))

    if not lines:
        return {}

    def parse_block(idx: int, min_indent: int) -> tuple[Any, int]:
        line_no, first_indent, first_content = lines[idx]
        if first_indent < min_indent:
            raise ValueError(f"Line {line_no}: unexpected indentation {first_indent}")

        # Sequence block
        if first_content == "-" or first_content.startswith("- "):
            items: list[Any] = []
            while idx < len(lines):
                ln, ind, content = lines[idx]
                if ind < first_indent:
                    break
                if ind > first_indent:
                    raise ValueError(f"Line {ln}: unexpected indentation inside sequence")
                if not (content == "-" or content.startswith("- ")):
                    break
                rest = content[1:].strip()
                idx += 1
                if rest:
                    items.append(_parse_yaml_scalar(rest))
                else:
                    if idx < len(lines) and lines[idx][1] > first_indent:
                        nested, idx = parse_block(idx, lines[idx][1])
                        items.append(nested)
                    else:
                        items.append(None)
            return items, idx

        # Mapping block
        mapping: dict[str, Any] = {}
        while idx < len(lines):
            ln, ind, content = lines[idx]
            if ind < first_indent:
                break
            if ind > first_indent:
                raise ValueError(f"Line {ln}: unexpected indentation inside mapping")
            if content == "-" or content.startswith("- "):
                break
            key, rest = _split_yaml_key_value(content, ln)
            if key in mapping:
                raise ValueError(f"Line {ln}: duplicate YAML key {key!r}")
            idx += 1
            if rest:
                mapping[key] = _parse_yaml_scalar(rest)
            else:
                if idx < len(lines) and lines[idx][1] > first_indent:
                    nested, idx = parse_block(idx, lines[idx][1])
                    mapping[key] = nested
                else:
                    mapping[key] = {}
        return mapping, idx

    result, next_idx = parse_block(0, lines[0][1])
    if next_idx != len(lines):
        raise ValueError(f"Line {lines[next_idx][0]}: trailing unparsed content")
    return result


# ---------------------------------------------------------------------------
# Draft 2020-12 JSON Schema subset validator (stdlib only)
# ---------------------------------------------------------------------------

def _type_matches(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    return False


def validate_against_schema(data: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate a Python data structure against a Draft 2020-12 JSON Schema."""
    errors: list[str] = []

    if "const" in schema and data != schema["const"]:
        errors.append(f"{path}: expected constant {schema['const']!r}, got {data!r}")
        return errors

    if "type" in schema:
        expected_type = schema["type"]
        if not _type_matches(data, expected_type):
            errors.append(
                f"{path}: expected type {expected_type!r}, got {type(data).__name__} ({data!r})"
            )
            return errors

    if "enum" in schema and data not in schema["enum"]:
        errors.append(f"{path}: value {data!r} is not in enum {schema['enum']!r}")

    if isinstance(data, str):
        if "minLength" in schema and len(data) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(data) > schema["maxLength"]:
            errors.append(f"{path}: string longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], data):
            errors.append(f"{path}: string {data!r} does not match pattern {schema['pattern']!r}")

    if isinstance(data, (int, float)) and not isinstance(data, bool):
        if "minimum" in schema and data < schema["minimum"]:
            errors.append(f"{path}: value {data} < minimum {schema['minimum']}")

    if isinstance(data, list):
        if "minItems" in schema and len(data) < schema["minItems"]:
            errors.append(f"{path}: array has {len(data)} items, minimum is {schema['minItems']}")
        if schema.get("uniqueItems"):
            seen: list[Any] = []
            for item in data:
                if item in seen:
                    errors.append(f"{path}: duplicate array item {item!r}")
                else:
                    seen.append(item)
        if "items" in schema and isinstance(schema["items"], dict):
            for idx, item in enumerate(data):
                errors.extend(validate_against_schema(item, schema["items"], f"{path}[{idx}]"))

    if isinstance(data, dict):
        props = schema.get("properties", {})
        for req_key in schema.get("required", []):
            if req_key not in data:
                errors.append(f"{path}: missing required field {req_key!r}")
        if schema.get("additionalProperties") is False:
            for key in data:
                if key not in props:
                    errors.append(f"{path}: unknown field {key!r} (additionalProperties is false)")
        for key, val in data.items():
            if key in props and isinstance(props[key], dict):
                errors.extend(validate_against_schema(val, props[key], f"{path}.{key}"))

    return errors


# ---------------------------------------------------------------------------
# Individual validation suites
# ---------------------------------------------------------------------------

def check_schemas(errors: list[str]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Validate Charter and Proof Envelope JSON Schemas."""
    charter_schema_path = REPO_ROOT / "charter" / "geometer-charter.v1.schema.json"
    envelope_schema_path = REPO_ROOT / "proof" / "envelope.v1.schema.json"
    loaded: list[dict[str, Any] | None] = []

    for label, path in [
        ("charter schema", charter_schema_path),
        ("proof envelope schema", envelope_schema_path),
    ]:
        if not path.is_file():
            errors.append(f"Missing {label}: {path.relative_to(REPO_ROOT)}")
            loaded.append(None)
            continue
        try:
            doc = load_json_strict(path)
        except Exception as exc:
            errors.append(f"Failed to parse {path.relative_to(REPO_ROOT)}: {exc}")
            loaded.append(None)
            continue

        if doc.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            errors.append(f"{path.relative_to(REPO_ROOT)}: $schema must be Draft 2020-12")
        if doc.get("type") != "object":
            errors.append(f"{path.relative_to(REPO_ROOT)}: root type must be 'object'")
        props = doc.get("properties", {})
        for req in doc.get("required", []):
            if req not in props:
                errors.append(f"{path.relative_to(REPO_ROOT)}: required field {req!r} missing from properties")
        loaded.append(doc)

    # Verify required proof envelope enums exist
    envelope_schema = loaded[1]
    if envelope_schema is not None:
        props = envelope_schema.get("properties", {})
        expected_profiles = {"core", "commerce", "markets", "memory", "privacy", "quantum", "custom"}
        actual_profiles = set(props.get("profile", {}).get("enum", []))
        if not expected_profiles.issubset(actual_profiles):
            errors.append(f"envelope schema missing profiles: {sorted(expected_profiles - actual_profiles)}")

        expected_suites = {"ed25519", "ml-dsa-65", "ed25519+ml-dsa-65"}
        actual_suites = set(props.get("signature_suite", {}).get("enum", []))
        if not expected_suites.issubset(actual_suites):
            errors.append(f"envelope schema missing signature suites: {sorted(expected_suites - actual_suites)}")

        expected_tees = {"amd-sev-snp", "intel-tdx"}
        actual_tees = set(
            props.get("attestation", {}).get("properties", {}).get("tee_type", {}).get("enum", [])
        )
        if not expected_tees.issubset(actual_tees):
            errors.append(f"envelope schema missing TEE types: {sorted(expected_tees - actual_tees)}")

    return loaded[0], loaded[1]


def canonical_charter_digest(doc: dict[str, Any]) -> str:
    """Compute the normative SHA-256 digest over UTF-8 compact sorted-key JSON."""
    canonical = json.dumps(
        doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def validate_charter_doc(doc: Any, charter_schema: dict[str, Any] | None) -> list[str]:
    """Validate one Charter document against the JSON Schema and semantic invariants."""
    doc_errors: list[str] = []

    if charter_schema is not None:
        doc_errors.extend(validate_against_schema(doc, charter_schema))

    # Additional semantic invariants beyond structural JSON Schema checks
    if not isinstance(doc, dict):
        return doc_errors

    for field in ("version", "title"):
        val = doc.get(field)
        if isinstance(val, str) and not val.strip():
            doc_errors.append(f"{field} must be non-empty and non-whitespace")

    owner = doc.get("owner")
    if isinstance(owner, dict):
        for field in ("role", "approval_system", "contact"):
            val = owner.get(field)
            if isinstance(val, str) and not val.strip():
                doc_errors.append(f"owner.{field} must be non-empty")

    action = doc.get("action")
    if isinstance(action, dict):
        for field in ("name", "target", "system_of_record", "description"):
            val = action.get(field)
            if isinstance(val, str) and not val.strip():
                doc_errors.append(f"action.{field} must be non-empty")

    autonomy = doc.get("autonomy")
    if isinstance(autonomy, dict):
        for field in ("allow", "require_human", "forbid"):
            items = autonomy.get(field)
            if isinstance(items, list):
                for idx, item in enumerate(items):
                    if isinstance(item, str) and not item.strip():
                        doc_errors.append(f"autonomy.{field}[{idx}] must be non-whitespace")

    modules = doc.get("modules")
    if isinstance(modules, dict):
        privacy = modules.get("privacy")
        if isinstance(privacy, dict) and isinstance(privacy.get("redact_fields"), list):
            for idx, item in enumerate(privacy["redact_fields"]):
                if isinstance(item, str) and not item.strip():
                    doc_errors.append(
                        f"modules.privacy.redact_fields[{idx}] must be non-whitespace"
                    )

    tests = doc.get("tests")
    if isinstance(tests, dict):
        runner = tests.get("runner")
        if isinstance(runner, dict):
            cmd = runner.get("command")
            if isinstance(cmd, str) and not cmd.strip():
                doc_errors.append("tests.runner.command must be non-empty")

    coverage = doc.get("coverage")
    if isinstance(coverage, dict):
        covered_paths = coverage.get("covered_paths")
        if not covered_paths:
            doc_errors.append("coverage.covered_paths must be non-empty")
        elif isinstance(covered_paths, list):
            for idx, item in enumerate(covered_paths):
                if isinstance(item, str) and not item.strip():
                    doc_errors.append(f"coverage.covered_paths[{idx}] must be non-whitespace")

        exclusions = coverage.get("exclusions")
        if not exclusions:
            doc_errors.append("coverage.exclusions must be non-empty (Honesty Invariant)")
        elif isinstance(exclusions, list):
            for idx, item in enumerate(exclusions):
                if isinstance(item, str) and not item.strip():
                    doc_errors.append(f"coverage.exclusions[{idx}] must be non-whitespace")

    # G4 workflows MUST enable cryptographic signing with an explicit suite
    if doc.get("target_level") == "G4":
        signing = modules.get("signing") if isinstance(modules, dict) else None
        if not isinstance(signing, dict) or signing.get("enabled") is not True:
            doc_errors.append("target_level G4 requires modules.signing.enabled == true")
        suite = signing.get("suite") if isinstance(signing, dict) else None
        if not isinstance(suite, str) or not suite.strip():
            doc_errors.append("target_level G4 requires modules.signing.suite")

    # Optional ADR-0072 hardware-inspired authority primitives semantic checks
    if isinstance(autonomy, dict):
        simplex = autonomy.get("simplex_fallback")
        if isinstance(simplex, dict):
            target = simplex.get("target")
            if isinstance(target, str) and not target.strip():
                doc_errors.append("autonomy.simplex_fallback.target must be non-whitespace")
            desc = simplex.get("description")
            if isinstance(desc, str) and not desc.strip():
                doc_errors.append("autonomy.simplex_fallback.description must be non-whitespace")

        hw_app = autonomy.get("hardware_approval")
        if isinstance(hw_app, dict):
            methods = hw_app.get("methods")
            if hw_app.get("required") is True and (not isinstance(methods, list) or len(methods) == 0):
                doc_errors.append(
                    "autonomy.hardware_approval.methods must be non-empty when required == true"
                )
            rp_id = hw_app.get("rp_id")
            if isinstance(rp_id, str) and not rp_id.strip():
                doc_errors.append("autonomy.hardware_approval.rp_id must be non-whitespace")

    leases = doc.get("leases")
    if isinstance(leases, dict):
        default_ttl = leases.get("default_ttl_seconds")
        max_ttl = leases.get("max_ttl_seconds")
        if (
            isinstance(default_ttl, int)
            and not isinstance(default_ttl, bool)
            and isinstance(max_ttl, int)
            and not isinstance(max_ttl, bool)
            and default_ttl > max_ttl
        ):
            doc_errors.append("leases.default_ttl_seconds must be <= leases.max_ttl_seconds")

    rev_cats = doc.get("revocation_categories")
    if isinstance(rev_cats, list):
        for idx, cat in enumerate(rev_cats):
            if isinstance(cat, str) and not cat.strip():
                doc_errors.append(f"revocation_categories[{idx}] must be non-whitespace")

    return doc_errors


def check_examples(charter_schema: dict[str, Any] | None, errors: list[str]) -> int:
    """Validate all example Charters under examples/."""
    examples_dir = REPO_ROOT / "examples"
    files = sorted(
        list(examples_dir.glob("*.geometer.yaml")) + list(examples_dir.glob("*.geometer.json"))
    )
    if not files:
        errors.append("No example Charters found in examples/")
        return 0

    seen_ids: set[str] = set()
    for path in files:
        rel = path.relative_to(REPO_ROOT)
        try:
            if path.suffix == ".json":
                doc = load_json_strict(path)
            else:
                doc = parse_yaml_stdlib(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{rel}: parse error: {exc}")
            continue

        for err in validate_charter_doc(doc, charter_schema):
            errors.append(f"{rel}: {err}")

        if isinstance(doc, dict):
            cid = doc.get("id")
            if isinstance(cid, str):
                if cid in seen_ids:
                    errors.append(f"{rel}: duplicate Charter id {cid!r}")
                seen_ids.add(cid)

    return len(files)


def check_charter_vectors(
    charter_schema: dict[str, Any] | None, errors: list[str]
) -> dict[str, int]:
    """Validate shared cross-language Charter conformance vectors in charter/vectors.json."""
    stats = {"positive": 0, "negative": 0, "digests_verified": 0}
    vectors_path = REPO_ROOT / "charter" / "vectors.json"
    if not vectors_path.is_file():
        errors.append("Missing charter/vectors.json")
        return stats

    try:
        vec_doc = load_json_strict(vectors_path)
    except Exception as exc:
        errors.append(f"charter/vectors.json: parse error: {exc}")
        return stats

    if not isinstance(vec_doc, dict):
        errors.append("charter/vectors.json: root must be a JSON object")
        return stats

    positive = vec_doc.get("positive")
    negative = vec_doc.get("negative")
    if not isinstance(positive, list) or not positive:
        errors.append("charter/vectors.json: 'positive' must be a non-empty list")
        positive = []
    if not isinstance(negative, list) or not negative:
        errors.append("charter/vectors.json: 'negative' must be a non-empty list")
        negative = []

    seen_ids: set[str] = set()

    for idx, entry in enumerate(positive):
        if not isinstance(entry, dict):
            errors.append(f"charter/vectors.json positive[{idx}]: entry must be an object")
            continue
        vid = entry.get("id")
        if not isinstance(vid, str) or not vid.strip():
            errors.append(f"charter/vectors.json positive[{idx}]: missing id")
            vid = f"positive[{idx}]"
        elif vid in seen_ids:
            errors.append(f"charter/vectors.json: duplicate vector id {vid!r}")
        else:
            seen_ids.add(vid)

        charter = entry.get("charter")
        if not isinstance(charter, dict):
            errors.append(f"charter/vectors.json positive ({vid}): missing charter object")
            continue

        charter_errors = validate_charter_doc(charter, charter_schema)
        for err in charter_errors:
            errors.append(f"charter/vectors.json positive ({vid}): {err}")

        expected_digest = entry.get("expected_digest")
        if not isinstance(expected_digest, str) or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", expected_digest
        ):
            errors.append(
                f"charter/vectors.json positive ({vid}): invalid expected_digest {expected_digest!r}"
            )
            continue

        actual_digest = canonical_charter_digest(charter)
        if actual_digest != expected_digest:
            errors.append(
                f"charter/vectors.json positive ({vid}): digest mismatch "
                f"(expected {expected_digest}, got {actual_digest})"
            )
        else:
            stats["digests_verified"] += 1

    for idx, entry in enumerate(negative):
        if not isinstance(entry, dict):
            errors.append(f"charter/vectors.json negative[{idx}]: entry must be an object")
            continue
        vid = entry.get("id")
        if not isinstance(vid, str) or not vid.strip():
            errors.append(f"charter/vectors.json negative[{idx}]: missing id")
            vid = f"negative[{idx}]"
        elif vid in seen_ids:
            errors.append(f"charter/vectors.json: duplicate vector id {vid!r}")
        else:
            seen_ids.add(vid)

        hint = entry.get("expected_error_hint")
        if not isinstance(hint, str) or not hint.strip():
            errors.append(
                f"charter/vectors.json negative ({vid}): missing expected_error_hint"
            )

        charter = entry.get("charter")
        if not isinstance(charter, dict):
            errors.append(f"charter/vectors.json negative ({vid}): missing charter object")
            continue

        charter_errors = validate_charter_doc(charter, charter_schema)
        if not charter_errors:
            errors.append(
                f"charter/vectors.json negative ({vid}): unexpectedly passed validation "
                f"(expected error hint: {hint!r})"
            )

    stats["positive"] = len(positive)
    stats["negative"] = len(negative)
    return stats


def check_protocol(errors: list[str]) -> dict[str, int]:
    """Verify protocol/core.toml and protocol/fixtures/vectors.json integrity."""
    stats = {"records": 0, "enums": 0, "unions": 0, "positive_vectors": 0, "negative_vectors": 0, "fixture_files": 0}
    core_toml = REPO_ROOT / "protocol" / "core.toml"
    if not core_toml.is_file():
        errors.append("Missing protocol/core.toml")
    else:
        try:
            import tomllib  # Python 3.11+ stdlib

            parsed = tomllib.loads(core_toml.read_text(encoding="utf-8"))
            proto = parsed.get("meta", {}).get("protocol")
            if proto != "geo/2":
                errors.append(f"protocol/core.toml: expected meta.protocol == 'geo/2', got {proto!r}")
            stats["records"] = len(parsed.get("record", {}))
            stats["enums"] = len(parsed.get("enum", {}))
            stats["unions"] = len(parsed.get("union", {}))
        except ImportError:
            # Graceful fallback for Python < 3.11: verify meta.protocol header line
            raw = core_toml.read_text(encoding="utf-8")
            if 'protocol = "geo/2"' not in raw:
                errors.append("protocol/core.toml: missing protocol = \"geo/2\"")
        except Exception as exc:
            errors.append(f"protocol/core.toml: TOML parse error: {exc}")

    # Verify protocol/fixtures/vectors.json
    vectors_path = REPO_ROOT / "protocol" / "fixtures" / "vectors.json"
    if not vectors_path.is_file():
        errors.append("Missing protocol/fixtures/vectors.json")
    else:
        try:
            vec_doc = load_json_strict(vectors_path)
            positive = vec_doc.get("positive")
            negative = vec_doc.get("negative")
            if not isinstance(positive, list) or not positive:
                errors.append("protocol/fixtures/vectors.json: 'positive' must be a non-empty list")
            if not isinstance(negative, list) or not negative:
                errors.append("protocol/fixtures/vectors.json: 'negative' must be a non-empty list")

            seen_vec_ids: set[str] = set()
            for group_name, entries in [("positive", positive or []), ("negative", negative or [])]:
                for idx, entry in enumerate(entries):
                    vid = entry.get("id")
                    if not isinstance(vid, str) or not vid:
                        errors.append(f"vectors.json {group_name}[{idx}]: missing id")
                    elif vid in seen_vec_ids:
                        errors.append(f"vectors.json: duplicate vector id {vid!r}")
                    else:
                        seen_vec_ids.add(vid)
                    if not isinstance(entry.get("type"), str) or not entry["type"]:
                        errors.append(f"vectors.json {group_name}[{idx}] ({vid}): missing type")
                    if "input" not in entry and "input_b64" not in entry:
                        errors.append(f"vectors.json {group_name}[{idx}] ({vid}): missing input/input_b64")
                    if group_name == "positive":
                        canon = entry.get("canonical")
                        if not isinstance(canon, str) or not canon:
                            errors.append(f"vectors.json positive ({vid}): missing canonical output")
                        else:
                            if canon != canon.strip():
                                errors.append(f"vectors.json positive ({vid}): canonical has outer whitespace")
                            try:
                                json.loads(canon, object_pairs_hook=_no_duplicate_keys_hook)
                            except Exception as exc:
                                errors.append(f"vectors.json positive ({vid}): canonical not valid JSON: {exc}")
                    else:
                        if not isinstance(entry.get("error"), str) or not entry["error"]:
                            errors.append(f"vectors.json negative ({vid}): missing expected error")

            stats["positive_vectors"] = len(positive or [])
            stats["negative_vectors"] = len(negative or [])
        except Exception as exc:
            errors.append(f"protocol/fixtures/vectors.json: parse error: {exc}")

    # Verify every JSON file under protocol/fixtures parses cleanly
    fixtures_root = REPO_ROOT / "protocol" / "fixtures"
    if fixtures_root.is_dir():
        for jf in sorted(fixtures_root.rglob("*.json")):
            stats["fixture_files"] += 1
            try:
                load_json_strict(jf)
            except Exception as exc:
                errors.append(f"{jf.relative_to(REPO_ROOT)}: invalid JSON: {exc}")

    return stats


def check_proof_fixtures(errors: list[str]) -> dict[str, int]:
    """Verify proof/fixtures/assessment/ JSON files and referenced evidence digests."""
    stats = {"assessment_json_files": 0, "evidence_digests_verified": 0}
    assess_dir = REPO_ROOT / "proof" / "fixtures" / "assessment"
    if not assess_dir.is_dir():
        errors.append("Missing proof/fixtures/assessment/ directory")
        return stats

    for jf in sorted(assess_dir.rglob("*.json")):
        stats["assessment_json_files"] += 1
        try:
            load_json_strict(jf)
        except Exception as exc:
            errors.append(f"{jf.relative_to(REPO_ROOT)}: invalid JSON: {exc}")

    # Verify example-refund-agent.json evidence file digests on disk
    example_assess = assess_dir / "example-refund-agent.json"
    if example_assess.is_file():
        doc = load_json_strict(example_assess)
        manifest = doc.get("manifest", {})
        if manifest.get("artifact") != "example":
            errors.append("proof/fixtures/assessment/example-refund-agent.json: artifact must be 'example'")
        for ev in manifest.get("evidence", []):
            loc = ev.get("location", "")
            expected_digest = ev.get("digest", "")
            expected_size = ev.get("size")
            ev_file = assess_dir / "evidence" / Path(loc).name
            if ev_file.is_file():
                raw_bytes = ev_file.read_bytes()
                actual_digest = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
                if actual_digest != expected_digest:
                    errors.append(
                        f"{ev_file.relative_to(REPO_ROOT)}: digest mismatch "
                        f"(expected {expected_digest}, got {actual_digest})"
                    )
                elif expected_size is not None and str(len(raw_bytes)) != str(expected_size):
                    errors.append(
                        f"{ev_file.relative_to(REPO_ROOT)}: size mismatch "
                        f"(expected {expected_size}, got {len(raw_bytes)})"
                    )
                else:
                    stats["evidence_digests_verified"] += 1
            else:
                errors.append(f"Missing cited assessment evidence file: {ev_file.relative_to(REPO_ROOT)}")

    return stats


def check_review_html(errors: list[str]) -> None:
    """Verify review/geometer-review.html is offline, CSP-safe, and includes G1-G4 pill."""
    review_path = REPO_ROOT / "review" / "geometer-review.html"
    if not review_path.is_file():
        errors.append("Missing review/geometer-review.html")
        return

    html = review_path.read_text(encoding="utf-8")
    if "default-src 'none'" not in html:
        errors.append("review/geometer-review.html: missing strict CSP default-src 'none'")
    if re.search(r"""(?:src|href)\s*=\s*['"]https?://""", html, re.IGNORECASE):
        errors.append("review/geometer-review.html: must not reference external http(s) resources")
    for token in ("Assurance Level", "G1", "G2", "G3", "G4"):
        if token not in html:
            errors.append(f"review/geometer-review.html: missing required Assurance Level token {token!r}")


def main() -> int:
    errors: list[str] = []

    charter_schema, _envelope_schema = check_schemas(errors)
    example_count = check_examples(charter_schema, errors)
    charter_vec_stats = check_charter_vectors(charter_schema, errors)
    proto_stats = check_protocol(errors)
    proof_stats = check_proof_fixtures(errors)
    check_review_html(errors)

    # Honesty invariant: report exact counts, never synthetic scores or grades
    print("Geometer Open Standard Validation Summary (counts)")
    print("--------------------------------------------------")
    print(f"  Schemas checked:              2 (charter/v1, proof/envelope/v1)")
    print(f"  Example Charters validated:   {example_count}")
    print(
        f"  Charter conformance vectors:  {charter_vec_stats['positive']} positive "
        f"({charter_vec_stats['digests_verified']} digests verified), "
        f"{charter_vec_stats['negative']} negative"
    )
    print(
        f"  Protocol core.toml (geo/2):   {proto_stats['records']} records, "
        f"{proto_stats['enums']} enums, {proto_stats['unions']} unions"
    )
    print(
        f"  Protocol codec vectors:       {proto_stats['positive_vectors']} positive, "
        f"{proto_stats['negative_vectors']} negative ({proto_stats['fixture_files']} JSON files)"
    )
    print(
        f"  Proof assessment fixtures:    {proof_stats['assessment_json_files']} JSON files, "
        f"{proof_stats['evidence_digests_verified']} evidence SHA-256 digests verified"
    )
    print(f"  Offline review worksheet:     1 (CSP-safe, G1-G4 pill verified)")
    print(f"  Errors found:                 {len(errors)}")

    if errors:
        print("\nValidation errors:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\nOK: All Geometer Open Standard checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
