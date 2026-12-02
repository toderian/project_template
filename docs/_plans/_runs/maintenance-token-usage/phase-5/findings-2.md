# Native reporting repair, round 2

1. Validate the session header before reading the first body byte. Check the trusted identity, checkout, source, lineage and branch on the same open descriptor. A foreign-checkout fixture must observe zero body reads. Retain normal verified telemetry for matching evidence.
