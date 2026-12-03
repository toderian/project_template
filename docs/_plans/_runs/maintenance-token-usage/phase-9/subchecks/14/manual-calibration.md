# Matched local automatic compaction calibration

The Codex 0.173.0 fresh stdio trial used gpt-5.3-codex on an isolated Responses endpoint. Both profiles reported a 258,400-token model window. At the synthetic 4,096 threshold, the native client sent 4,635 bytes initially, 17,211 for compaction and 5,440 on the next request, totaling 27,286 bytes. At 50,000, it sent 4,635 then 17,080 bytes, totaling 21,715. The smaller threshold reduced the next request by 11,640 serialized bytes and increased total serialized traffic by 5,571. Task, worker and ruling pointers each appeared once.

The endpoint supplied synthetic usage and the summary. The result measures serialized local requests. Actual billed tokens, model quality, paid headroom and plan admission remain open. System and seed settings were unchanged. The manual harness and sanitized JSON results match archive SHA-256 5be2f97752f699be5524ebdc283a3199a06a5a7a4f683ca183768f767487c007.
