# Upload service: rules

- R1. An upload may have at most 5 MiB (5 * 1024 * 1024 bytes); exactly 5 MiB is accepted.
- R2. File names are compared without regard to case: `A.txt` and `a.txt` are the same file for one tenant.
- R3. An upload that repeats an existing name of the same tenant is refused with `Conflict`, unless
  `replace=True`.
- R4. A replaced file keeps its original `created` time.
- R5. A tenant never learns whether another tenant's file exists: both cases raise `NotFound`.
- R6. A share link expires 24 hours after it was created. At exactly 24 hours it is expired.
- R7. A share link stops working when its file is deleted, also when a file with the same name is uploaded later.
- R8. Deleting a file that does not exist raises `NotFound`.
- R9. The quota of a tenant counts the current files only: replacing or deleting a file frees its old size.
- R10. An upload that would exceed the quota is refused and leaves the stored files unchanged.
- R11. Every upload, delete and share is written to the audit log, also when it is refused.
- R12. `listing` returns names in alphabetical order without regard to case, in the spelling of the last upload.
- R13. Link tokens come from a cryptographically secure source.
- R14. `purge` deletes files that were not read for 90 days. A file that was never read counts from its
  upload.
