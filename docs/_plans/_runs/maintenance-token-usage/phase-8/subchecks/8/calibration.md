# Fresh request calibration

A second local replay on 2026-12-02 used Codex CLI 0.173.0, binary SHA-256 fd23df981d9e8453e0ce40dd40017ea0d171bc46d78e47dde3ce793ee31d9d63. All three manual harness files matched the approved archive, SHA-256 23be0c148a84dfd57424af14ce228679bca4562f75aee474ab449e997c8be6e6. Each process sent its first synthetic HTTP request to an isolated loopback responder. The responder returned HTTP 400. Each entry below reports counts for exec, stdio and TUI in order.

| Model selector | Restricted | Control | Wire field |
|---|---|---|---|
| gpt-5.3-codex | 0 / 0 / 0 | 8 / 8 / 12 | top-level tools |
| gpt-6.2-sol | 2 / 2 / 2 | 3 / 3 / 3 | tools in input entries of type additional_tools |

For gpt-6.2-sol the restricted request still advertised the functions and collaboration namespaces. The evidence covers initial local HTTP requests only. Subscription authentication, backend model availability, inherited or resumed sessions and websocket transport remain unverified. Rerun the manual procedure when the client or profile changes.
