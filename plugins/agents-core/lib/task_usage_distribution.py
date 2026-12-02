"""Observed request input distribution for one provider and role."""


def request_input_distribution(provider, role, inputs):
    """Use nearest-rank percentiles. Inputs are deduplicated, uniquely owned response measurements."""
    measurements = list(inputs)
    samples = sorted(value for value in measurements if type(value) is int and value >= 0)
    count = len(samples)
    p50 = p95 = "unknown"
    if samples:
        # ceil(n * p / 100) - 1 is the zero-based index of the nearest rank.
        p50 = samples[(50 * count - 1) // 100]
        p95 = samples[(95 * count - 1) // 100]
    return (f"Observed request input tokens ({provider}, {role}): p50 {p50}, p95 {p95} "
            f"(nearest rank; {count}/{len(measurements)} identified responses with measured input).")
