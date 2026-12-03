# Fresh Codex request inventory

On 2026-12-02, Codex CLI 0.173.0 serialized these tool counts for the first request of a fresh thread. Each row used the same custom HTTP Responses provider and model selector across all three entry points. Counts include each top-level tool or namespace once.

| Model | Profile | Exec | Stdio app-server | Stock TUI | Wire field |
|---|---|---:|---:|---:|---|
| `gpt-5.3-codex` | control | 8 | 8 | 12 | top-level `tools` |
| `gpt-5.3-codex` | restricted | 0 | 0 | 0 | top-level `tools` |
| `gpt-6.2-sol` | control | 3 | 3 | 3 | `input[type=additional_tools].tools` |
| `gpt-6.2-sol` | restricted | 2 | 2 | 2 | `input[type=additional_tools].tools` |

On `gpt-5.3-codex`, all three restricted requests contained explicit `tools: []`. Leaving the built-in TUI MCP server enabled restored the three MCP resource tools and the `mcp__codex_tui` namespace. The `gpt-6.2-sol` restricted requests advertised `functions` and `collaboration`, including `functions.exec` and `collaboration.spawn_agent`. Its controls also advertised `clock`.

## Replay

Run from this directory on a Linux x86_64 Debian-family host with Python 3, GNU timeout and the npm distribution of Codex 0.173.0 with bundled bubblewrap. For a different installation location, set `CODEX_TEST_PACKAGE` to the vendor directory containing `bin/codex` and `codex-resources/bwrap`. The process exits on missing isolation.

```bash
./run.sh exec restricted gpt-5.3-codex
./run.sh stdio restricted gpt-5.3-codex
./run.sh tui restricted gpt-5.3-codex
./run.sh tui with-tui-mcp gpt-5.3-codex
./run.sh tui control gpt-5.3-codex
./run.sh exec restricted gpt-6.2-sol
```

The restricted and with-tui-mcp probes exit 0 for one recognized request with an empty inventory and 1 for advertised tools. Controls require a nonempty inventory. Missing captures and unknown shapes fail. The responder reads one synthetic request in memory and replies HTTP 400. It never forwards traffic or runs inference. Its output contains only selected model, entry point, profile, tool field, names and count.

The launcher creates fresh network, mount and PID namespaces. The network has only loopback and no routes to outside interfaces. Blank tmpfs mounts supply the fake home, Codex config directory and workspace. The launcher passes a fixed synthetic key in a cleared environment. Only required system runtimes, the installed Codex binary and the probe script are mounted read-only.

`FEATURES_OFF` and `write_profile` in `probe.py` specify the entire tested profile. They disable code mode, unified execution, multi-agent features, optional tools and the private TUI MCP server. The control preserves read-only sandbox, approval policy, disabled web search, empty filesystem context and provider settings. Stdio starts an ephemeral thread with empty environments, workspace roots, selected capability roots and dynamic tools. No request specifies a collaboration preset or turn-level model override. Exec uses `--ephemeral`. TUI runs under a real pseudoterminal with `--no-daemon`.

The fixture exercises requests addressed to a custom provider with `wire_api="responses"` and `supports_websockets=false`. It establishes serialized inventory for those model selectors, prompts and fresh local contexts. Subscription authentication, backend model availability, server-side changes, websocket transport and resumed or inherited sessions remain unverified. A model identifier alone cannot establish equivalence to a production subscription session.
