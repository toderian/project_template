# Native automatic compaction on a synthetic translation

Codex CLI 0.173.0 automatically compacted a fresh app-server thread before accepting its second user message when its temporary auto-compaction threshold was 4,096 tokens. With the threshold raised to 50,000, it carried the first response directly into the next request. The client reported a 258,400-token effective model context window in both runs. The test leaves the configured model window and session caps at their defaults.

| Temporary threshold | Initial request bytes | Compaction request bytes | Next request bytes | Total request bytes |
|---|---:|---:|---:|---:|
| 4,096 | 4,635 | 17,211 | 5,440 | 27,286 |
| 50,000 | 4,635 | — | 17,080 | 21,715 |

Wire byte counts measure HTTP request bodies. The extra compaction request cost 17,211 bytes. It reduced the next request by 11,640 bytes. Over these two turns, the low-threshold run sent 5,571 more request bytes overall.

The mock provider supplied deterministic SSE output and reported synthetic usage. Its first response reported 5,800 input plus 2,000 output tokens. After the native compaction request it reported 2,000 plus 100. The client then emitted a usage update with a last-turn total of 800 and a cumulative total of 9,900. The next response reported 400 plus 32 in both cases. These counters measure the fixture's behavior. No billable inference occurred.

The initial assistant response contained a bulk translation note and three artificial identifiers for the pending task, worker and ruling. The fixture summary retained those identifiers. The probe checked that each appeared exactly once in the actual compaction request and once in the next request. That next request also contained the summary and the second user message exactly once each. The bulk note was gone. The high-threshold control retained the bulk note and had no summary marker. Both options advertised zero tools.

## Replay

Run from this directory on a Linux x86_64 Debian-family host with Python 3, GNU timeout and the npm distribution of Codex 0.173.0. The installed package must include the vendored bubblewrap binary. Set `CODEX_TEST_PACKAGE` if the installation layout differs.

```bash
./run.sh low
./run.sh high
```

The launcher runs the real app-server and a response stub inside a disposable loopback-only network namespace with no external routes. The home and workspace start empty. The private config uses `model="gpt-5.3-codex"`, a custom HTTP Responses provider and a fixed synthetic key. Two ordinary `turn/start` calls supply the only user messages. With `model_auto_compact_token_limit_scope="total"`, the two configs differ only in `model_auto_compact_token_limit`. The higher threshold is a control for this transcript.

A successful replay checks both the `contextCompaction` item lifecycle and the actual model-visible requests. It emits only byte counts, marker counts, tool counts, input item types, synthetic usage and event types. `low.json` and `high.json` contain the recorded evidence. `compact_input_json_bytes` is the byte size of the input array after compact JSON serialization. Event rows for token usage contain last total, cumulative total and reported model window.

The replay covers the fresh synthetic HTTP thread and client-side compaction path. Real model-generated summary quality, subscription traffic, Responses Lite behavior, pricing and savings on production sessions remain unmeasured.
