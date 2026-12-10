# CloneHunter

My CS410 project finds Java functions inside an uploaded codebase. The demo has
three steps: upload a ZIP, prepare the methods, and describe a function to search
for. Matching results include the source code, file, line numbers, and a reason.

## Run

Requires Python 3.11+, internet access for setup/API calls, and a Gemini API key.

1. Copy `.env.example` to `.env` and set `GEMINI_API_KEY`.
2. Run `python3 start.py` in the project folder.
3. Open the local URL printed in the terminal, normally `http://localhost:8501`.

On Windows, use `py start.py` if needed. The launcher creates `.venv` and installs
dependencies on the first run. No Java compiler or database setup is needed.

## Demo

Upload **`sample_codebase.zip`**, included in the project root. It contains four
Java files with 16 varied utility methods. Click **Prepare codebase**, wait until
it is ready, then try:

| Search | Expected implementation |
| --- | --- |
| Collapse repeated spaces in a string | `collapseSpaces` / `normalizeSpaces` |
| Clamp an integer between minimum and maximum bounds | `clamp` / `bound` |
| Find the largest integer in an array | `largest` / `maximum` |
| Reverse a string | `reverse` |
| Send an email | No likely match expected |

Any other ZIP of small Java source files can be used. The demo accepts at most
30 methods, 100 ZIP entries, a 2 MB ZIP, and 5 MB of uncompressed content.
Other programming languages are ignored.

## How it works

- Tree-sitter reads Java method boundaries and source locations.
- Gemini describes each method and embeds that description as a numeric vector.
- NumPy ranks the methods by cosine similarity to the search description.
- One batched Gemini check reads the top five candidates and keeps likely matches.

Only functions from the uploaded codebase are returned; the app does not generate
new implementations. If none of the retrieved candidates is a likely match, the
page displays a no-match message. This is a small retrieval prototype, so that
message is not proof that an equivalent function cannot exist elsewhere in the ZIP.
Similarity and model assessments do not prove equivalence; input assumptions and
edge cases still need inspection before reuse.

## Files

| File | Purpose |
| --- | --- |
| `start.py` | Set up and launch the page |
| `src/clonehunter/app.py` | ZIP upload and search interface |
| `src/clonehunter/project.py` | Read ZIPs, prepare methods, and search |
| `src/clonehunter/java_parser.py` | Extract Java methods |
| `src/clonehunter/gemini_client.py` | API calls, in-memory cache, and retries |
| `sample_codebase.zip` | Ready-to-upload Java examples |
| `tests/` | Offline parser, API, upload, and interface tests |

There is no database. Uploaded source, prepared vectors, cached responses, and
quota cooldowns are kept in the current browser session. Uploading a different ZIP
replaces that session's project. Starting a fresh session or restarting the server
discards this work, so preparing again may use more API quota.

## Free tier

Requests are paced at five per minute per model, with a budget of 40 HTTP attempts
per action and bounded retries for temporary errors. Preparing the sample normally
uses 16 summary requests and two embedding requests and takes a few minutes.
A new search normally adds one embedding request and one verification request.
Repeated work uses the session cache.

Quota errors leave completed work in the session. Keep the page open, wait for the
cooldown, and click preparation/search again. The app does not enable billing or
switch models. Live requests send source to Google's API. The key is read on the
server from `.env` or the environment and is never displayed in the page.

## Tests

```bash
python3 start.py --test
```

Dependency setup may need internet, but the tests use fake Gemini responses and
make no API calls. They cover ZIP validation, Java parsing, cache reuse, quota
recovery, matching/no-match behavior, and the upload/prepare/search interface.

See [START_HERE.md](START_HERE.md) for the short grading walkthrough.
