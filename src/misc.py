from fractions import Fraction


def gcd_int(a, b) -> int:
    if b > a:
        a, b = b, a
    if a % b == 0:
        return b
    return gcd_int(b, a % b)


def gcd_int_list(val: list[int]) -> int:
    g = val[0]
    for v in val:
        g = gcd_int(v, g)
    return g


def lcm_int(a, b) -> int:
    return a * b // gcd_int(a, b)


def lcm_int_list(val: list[int]) -> int:
    g = val[0]
    for v in val:
        g = lcm_int(v, g)
    return g


def gcd(vals: list[Fraction]) -> Fraction:
    return Fraction(
        numerator=gcd_int_list([v.numerator for v in vals]),
        denominator=lcm_int_list([v.denominator for v in vals]),
    )
