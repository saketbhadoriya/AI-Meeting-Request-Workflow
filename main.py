
"""
AI Automations - Meeting Request Workflow
Standalone prototype using mock JSON input and a simulated availability connector.
No real calendar, email, or booking action is performed.
"""
from __future__ import annotations

import json
import logging
import re
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "sample_events.json"

# Use temporary storage on Vercel and the normal logs folder locally.
if os.environ.get("VERCEL"):
    LOG_DIR = Path("/tmp/meeting_request_workflow_logs")
else:
    LOG_DIR = ROOT / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / "workflow.log"
OUTPUT_FILE = LOG_DIR / "results.json"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("meeting_workflow")

# Sample slots are deliberately fictional and local to this prototype.
SAMPLE_SLOTS = [
    {"date": "2026-12-14", "start": "10:00", "end": "10:30"},
    {"date": "2026-12-14", "start": "11:00", "end": "11:30"},
    {"date": "2026-12-15", "start": "14:00", "end": "14:30"},
    {"date": "2026-12-16", "start": "09:30", "end": "10:00"},
    {"date": "2026-12-16", "start": "15:00", "end": "15:30"},
]

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)


def parse_request(event: dict[str, Any]) -> dict[str, Any]:
    """Transform a raw event into a normalized request."""
    raw_text = event.get("message", "")
    name = event.get("name", "").strip()
    email = event.get("email", "").strip()
    duration = event.get("duration_minutes", 30)
    preferred_date = event.get("preferred_date", "")

    if not email:
        match = EMAIL_PATTERN.search(raw_text)
        email = match.group(0) if match else ""

    return {
        "event_id": event.get("event_id", "missing-id"),
        "name": name,
        "email": email,
        "duration_minutes": duration,
        "preferred_date": preferred_date,
        "message": raw_text,
        "simulate_connector_failure": bool(
            event.get("simulate_connector_failure", False)
        ),
    }


def validate_request(request: dict[str, Any]) -> list[str]:
    errors = []

    if not request["event_id"] or request["event_id"] == "missing-id":
        errors.append("Missing event_id.")

    if not request["name"]:
        errors.append("Name is required.")

    if not EMAIL_PATTERN.match(request["email"]):
        errors.append("A valid email address is required.")

    if (
        not isinstance(request["duration_minutes"], int)
        or not 15 <= request["duration_minutes"] <= 120
    ):
        errors.append(
            "Duration must be a whole number between 15 and 120 minutes."
        )

    if request["preferred_date"]:
        try:
            date.fromisoformat(request["preferred_date"])
        except (TypeError, ValueError):
            errors.append("preferred_date must use YYYY-MM-DD format.")

    return errors


class MockAvailabilityConnector:
    """Simulates an availability service; never contacts an external system."""

    def __init__(self, slots: list[dict[str, str]]):
        self.slots = slots

    def get_available_slots(
        self, duration: int, preferred_date: str = ""
    ) -> list[dict[str, str]]:
        matches = []

        for slot in self.slots:
            if preferred_date and slot["date"] != preferred_date:
                continue

            start = datetime.strptime(slot["start"], "%H:%M")
            end = datetime.strptime(slot["end"], "%H:%M")
            minutes = int((end - start).total_seconds() / 60)

            if minutes >= duration:
                matches.append(slot)

        return matches


def get_slots_with_bounded_retry(
    connector: MockAvailabilityConnector,
    request: dict[str, Any],
    max_attempts: int = 2,
) -> tuple[list[dict[str, str]], int]:
    """Retry a simulated transient failure, with a strict attempt limit."""

    for attempt in range(1, max_attempts + 1):
        try:
            if request["simulate_connector_failure"] and attempt == 1:
                raise ConnectionError(
                    "Simulated temporary connector failure"
                )

            slots = connector.get_available_slots(
                request["duration_minutes"],
                request["preferred_date"],
            )

            return slots, attempt

        except ConnectionError as exc:
            logger.warning(
                "event_id=%s attempt=%s error=%s",
                request["event_id"],
                attempt,
                exc,
            )

            if attempt == max_attempts:
                raise

    return [], max_attempts


def process_event(
    event: dict[str, Any],
    connector: MockAvailabilityConnector,
    seen_event_ids: set[str],
) -> dict[str, Any]:

    request = parse_request(event)
    event_id = request["event_id"]

    if event_id in seen_event_ids:
        result = {
            "event_id": event_id,
            "status": "duplicate_ignored",
            "message": "Repeated event detected; no second processing was performed.",
            "suggested_slots": [],
            "external_action_performed": False,
        }

        logger.info("event_id=%s status=duplicate_ignored", event_id)
        return result

    seen_event_ids.add(event_id)
    errors = validate_request(request)

    if errors:
        result = {
            "event_id": event_id,
            "status": "rejected",
            "validation_errors": errors,
            "suggested_slots": [],
            "external_action_performed": False,
        }

        logger.warning(
            "event_id=%s status=rejected errors=%s",
            event_id,
            errors,
        )
        return result

    try:
        slots, attempts = get_slots_with_bounded_retry(
            connector, request
        )

    except ConnectionError:
        result = {
            "event_id": event_id,
            "status": "connector_failed",
            "message": "Mock availability connector failed after the retry limit.",
            "retry_limit": 2,
            "suggested_slots": [],
            "external_action_performed": False,
        }

        logger.error("event_id=%s status=connector_failed", event_id)
        return result

    result = {
        "event_id": event_id,
        "status": (
            "awaiting_human_approval" if slots
            else "no_slots_available"
        ),
        "request_summary": {
            "name": request["name"],
            "email": request["email"],
            "duration_minutes": request["duration_minutes"],
            "preferred_date": (
                request["preferred_date"] or "Any sample date"
            ),
        },
        "suggested_slots": slots[:3],
        "connector_attempts": attempts,
        "message": (
            "Sample slots found. Human approval is required before any booking action."
            if slots
            else "No matching sample slots were found."
        ),
        "external_action_performed": False,
    }

    logger.info(
        "event_id=%s status=%s attempts=%s slots=%s",
        event_id,
        result["status"],
        attempts,
        len(result["suggested_slots"]),
    )

    return result


def load_events() -> list[dict[str, Any]]:
    with DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def main() -> None:
    events = load_events()
    connector = MockAvailabilityConnector(SAMPLE_SLOTS)
    seen_event_ids: set[str] = set()
    results = []

    for event in events:
        result = process_event(event, connector, seen_event_ids)
        results.append(result)
        print(json.dumps(result, indent=2))

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(results, file, indent=2)

    print(f"\nCompleted {len(events)} event(s). Results saved to: {OUTPUT_FILE}")
    print(f"Execution log saved to: {LOG_FILE}")
    print("Safety check: this prototype performed no external action.")


if __name__ == "__main__":
    main()
