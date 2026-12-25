# External knowledge root (`CONTEXT_DOCS_DIR`)

Detail of SKILL.md §"Discovery Order".

When `CONTEXT_DOCS_DIR` is configured as a central docs repo, use
`$CONTEXT_DOCS_DIR/resources/<area>/` as the canonical writable home for shared cross-repo area docs,
including area summaries, dependency graphs, feature contracts, runbooks, and component contexts. For
repo-specific external context, use `$CONTEXT_DOCS_DIR/<source-repo>/` as the writable knowledge root
for that source repo:

- `$CONTEXT_DOCS_DIR/<source-repo>/CONTEXT.md` for the domain glossary
- `$CONTEXT_DOCS_DIR/<source-repo>/resources/<area>/runbooks/<scenario-slug>.md` for sanitized
  operational runbooks
- `$CONTEXT_DOCS_DIR/<source-repo>/resources/<area>/components/<component-slug>/CONTEXT.md` for
  component contexts
