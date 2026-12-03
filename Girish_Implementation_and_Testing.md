# Implementation and Testing — Girish

## Backend implementation
The backend is implemented using Python and Flask. The root route (`/`) confirms
that the API is running and lists the available endpoints. The `/api/chat` and
`/api/check` routes accept JSON messages. Before processing, `rules.py` checks
that a message is present, is a string, is not empty, does not contain a null
character, and does not exceed the configured 1,000-character limit.

Valid messages are passed to the decision adapter. The adapter returns a label,
confidence score and action (`allow`, `flag` or `block`). The backend records
each result in an SQLite database. `db.py` uses parameterised SQL statements
and stores no more than the first 200 characters of a message.

## Database
The `decisions` table stores an ID, shortened message, predicted label, score,
decision and UTC timestamp. `/api/stats` returns the total number of checks
and counts grouped by decision.

## API endpoints
- `GET /`: health/status information.
- `POST /api/chat`: checks a message and returns a simple reply plus the security result.
- `POST /api/check`: returns the security label, score and decision.
- `GET /api/stats`: returns stored decision counts.
- `GET /api/evaluation`: returns model metrics when Joel supplies `reports/evaluation.json`.
- `POST /api/run-tests`: runs the local Pytest suite for demonstration.

## Testing
Automated tests cover the home route, missing and empty messages, messages above
the length limit, non-string input, null characters, a normal message, a prompt
injection example, the chat route and the statistics route. Run the tests with
`pytest -q`.

## Current limitation and team integration
The included `decision.py` is a temporary keyword-based baseline, not the final
trained machine-learning model. Joel must connect the trained TF-IDF and Logistic
Regression model and supply real evaluation metrics. The team should then rerun
all tests and record the actual results. The API should remain local during the
student demonstration unless authentication and deployment security are added.
