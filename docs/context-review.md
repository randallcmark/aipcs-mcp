# Reviewing MCP context costs

When a change affects what agents see, ask whether the extra context helps
them recall or preserve useful information. A longer description might avoid
a failed write. A short field might save a second lookup. A field repeated
on every row might cost more than fetching detail for one record.

Use these measurements as evidence in review. There is no token ceiling or
requirement to make every response smaller. CI checks the measurement method
and the synthetic workflow. An increase alone does not fail the tests.

## Run a comparison

From the repository root with the [development setup](../CONTRIBUTING.md),
run the offline byte report with `uv run --python 3.14 python tests/measure_context.py`.
The script starts a local stdio server and uses an isolated temporary SQLite
store with synthetic data. It prints counts only.

For token estimates, save the baseline on the base revision and
run the comparison after applying the change. Keep the same fixture, SDK, Python and
tokenizer versions. The optional tokenizer may download its public vocabulary
on first use.

```sh
baseline=$(mktemp)
uv run --python 3.14 --with tiktoken==0.14.0 python tests/measure_context.py --tokens o200k_base --json > "$baseline"
uv run --python 3.14 --with tiktoken==0.14.0 python tests/measure_context.py --tokens o200k_base --compare "$baseline"
```

The comparison shows absolute and percentage changes for each row, including
the complete recall and update sequence. Use `cl100k_base` in both commands
to check another encoding. The counts describe the specific strings below.
A host can wrap, defer, transform or discard content before a model sees it.

## Read the report

- **Discovery.** `instructions` measures the initialization guidance.
  `catalogue/wire` measures one JSON-RPC response without the line ending.
  The component rows measure separate arrays of descriptions or schemas.
  The two input projections retain names, descriptions and input schemas
  for either bootstrap, summary and search or all tools. A single catalogue
  fetch can leave definitions in context across many turns. Count a retained
  set once when estimating occupied space.
- **Calls.** `request` is the tool name and arguments. `text` is one text
  result. `structured` is the equivalent structured content. `wire` is the
  full JSON-RPC response containing both. Reconstructed JSON uses compact
  UTF-8. Treat these as overlapping views. Do not add them together.
- **Recall + update.** Sum each request and its text result separately for
  bootstrap, summary, exact search and update. The search returns the record
  version needed for the write. Setup, a separate get, a stale write,
  history and list pages of 1, 5 and 50 are outside this total. Small pages
  can include a continuation cursor.
- **Page alternatives.** Each includes the same 50-record list request and
  one result. The current page has no contributor information. Simulated
  labels show which revisions share a contributor within a page. A mapping
  to synthetic identifiers supports comparison across pages. Try three
  recurring contributors and fifty distinct ones. The history alternative
  adds one request and one two-event response with a simulated contributor
  on the update. It answers who updated one chosen record. None of these
  simulated fields is sent to the service.

As a scale example, one run with `o200k_base` used about 680 tokens for
recall and update. In a hypothetical 262,000-token window that is about
0.26%. Retaining all 21 input definitions would separately occupy about
9,000 tokens (3.4%). A full catalogue response measured about 37,500 tokens.
Use the projection that fits the client. These figures measure neither
actual client residency nor how often an agent chooses to use memory.

## Decide whether the change helps

Generated identifiers, timestamps and cursors vary. For small differences,
repeat the baseline three times and treat the observed range for each row
as normal variation. Repeat on the candidate before attributing a shift to
the change. Inspect a large delta for duplicated content or a changed fixture.

For a material change, consider including one sentence in the PR explaining the task,
the observed difference and what the agent gains or loses. For example,
an extra 40 tokens per page may be worthwhile if agents routinely avoid a
250-token follow-up. If the information is rarely used, compare an explicit
detail request. Keep the more useful behaviour and use the accepted revision
as the next baseline.
