# MCP server security checklist

Go through this with the user before connecting the server to a real agent. An agent can be steered by text it reads (web pages, emails, documents, tickets), so treat every tool as something an attacker might try to trigger through the agent.

## Scope and permissions

- [ ] Only the operations the use case needs are exposed. Anything unused is removed from `server.py`.
- [ ] Started read-only; each write tool was added on purpose.
- [ ] The API credentials used by the server have the **minimum permissions** needed (a read-only key for a read-only server, a scoped token rather than an admin key).
- [ ] Destructive tools (delete, cancel, refund, send, pay, revoke) have `destructive_hint=True` **and** the `confirm` guard, and the user knows which tools these are.
- [ ] Operations that move money, send messages to people, or change permissions are marked destructive even if they're POSTs (`--destructive opId`).
- [ ] Bulk operations ("delete all", "email everyone") are left out, or limited.

## Secrets

- [ ] Credentials come only from environment variables (`<PREFIX>_API_KEY`), set in the MCP client config, never in code, tests, README examples or git.
- [ ] `.env` is in `.gitignore`; `.env.example` has placeholders only.
- [ ] Secrets are never returned in tool results or error messages, and never logged. (`api.py` logs method and path only, and silences httpx's URL logging.)
- [ ] Credentials are never accepted as tool parameters: the agent must not see or choose them.

## Input handling

- [ ] Path parameters are URL-encoded (`api.py` does this), so an ID like `../admin` can't change the endpoint.
- [ ] Parameters have types, enums and limits; the SDK rejects invalid input before the API is called.
- [ ] Any hand-written tool that touches files, shells, SQL or URLs validates its inputs strictly (allow-lists, no string-built commands or queries, no fetching arbitrary URLs).

## Output handling

- [ ] Responses are size-limited (`MAX_RESPONSE_CHARS`) so one call can't flood the agent's context or dump a whole table.
- [ ] Fields the agent doesn't need (internal IDs, personal data, tokens) are removed from results where possible.
- [ ] Text from the API is treated as data. Content written by outsiders (customer messages, ticket bodies) can contain instructions aimed at the agent; keep tools that return such content separate from powerful write tools where you can.

## Reliability

- [ ] Every request has a timeout (`<PREFIX>_TIMEOUT`, default 20 s).
- [ ] Rate limits (429) return a clear "wait and retry" message rather than retry loops.
- [ ] Errors are `ToolError`s with a next step, not stack traces.

## Transport and deployment

- [ ] Local use: stdio transport (the default). Nothing listens on the network.
- [ ] If served over HTTP (`streamable-http`) to several users: it sits behind authentication (the SDK supports OAuth via `auth`/`token_verifier`), uses HTTPS, and each user's actions use **their own** credentials, not one shared admin key.
- [ ] Dependencies are pinned to a major version (`mcp>=2.4,<3`) and updated deliberately.

## Testing

- [ ] `pytest` passes (destructive tools refuse without confirm; errors are helpful; credentials are sent).
- [ ] `lint_tools.py` shows no errors.
- [ ] Write and destructive tools were only ever tried against a test or sandbox environment.
