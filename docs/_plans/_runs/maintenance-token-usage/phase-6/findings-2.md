# Local restore repair, round 2

1. Preserve all supported owner holds, including an unqualified parked note on a fixing task. Use a safe source pointer instead of outputting free-form contents.
2. Bound the total work required to render the handoff, including Git input, parsing and file reads. Report a verified historical decision at its recorded revision. Show current validity as unknown unless bounded checks establish it. Keep the required final gate visible and conservatively open when current proof is unavailable. Handle long blank-line inputs in bounded time. Do not walk the whole repository or read arbitrary changed files to reconstruct a verdict.
