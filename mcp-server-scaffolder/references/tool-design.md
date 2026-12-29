# Designing tools agents use well

An agent decides which tool to call, and with what arguments, almost entirely from the tool's **name, description and parameter descriptions**. Generated descriptions come from the API spec, which was written for developers. Rewrite them for an agent.

## Choose the right tools

- **Smallest useful set.** Expose what the use case needs, not the whole API. Start read-only. Over ~30 tools, agents pick worse and each request costs more context.
- **One clear job per tool.** If two tools overlap, merge them or say in each description when to use which.
- **Shape tools around tasks, not endpoints**, where it helps: a `find_customer` that searches by name *or* email beats three near-identical endpoints. Edit the generated code freely.
- **Paging and filters** on list tools (`limit`, `query`, `status`), with sensible defaults, so the agent can ask for little data.

## Names

- `snake_case`, verb first: `search_books`, `get_book`, `create_order`, `cancel_order`.
- Consistent verbs: `search_`/`list_` (many), `get_` (one by ID), `create_`, `update_`, `delete_`/`cancel_`.
- No API jargon or internal codes the agent can't interpret.

## Descriptions (the most important part)

Each tool description should answer, in 2 to 5 sentences:
1. **What it does** in plain words.
2. **When to use it**, and when to use a sibling tool instead ("Use `get_book` for full details of one book").
3. **What it returns** (key fields, how many results, units, currency).
4. **Prerequisites or limits** ("needs a book_id from `search_books`", "only orders that haven't shipped").

Good:
> Search the catalogue by title, author or genre. Returns up to `limit` books (default 10) with id, title, author, price (USD) and stock. Use `get_book` for the full description of one book.

Weak:
> Gets books.

## Parameters

- Every parameter gets a description with **format and an example**: `Date in YYYY-MM-DD, e.g. 2026-12-31`, `Order ID, e.g. "ord_123"`.
- Say where IDs come from (`from search_books`).
- Use enums for fixed choices; the generator turns OpenAPI `enum` into `Literal[...]`, which the SDK validates.
- Keep limits (`minimum`, `maximum`, `maxLength`): invalid input is rejected before the API is called.
- Prefer typed nested objects over free-form `dict`. The generator makes a `TypedDict` for simple nested objects.
- Optional parameters default to `None` and are left out of the API call.

## Results and errors

- Return compact JSON. `api.py` minifies responses and cuts them at `MAX_RESPONSE_CHARS` with a note to use filters.
- Errors must tell the agent **what to do next**: `ToolError("Not found (404) ... Check the ID, or search/list first.")`. `api.py` maps 401/403/404/429/4xx/5xx to such messages. Raise `ToolError` (not plain exceptions) in your own code: other exceptions reach the agent only as a generic "Error executing tool".

## Annotations

Set on every tool (the generator does this):

| Annotation | Meaning |
|---|---|
| `read_only_hint=True` | Doesn't change anything. Clients may run it without asking. |
| `destructive_hint=True` | May delete or irreversibly change data. Clients should ask the user. |
| `idempotent_hint=True` | Repeating it has no extra effect (GET, PUT). |
| `open_world_hint=True` | Talks to an outside system. |

Annotations are hints, not security. Destructive tools also get the `confirm` parameter, which the server itself enforces.
