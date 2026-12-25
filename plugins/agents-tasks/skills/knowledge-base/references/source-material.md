# Source material: batches, digests, attachments, history

Detail of SKILL.md §"Raw knowledge ingestion", §"Durable attachments" and §"Area source history".

## Inbox batch folder

When several files belong to one source event, create an inbox batch folder:

```text
docs/resources/_inbox/<YYYY-MM-DD>-<source-slug>/
```

Use one folder per call, teammate handoff, upload bundle, or research bundle. Add a `README.md`
manifest using `assets/resource-inbox-batch.template.md` (in this skill), plus committed Markdown files such as
`transcript.md`, `notes.md`, or `chat-export.md` when available. A batch folder represents a source event, not a
permanent area folder or task folder; record the related area and task in the manifest instead.

## Digest

The `agents-tasks:distill-knowledge` workflow creates a digest at:

```text
docs/resources/_digests/<area-or-bucket>/YYYY-MM-DD-<source-slug>.md
```

Each digest should name the source, distillation date, digest bucket, affected areas, executive
summary, key facts, decisions and constraints, domain terms, architecture notes, risks, suggested
knowledge-base updates, and follow-ups.

## Attachment metadata

Add a nearby Markdown companion file or an attachment index, such as `README.md`, with:

- purpose
- provenance or source
- owning area or owner
- update guidance
- links to any digest, area summary, contract, component context, or task that depends on it

Keep the binary and its metadata together. If the binary is generated from a workbook or script, point
the metadata back to the generating workbook and explain how to rebuild it.

## Source history rows

Each source row records:

- date
- source title and type
- origin or participants
- why it was added
- stored location
- digest link
- related tasks or canonical docs
- status (`new`, `distilled`, `attached`, `superseded`, or `archived`)
