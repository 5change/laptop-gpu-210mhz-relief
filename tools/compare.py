"""Reproduce an offline sensitivity check. No device access or control output."""

# A, B, reference board power in milliwatts. Only for the documented case.
STEADY = [
    (83725, 76199, 115186),
    (82212, 73616, 114731),
    (79173, 71353, 116140),
    (75829, 68602, 114488),
]
START = [(6458, 75430, 115135), (74541, 71692, 115709)]
K = 3000
Q = 4096


def count(error):
    if not 0 <= error < 100:
        raise ValueError("error must be in [0, 100)")
    # Each possible integer A weight gives an interval of feasible B weights.
    lower = [
        (a * (100 - error), b * (100 - error), 100 * Q * (p - K)) for a, b, p in STEADY + START
    ]
    upper = [
        (a * (100 + error), b * (100 + error), 100 * Q * (115 * p - 95 * K) // 95)
        for a, b, p in STEADY
    ]
    total = 0
    for x in range(1 + min(c // a for a, b, c in upper)):
        lo = max(0, max((c - a * x + b - 1) // b for a, b, c in lower))
        hi = min((c - a * x) // b for a, b, c in upper)
        total += max(0, hi - lo + 1)
    return total


if __name__ == "__main__":
    for e in range(6):
        print(f"±{e}%    {count(e):,}")
