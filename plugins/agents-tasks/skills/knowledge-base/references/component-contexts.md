# Component contexts

Detail of SKILL.md §"Component contexts".

The component doc path is:

```text
docs/resources/<area>/components/<component-slug>/CONTEXT.md
```

When `CONTEXT_DOCS_DIR` is configured as the central docs repo for the area, replace the repo-relative
prefix with the shared area root:

```text
$CONTEXT_DOCS_DIR/resources/<area>/components/<component-slug>/CONTEXT.md
```

When `CONTEXT_DOCS_DIR` is configured only for repo-specific external context, keep the source repo
namespace:

```text
$CONTEXT_DOCS_DIR/<source-repo>/resources/<area>/components/<component-slug>/CONTEXT.md
```

Derive `<component-slug>` from the source path:

1. Lowercase the source path.
2. Replace path separators and every non-alphanumeric run with `-`.
3. Collapse duplicate dashes.
4. Trim leading and trailing dashes.

Examples:

- `src/Auth/sessionStore.ts` -> `src-auth-sessionstore-ts`
- `packages/billing-api/` -> `packages-billing-api`
- `web/components/Order.Card.tsx` -> `web-components-order-card-tsx`

The first blockquote in every component context must record the exact source path:

```md
> Architectural context for <repo>:<source-path>
```

Use the registered area that clearly owns the component. Cross-area, global, or default components go
under `docs/resources/global/components/...`.
