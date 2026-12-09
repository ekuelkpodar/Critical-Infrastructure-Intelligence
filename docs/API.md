# Local read API (`/v2`)

`cii serve [--db STORE] [--regkg CHECKOUT]` starts it on `127.0.0.1:8765`.

**Not a product API.** There is no authentication or tenancy yet, so the
server refuses any non-loopback address, accepts GET only and never writes.
Reviewer and assessment endpoints from the roadmap (`POST /v2/assessments`,
`POST /v2/review/decisions`, `/v2/alerts`) are not built.

Every response is `{"request_id", "data"}` or `{"request_id", "error": {"code", "message"}}`.
Lists take `limit` (1-100) and an opaque `cursor`, and return `next_cursor`.

| Endpoint | Returns |
| --- | --- |
| `GET /v2/sectors` | The 16 sectors and profile status |
| `GET /v2/sectors/{id}` | One sector and its discovery-scope profile |
| `GET /v2/sectors/{id}/coverage?as_of=YYYY-MM-DD` | Coverage per jurisdiction layer with denominators |
| `GET /v2/sources` | Source and rights registry |
| `GET /v2/plan?sector=a,b` | Dry-run plan (all sectors when omitted) |
| `GET /v2/modules` | Sector and engine modules visible to this deployment |
| `GET /v2/ontology` | Every entity kind and predicate with its owning module |
| `GET /v2/changes?since=YYYY-MM-DD&until=&sector=a,b` | Observed CFR changes with candidate documents and sectors (needs `--regkg`). With `--raw`, also the records in fetched datasets dated in the window; without it `datasets` is null, meaning not looked at |
| `GET /v2/regkg` | Which CFR targets RegKG holds (needs `--regkg`) |
| `GET /v2/entities/{id}` | An entity and its reviewed facts (needs `--db`) |
| `GET /v2/graph/neighborhood?start=ID&depth=1..3&limit=1..100` | Reviewed edges with citations (needs `--db`) |
| `GET /v2/health` | Whether the server is up, what it was started with, and that it is read-only and unauthenticated |
| `GET /v2/capabilities` | Each served sector's product maturity (M0 to M7) with the evidence for every level, and which of the eight shared capabilities are on for it. Worked out, never declared |
| `GET /v2/sectors/{id}/analytics` | The sector's stored questions, each with the sources it rests on and its caveat |
| `GET /v2/sectors/{id}/analytics/{analytic}` | One answered from reviewed evidence, limited to its sources, with citations (needs `--db`) |
| `GET /v2/find/{kind}?where=FACT[.FIELD]OP VALUE&follow=PRED,~PRED&count_by=...&limit=1..100` | Entities of a kind whose reviewed facts meet every condition, with the assertions each match rests on (needs `--db`). `where` repeats; conditions on one fact must hold for the same recorded value. Operators: `=` `!=` `^=` (starts with) `~=` (contains) `>=` `<=` `>` `<`. A value the source left out never matches, not even `!=`. With nothing reviewed the answer is empty, which does not mean none exist; `cii find --include-candidates` searches candidates too |

Entity and graph answers contain `reviewed` or `approved` assertions only and
no parameter widens that. To see candidates, use `cii neighborhood --include-candidates`
on the machine that holds the store.

## One-sector deployments

`cii serve --sector chem` serves only that sector. Other sectors answer 404, exactly like an unknown id, and `/v2/plan`, `/v2/changes` and `/v2/sources` are limited to it. This is scoping, not security: there is no authentication, and the store is not partitioned by sector.
