"""Логика калькулятора: действия выполняются сразу, по порядку нажатий."""
from decimal import Context, Decimal, DecimalException, DivisionByZero, InvalidOperation, Overflow, localcontext

CTX = Context(prec=40, Emax=9999, Emin=-9999, traps=[DivisionByZero, InvalidOperation, Overflow])
DIGITS = 16
GROUP = "\u00a0"


def fmt(x):
    """Число для экрана: 16 значащих цифр, пробелы между разрядами, запятая."""
    with localcontext(Context(prec=DIGITS, Emax=99999, Emin=-99999)):
        x = +x
    if x == 0:
        return "0"
    e = x.adjusted()
    if e >= DIGITS or e < -10:
        m = format(x.scaleb(-e, Context(prec=DIGITS)), "f")
        m = m.rstrip("0").rstrip(".") if "." in m else m
        return f"{m.replace('.', ',')}e{e:+d}"
    s = format(x, "f")
    return group(s.rstrip("0").rstrip(".") if "." in s else s)


def group(s):
    sign, s = ("-", s[1:]) if s.startswith("-") else ("", s)
    whole, dot, frac = s.partition(".")
    return sign + f"{int(whole or 0):,}".replace(",", GROUP) + ("," if dot else "") + frac


class Calc:
    def __init__(self):
        self.memory = []
        self.history = []  # (выражение, Decimal), новые в начале
        self.clear()

    def clear(self):
        self.acc = self.op = self.label = self.error = self.last = None
        self.lhs = self.done = ""
        self.entry, self.value, self.fresh = "0", Decimal(0), False

    @property
    def current(self):
        return self.value if self.entry is None else Decimal(self.entry)

    @property
    def display(self):
        if self.error:
            return self.error
        return fmt(self.value) if self.entry is None else group(self.entry)

    @property
    def expression(self):
        if self.done:
            return self.done
        if self.op:
            return f"{self.lhs} {self.op} {self.label or ''}".rstrip()
        return self.label or ""

    def _operand(self):
        return self.label or fmt(self.current)

    def _begin(self):
        """Начало нового ввода после ошибки или готового ответа."""
        if self.error or self.done:
            self.clear()

    def _guard(self, fn):
        try:
            return fn()
        except DivisionByZero:
            self.error = "Деление на ноль невозможно"
        except Overflow:
            self.error = "Переполнение"
        except (InvalidOperation, DecimalException):
            self.error = "Неверный ввод"
        return None

    def _apply(self, a, op, b):
        def run():
            if op == "÷" and b == 0:
                raise (InvalidOperation if a == 0 else DivisionByZero)
            return {"+": CTX.add, "−": CTX.subtract, "×": CTX.multiply, "÷": CTX.divide}[op](a, b)
        return self._guard(run)

    def digit(self, d):
        self._begin()
        if self.entry is None or not self.fresh:
            self.entry = "0"
        self.label, self.fresh = None, True
        if d == ".":
            if "." not in self.entry:
                self.entry += "."
        elif self.entry in ("0", "-0"):
            self.entry = self.entry[:-1] + d
        elif sum(c.isdigit() for c in self.entry) < DIGITS:
            self.entry += d

    def _set(self, value, label=None):
        self.value, self.entry, self.label = value, None, label

    def operator(self, op):
        if self.error:
            return
        if self.op and not self.fresh:
            self.op = op
            return
        lhs = self._operand()
        x = self.current
        if self.op:
            x = self._compute(self.acc, self.op, x, lhs)
            if x is None:
                return
            lhs = fmt(x)
        self.done, self.last = "", None
        self.acc, self.op, self.lhs, self.fresh = x, op, lhs, False
        self._set(x)

    def _compute(self, a, op, b, rhs):
        r = self._apply(a, op, b)
        text = f"{self.lhs} {op} {rhs} ="
        if r is None:
            self.done = text
        else:
            self.history.insert(0, (text, r))
            del self.history[200:]
        return r

    def equals(self):
        if self.error:
            self.clear()
            return
        rhs = self._operand()
        x = self.current
        if self.op:
            op, b = self.op, x
            r = self._compute(self.acc, op, b, rhs)
        elif self.last:
            (op, b), self.lhs = self.last, rhs
            rhs = fmt(b)
            r = self._compute(x, op, b, rhs)
        else:
            self.done, self.fresh = f"{rhs} =", False
            self._set(x)
            return
        if r is None:
            return
        self.done = f"{self.lhs} {op} {rhs} ="
        self.last, self.op, self.acc, self.fresh = (op, b), None, None, False
        self._set(r)

    def unary(self, kind):
        if self.error:
            return
        x, text = self.current, self._operand()
        if kind == "neg" and self.entry is not None and (self.fresh or not self.op) and not self.done:
            if x != 0 or self.entry not in ("0", "-0"):
                self.entry = self.entry[1:] if self.entry.startswith("-") else "-" + self.entry
                self.fresh = True
            return

        def run():
            if kind == "neg":
                return -x
            if kind == "sqr":
                return CTX.multiply(x, x)
            if kind == "sqrt":
                return CTX.sqrt(x)
            if x == 0:
                raise DivisionByZero
            return CTX.divide(Decimal(1), x)
        r = self._guard(run)
        label = {"neg": "negate({})", "sqr": "sqr({})", "sqrt": "√({})", "inv": "1/({})"}[kind].format(text)
        self.done, self.last, self.fresh = "", None, True
        if r is None:
            self.label = label
        else:
            self._set(r, label)

    def percent(self):
        if self.error:
            return
        x = self.current
        r = self._guard(lambda: CTX.divide(CTX.multiply(self.acc, x) if self.op in ("+", "−") else x, Decimal(100)))
        if r is not None:
            self.done, self.last, self.fresh = "", None, True
            self._set(r, fmt(r))

    def clear_entry(self):
        if self.error or self.done:
            self.clear()
        else:
            self.entry, self.label, self.fresh = "0", None, True

    def backspace(self):
        if self.error:
            self.clear()
        elif self.done:
            self.done = ""
        elif self.entry is not None and self.fresh:
            self.entry = self.entry[:-1]
            if self.entry in ("", "-", "-0"):
                self.entry = "0"

    def put(self, value):
        """Подставить готовое число: из памяти, журнала или буфера обмена."""
        self._begin()
        self._set(value)
        self.fresh = True

    def mem(self, kind):
        if kind == "MC":
            self.memory.clear()
        elif kind == "MR":
            if self.memory:
                self.put(self.memory[0])
        elif not self.error:
            x = self.current
            if kind == "MS" or not self.memory:
                self.memory.insert(0, -x if kind == "M−" else x)
            else:
                r = self._guard(lambda: (CTX.add if kind == "M+" else CTX.subtract)(self.memory[0], x))
                if r is not None:
                    self.memory[0] = r
            self.fresh = self.fresh and self.entry is None  # следующая цифра начнёт новое число


def parse(text):
    """Число из буфера обмена: понимает 1 234,56 и 1,234.56."""
    s = "".join(text.split()).replace("\u00a0", "").replace("\u202f", "").replace("−", "-")
    if "," in s and "." in s:
        drop = "," if s.rfind(".") > s.rfind(",") else "."
        s = s.replace(drop, "")
    s = s.replace(",", ".")
    try:
        x = Decimal(s)
    except DecimalException:
        return None
    return x if x.is_finite() and abs(x.adjusted()) < 9000 else None
