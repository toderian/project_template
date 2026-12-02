# Native attribution repair, round 1

1. Reconcile one identified response across scripted and native claims. The 83-input root fixture must count once. Preserve uncertainty when two child sessions make incompatible claims to the same response, even if each record names its own thread.
2. Reject a child claim contradicted by typed delivery in a sibling. Keep validated structural identifiers or one-way digests in receipts; a free-form call_id may reveal contents.
3. Isolate malformed receipt JSON. Keep verified sibling results and report the gap explicitly.
