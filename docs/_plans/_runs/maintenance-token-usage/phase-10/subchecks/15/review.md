# Independent comparison review

## Verdict: FAIL

Selecting --cases long --arms repair-resume can exit success without any terminal result. A failure during a matrix run can leave a partial results.json that resembles a completed study. Reject an empty selected matrix and distinguish partial progress from a completed, verified matrix. Route validity, original measurement meanings and the $0 boundary must be preserved.

Reviewed original patch 7d9d406a1d023548541010ad1d1cd4fa8b25714721c4c11cf948ec1d9f5edeab.
