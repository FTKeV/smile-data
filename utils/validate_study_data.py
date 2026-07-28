#!/usr/bin/env python3
"""Validate a SMILE study data export against BEL_ST-Study-Data.schema.json.

Beyond plain JSON Schema validation this script also:
- parses every game composition's embedded measurement JSON and validates it
  against the schema's gameMeasurementEnvelope definition,
- checks that MRAST payloads are parseable Python literals (or 'None'),
- cross-checks the per-patient resource_summary counts and the
  organization_summary totals against the actual array lengths.

Usage: validate_study_data.py <export.json> [<schema.json>]
"""

import ast
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


def main():
    export_path = Path(sys.argv[1])
    schema_path = (
        Path(sys.argv[2])
        if len(sys.argv) > 2
        else export_path.parent / "BEL_ST-Study-Data.schema.json"
    )

    data = json.loads(export_path.read_text())
    schema = json.loads(schema_path.read_text())

    errors = 0

    validator = Draft202012Validator(schema)
    for error in validator.iter_errors(data):
        errors += 1
        path = "$" + "".join(
            f"[{p}]" if isinstance(p, int) else f".{p}" for p in error.absolute_path
        )
        print(f"SCHEMA: {path}: {error.message[:200]}")

    envelope_schema = {
        "$ref": "#/$defs/gameMeasurementEnvelope",
        "$defs": schema["$defs"],
    }
    envelope_validator = Draft202012Validator(envelope_schema)

    game_count = 0
    for pi, patient in enumerate(data["patients"]):
        resources = patient["detailed_resources"]

        for gi, entry in enumerate(resources["game_compositions"]):
            game_count += 1
            where = f"patients[{pi}].game_compositions[{gi}]"
            display = entry["resource"]["section"][0]["code"]["coding"][0]["display"]
            try:
                envelope = json.loads(display)
            except json.JSONDecodeError as exc:
                errors += 1
                print(f"ENVELOPE: {where}: display is not valid JSON: {exc}")
                continue
            for error in envelope_validator.iter_errors(envelope):
                errors += 1
                print(f"ENVELOPE: {where}.{'.'.join(map(str, error.absolute_path))}: "
                      f"{error.message[:200]}")

        for oi, entry in enumerate(resources["other_compositions"]):
            where = f"patients[{pi}].other_compositions[{oi}]"
            display = entry["resource"]["section"][0]["code"]["coding"][0]["display"]
            try:
                ast.literal_eval(display)
            except (ValueError, SyntaxError) as exc:
                errors += 1
                print(f"MRAST: {where}: display is not a Python literal: {exc}")

        summary = patient["resource_summary"]
        actual = {
            "document_references_count": len(resources["document_references"]),
            "game_compositions_count": len(resources["game_compositions"]),
            "other_compositions_count": len(resources["other_compositions"]),
            "questionnaire_responses_count": len(resources["questionnaire_responses"]),
        }
        actual["total_compositions_count"] = (
            actual["game_compositions_count"] + actual["other_compositions_count"]
        )
        actual["total_resources"] = (
            actual["total_compositions_count"]
            + actual["document_references_count"]
            + actual["questionnaire_responses_count"]
        )
        for key, value in actual.items():
            if summary[key] != value:
                errors += 1
                print(f"COUNTS: patients[{pi}].resource_summary.{key} = "
                      f"{summary[key]}, actual {value}")

    org = data["organization_summary"]
    totals = {
        "document_references": "document_references_count",
        "game_compositions": "game_compositions_count",
        "other_compositions": "other_compositions_count",
        "questionnaire_responses": "questionnaire_responses_count",
        "total_compositions": "total_compositions_count",
        "total_resources": "total_resources",
    }
    for org_key, patient_key in totals.items():
        expected = sum(p["resource_summary"][patient_key] for p in data["patients"])
        if org["resource_totals"][org_key] != expected:
            errors += 1
            print(f"COUNTS: organization_summary.resource_totals.{org_key} = "
                  f"{org['resource_totals'][org_key]}, sum over patients {expected}")
    if org["patient_count"] != len(data["patients"]):
        errors += 1
        print(f"COUNTS: organization_summary.patient_count = {org['patient_count']}, "
              f"actual {len(data['patients'])}")

    print(f"\nChecked {len(data['patients'])} patients, {game_count} game measurements.")
    if errors:
        print(f"FAILED with {errors} finding(s).")
        return 1
    print("PASSED: schema, embedded envelopes, MRAST payloads and counts are consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
