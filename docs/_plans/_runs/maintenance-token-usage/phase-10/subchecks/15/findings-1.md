# Comparison completion repair

Selecting --cases long --arms repair-resume can exit success without any terminal result. A failure during a matrix run can leave a partial results.json that resembles a completed study. Reject an empty selected matrix and distinguish partial progress from a completed, verified matrix. Route validity, original measurement meanings and the $0 boundary must be preserved.
