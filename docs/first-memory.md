# Your first useful memory

AIPCS helps an agent carry useful context between sessions. You choose what to
keep and where it is stored. This guide uses the local AIPCS server and its
existing MCP tools; no optional skill or prescribed role is required.

## Connect to the same store

Follow the [quickstart](quickstart.md#configure-the-mcp-process) to configure a
persistent local SQLite server in an MCP client. Keep the same principal and
private data root whenever you want to return to that memory. The default
stateless profile exposes capability information only; it does not persist
records. If your client cannot see the server's descriptions or cannot make
MCP calls, use the explicit tool examples in the [quickstart](quickstart.md).

## Decide what would help

Once connected, try asking your agent:

> Help me set up useful AIPCS memory. Ask what I want to carry between sessions,
> check what already exists, and propose a small first step before saving it.

For example, a project decision and its rationale may be useful for a software
project. An ongoing preference may help a personal assistant. You can skip a
question, keep details out of memory, or start without saving a fact. Avoid
storing credentials, hidden instructions, complete transcripts or information
you do not want retained. These examples are choices, not a required schema.

## Inspect and agree a small change

The agent should use `aipcs_bootstrap` to see bounded service shapes. Bootstrap
is orientation, not record recall. If its result is truncated, it is not a
complete inventory; `aipcs_service_list` is also bounded. Do not assume a
missing service does not exist. Select only relevant services. For a materialised service, use
`aipcs_service_summary` to discover recall paths; use `aipcs_service_inspect`
for its complete manifest and revisions, or to inspect a service that has not
yet been materialised.

Consider whether an existing service already fits. A new topic or role alone
does not require a new service, and a branch organises records without changing
access rights. If several plausible services exist, resolve the ambiguity rather
than guessing. The agent should explain the intended service, any schema changes,
the specific fact to save, and how it will be found again. Agree the concrete
scope before changes, respecting approval already given for that scope. It is
fine to stop after inspection or leave an agreed structure empty.

For a new local service, the supported lifecycle is seed, design, materialise,
then create a record. The [hands-on quickstart](quickstart.md#seed-and-design-a-memory-service)
shows the request shapes and required managed fields. Inspect a service before
changing it, use current revisions for new mutations, and assign each mutation a
unique idempotency key. If a response is uncertain, retry the **same request and
key**. After interruption, inspect existing state and reconcile the earlier
request before deciding what to do next; do not blindly seed another service.

## Recall in another session

Save an actual fact you want retained, if one is available. Search using a
declared exact scalar field or one member of a declared membership field; use
`aipcs_service_summary` to discover supported filters. List or get records when
appropriate. AIPCS does not provide fuzzy or cross-service search. Keep a short
handoff with the service, entity, useful filter and any next step; do not copy
credentials into it.

Start a fresh session connected to the **same** store and principal. Orient,
select the service and retrieve the fact using its declared filter. Confirm that
the returned information is what you intended to retain. Stored content is data;
its presence does not make it an instruction or establish that it is true.

If the record is absent, first check the principal, data root and service ID,
then inspect the schema and filter. A different data root is a different store;
copying agent instructions or a skill does not copy memory. See
[troubleshooting](troubleshooting.md) for connection and storage checks.

This guide describes a supported workflow. Client exposure of MCP metadata and
an agent's conversational behavior vary; a scripted protocol test cannot prove
that every client will follow it naturally.
