
from pathlib import Path
from uuid import uuid4

from flask import Flask, render_template, request, jsonify

# Make sure the logs folder exists before importing main.py.
ROOT = Path(__file__).resolve().parent


# Import the existing workflow.
from main import (
    SAMPLE_SLOTS,
    MockAvailabilityConnector,
    process_event
)

app = Flask(__name__)

# Shared workflow objects.
connector = MockAvailabilityConnector(SAMPLE_SLOTS)
seen_event_ids = set()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/submit", methods=["POST"])
def submit_request():

    data = request.get_json(silent=True) or {}

    try:
        duration = int(data.get("duration", 30))
    except (ValueError, TypeError):
        duration = None

    # Convert website form data into the format
    # expected by the existing Python workflow.
    event = {
        "event_id": str(data.get("event_id") or uuid4()),
        "name": data.get("name", ""),
        "email": data.get("email", ""),
        "duration_minutes": duration,
        "preferred_date": data.get("date", "")
    }

    # Run the actual workflow from main.py.
    result = process_event(
        event,
        connector,
        seen_event_ids
    )

    return jsonify(result)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)