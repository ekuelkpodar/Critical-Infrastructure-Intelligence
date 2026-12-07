# Architecture

| Document | What it answers |
| --- | --- |
| [AUDIT.md](AUDIT.md) | What actually exists, measured, and where the documents disagreed with it |
| [ADR 0003](../adr/0003-modular-monorepo.md) | The decision: a modular monorepo with sector and engine modules |
| [DEPENDENCIES.md](DEPENDENCIES.md) | The layers, the dependency graph and the rules a test enforces |
| [MIGRATION.md](MIGRATION.md) | The order of change, and what must stay working at each step |
| [BACKLOG.md](BACKLOG.md) | What is not built, in priority order, each with its acceptance test |
| [TESTING.md](TESTING.md) | Test strategy and the measurable acceptance criteria, with today's values |

Short version: the core is shared and already works. A sector is a module
that adds vocabulary, dataset bindings and schemas. Three sectors and one
engine run on it today. Most of the ten objectives are **not** built yet;
BACKLOG.md says which.
