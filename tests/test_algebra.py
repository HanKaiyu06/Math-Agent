from fractions import Fraction as F
from math import comb
from unittest import TestCase

from qtrail.algebra import at, check, parse, point
from qtrail.guard import Fault, bounded, pack, unpack


class Algebra(TestCase):
    def test_fraction_no_rounding(self):
        self.assertEqual(parse("1/10+2/10-3/10"), (F(0),))
        self.assertEqual(parse("(1/3+1/7)/(2/9)"), (F(15, 7),))
        self.assertEqual(at(parse("x^2/3 + 2*x"), F(-1, 2)), "-11/12")

    def test_precedence_and_simplification(self):
        self.assertEqual(parse("-x^2 + (-x)^2 + +1"), (F(1),))
        self.assertEqual(parse("x/2/3"), (0, F(1, 6)))
        self.assertEqual(parse("(x+1)*(x-1)"), (-1, 0, 1))
        self.assertEqual(parse("x/(x-x+2)"), (0, F(1, 2)))

    def test_binomial_coefficients_and_horner(self):
        for n in range(17):
            for k in (-3, 0, 2):
                poly = parse(f"(x+({k}))^{n}")
                self.assertEqual(poly, tuple(F(comb(n, j)*k**(n-j)) for j in range(n+1)))
                for x in (F(1, 3), F(-2), F(0), F(-11, 7)):
                    self.assertEqual(at(poly, x), str((x+k)**n))

    def test_identity_and_mismatch(self):
        a = check("identity", "(x+1)^2", "x^2+2*x+1", [])
        self.assertEqual(a["evidence"], "coefficient_match")
        self.assertEqual(a["left_minus_right"], ["0"])
        b = check("identity", "(x+1)^2", "x^2+1", [])
        self.assertEqual(b["evidence"], "coefficient_mismatch")
        self.assertEqual(b["left_minus_right"], ["0", "2"])

    def test_first_counterexample_exact(self):
        result = check("samples", "x^2", "x", ["0", "1", "1/2", "-3"])
        self.assertEqual(result["first_difference"], {"x": "1/2", "left": "1/4", "right": "1/2"})
        self.assertEqual(len(result["rows"]), 4)
        self.assertEqual(result["evidence"], "counterexample")

    def test_finite_check_never_promotes(self):
        for right in ("x", "x^2"):
            result = check("samples", "x^2", right, ["0", "1"])
            self.assertEqual(result["evidence"], "finite_match")
            self.assertIsNone(result["first_difference"])
            self.assertNotIn("left_minus_right", result)

    def test_bad_language(self):
        for text in ("", " ", "1+2*", "y", "2x", "x(2)", "x^2^2", "1 2", "0^0",
                     "x**2", "4//2", "x^-1", "x^x", "(1", "2)", "x/x", "1/(x-x)",
                     "0.1", "１２", "1e5", "x=1", "x\n", "f(x)", "x.__class__",
                     "x;print(1)", "open('a')", "[]", True, 1, {}, None):
            with self.subTest(text=text), self.assertRaises(Fault):
                parse(text)

    def test_resource_bounds(self):
        for text in ("1234567890", "1"*193, "("*13+"x"+")"*13, "x+"*48+"1",
                     "x^17", "(x^9)^2", "(999999999)^16", "1/999999999^15"):
            with self.subTest(text=text), self.assertRaises(Fault):
                parse(text)
        self.assertEqual(len(parse("("*12+"x^16"+")"*12)), 17)
        with self.assertRaises(Fault):
            check("samples", "x^16", "0", ["999999999"])

    def test_points_and_tool_whitelist(self):
        for text in ("2/0", "x", " 1", "3/-1", "1.0", "1234567890", 1, None):
            with self.assertRaises(Fault):
                point(text)
        for name, points in (("samples", ["1", "2/2"]), ("samples", []),
                             ("samples", ["1"]*13), ("identity", ["2"]),
                             ("unknown", []), ("identity", {}), (None, [])):
            with self.assertRaises(Fault):
                check(name, "x", "1", points)
        self.assertEqual(point("-3/6"), F(-1, 2))

    def test_bounded_json(self):
        for raw in (b'{"k":1,"k":2}', b'[[[', b'['*17+b']'*17, b'{"a":NaN}',
                    b'9'*21, b'\xff', b" "*101):
            with self.assertRaises(Fault):
                unpack(raw, 100)
        obj = {"text": '"'+"["*80}
        self.assertEqual(unpack(pack(obj), 100), obj)
        with self.assertRaises(Fault):
            bounded("汉"*10, 29)
        with self.assertRaises(Fault):
            pack({"name": "abcd"}, 5)
