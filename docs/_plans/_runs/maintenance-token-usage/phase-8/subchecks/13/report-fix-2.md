# Historical typed receipt verification

## Status: DONE

The observer matches the exact ordered check list against the task's provider profile and phase files at the pinned base, reviewed tree and phase commit. It uses the producer's path rules and content validator on the exact bytes of each reviewed Git blob. Verification reads at most 128 declared files, 256 KiB per blob and 1 MiB of reviewed content in total. Missing evidence and over-limit inputs yield unknown.

The initial regression failed in five cases. The final regression covers eight synthetic receipt variants, including independent path, content, historical declaration and size failures. All 42 focused tests passed across maintenance checks, provider profiles and task briefs, using offline fixtures. The three-file fix-2.patch passed reverse-apply and whitespace checks. Its SHA-256 is 56337c5f592b8450ce8f067b159f2156295bd53b7619c7cdda418690f648648b.
