# AI Automations: Meeting Request Workflow

A standalone Python prototype for parsing mock meeting requests, validating fields,
suggesting fictional sample slots, handling a simulated connector failure, and logging
execution results. It does **not** connect to a real calendar, email account, or company system.

## Requirements
- Python 3.10 or newer
- No third-party packages required

## Run
Open a terminal in this folder and run:

```bash
python main.py
```

The program reads `data/sample_events.json`, prints each result, and creates:
- `logs/results.json` — structured output for each event
- `logs/workflow.log` — timestamped execution log

## Workflow
1. Trigger: load each mock event from the JSON file.
2. Parse: normalize the request fields.
3. Validate: check event ID, name, email, duration, and optional date.
4. Decision: reject invalid input; otherwise check mock availability.
5. Error handling: retry a simulated transient connector failure at most twice.
6. Human approval: successful suggestions are marked `awaiting_human_approval`.
7. Output: write JSON results and an execution log.

## Synthetic test events
- EVT-001: valid request; should produce sample slots.
- EVT-002: invalid email; should be rejected.
- EVT-003: simulated connector failure; should be logged and retried within the limit.
- Repeated EVT-001: should be identified as a duplicate and not processed twice.

## Safety and limitations
- Sample slots are fictional.
- No booking, email, or other external action is performed.
- Human approval is represented as a workflow state; it is not an actual approval UI.
- The parser uses explicit JSON fields and a simple email extraction rule. It is not an LLM/NLP model.
- Duplicate detection is in-memory for a single run; persistent deduplication is outside this prototype's scope.

## Suggested GitHub submission
Create a public or instructor-accessible repository, upload this project folder, and include
the repository URL in your submission. Do not upload private credentials or secrets.
