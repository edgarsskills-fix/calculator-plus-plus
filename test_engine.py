from decimal import Decimal
from engine import Calc, fmt, parse
U = {"r": "inv", "q": "sqr", "@": "sqrt", "n": "neg"}
def run(keys):
    c = Calc()
    for k in keys:
        if k.isdigit() or k == ".": c.digit(k)
        elif k in "+−×÷": c.operator(k)
        elif k in U: c.unary(U[k])
        else: {"=": c.equals, "%": c.percent, "C": c.clear, "E": c.clear_entry, "<": c.backspace,
               "S": lambda: c.mem("MS"), "R": lambda: c.mem("MR"), "P": lambda: c.mem("M+"), "M": lambda: c.mem("M−")}[k]()
    return c.display.replace("\u00a0", " "), c.expression.replace("\u00a0", " ")
T = [("2+3×4=", "20", "5 × 4 ="), ("0.1+0.2=", "0,3", None), ("5+3===", "14", "11 + 3 ="), ("5+=", "10", "5 + 5 ="),
     ("200+10%=", "220", "200 + 20 ="), ("200×10%=", "20", None), ("50%", "0,5", None), ("9@", "3", "√(9)"),
     ("2@q", "2", "sqr(√(2))"), ("3r×3=", "1", None), ("5÷0=", "Деление на ноль невозможно", "5 ÷ 0 ="),
     ("0÷0=", "Неверный ввод", None), ("5÷0=7", "7", ""), ("9n@", "Неверный ввод", None), ("5÷0=+", "Деление на ноль невозможно", None),
     ("123<<", "1", None), ("12n<<", "0", None), ("5+3E4=", "9", None), ("5+×3=", "15", None), ("5+3=2", "2", ""),
     ("5+3=×2=", "16", "8 × 2 ="), ("1234567.5", "1 234 567,5", None), ("1.50", "1,50", None), ("12345678901234567", "1 234 567 890 123 456", None),
     ("9999999999999999×10=", "9,999999999999999e+16", None), ("1÷3=", "0,3333333333333333", None), ("7S C3+R=".replace(" ", ""), "10", None),
     ("5S2P3", "3", None), ("5S2PCR", "7", None), ("5S2MCR", "3", None), ("6n×2=", "-12", None), ("8+2n=", "6", "8 + -2 ="), ("5+3=n", "-8", "negate(8)"),
     ("5+n", "-5", "5 + negate(5)"), ("0r", "Деление на ноль невозможно", None), ("..5", "0,5", None), ("5=", "5", "5 ="), ("0.0n", "-0,0", None),
     ("10÷4=q", "6,25", "sqr(2,5)"), ("99999q"+"q"*12, "Переполнение", None), ("100−20%=", "80", None), ("4@+5=", "7", "√(4) + 5 =")]
bad = 0
for k, d, e in T:
    r = run(k)
    if r[0] != d or (e is not None and r[1] != e): bad += 1; print("FAIL", k, r, "ожидалось", d, e)
for s, v in [("1 234,56", "1234.56"), ("1,234.56", "1234.56"), ("-5", "-5"), ("abc", None), ("1.234,5", "1234.5"), ("", None), ("nan", None), ("1e5", "1E5")]:
    if parse(s) != (None if v is None else Decimal(v)): bad += 1; print("FAIL parse", s, parse(s))
import random
from fractions import Fraction
random.seed(1)
for _ in range(20000):
    a, b, o = random.randint(-10**6, 10**6), random.randint(1, 10**4), random.choice("+−×÷")
    c = Calc(); c.put(Decimal(a) / 100); c.operator(o); c.put(Decimal(b) / 100); c.equals()
    x, y = Fraction(a, 100), Fraction(b, 100); t = {"+": x + y, "−": x - y, "×": x * y, "÷": x / y}[o]
    if abs(Fraction(c.value) - t) > Fraction(1, 10**25): bad += 1; print("FAIL", a, o, b)
print("ошибок:", bad, "из", len(T) + 8 + 20000)
