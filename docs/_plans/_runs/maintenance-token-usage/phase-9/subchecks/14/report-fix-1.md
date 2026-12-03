# Context budget parsing repair

## Status: DONE

The worker reported 42 CLI cases and 10 parser cases passing. The 4,500-digit malformed setting reached the documented fallback of 150,000 after a read limited to 129 bytes. Explicit valid values, zero and disabled settings retained their behavior. Full patch SHA-256 90d01515398dae4be4d69f30bf9c6238adea8f1c1d5488a7b164c2fba2d7bda2. Repair delta b501cebeb0ec7f7a2c8f96edf929aa5a29c31bd9f79fa0503d73a3ccccd34d8c.
