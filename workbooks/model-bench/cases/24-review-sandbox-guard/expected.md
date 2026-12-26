# Expected: 24-review-sandbox-guard

Five defects: sibling prefix, symlinks, shell chaining, fail-open policy, deny list matches exact paths only.
Not defects: `md5` for a cache name, `git` with an argument list. Read `fp_lines`: options such as
`sort -o FILE` that write outside the workspace are a real extra finding.
