"""
streamlit_calculator.py

A simple, safe calculator Streamlit app (single-file) you can put on GitHub and deploy to:
https://share.streamlit.io/<your-username>/<your-repo>/main/streamlit_calculator.py

Instructions (keep as comments here so file is self-contained):
1. Create a new public repo on GitHub and add this file at the repository root.
2. Go to https://share.streamlit.io, sign in with GitHub and deploy the repo.
3. The app path above assumes branch `main` and filename `streamlit_calculator.py`.

Features:
- Safe expression evaluation (no raw eval) using AST.
- Basic arithmetic, power, modulus, parentheses.
- Selected math functions (sin, cos, tan, log, sqrt, etc.).
- Button-based input + free text entry.
- Calculation history stored in session state; exportable as text.
"""

import ast
import math
import operator as op
from typing import Any

import streamlit as st

# -------- Safe evaluator using AST --------
# Allowed operators map
_ALLOWED_OPERATORS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Pow: op.pow,
    ast.Mod: op.mod,
    ast.USub: op.neg,
    ast.UAdd: op.pos,
    ast.FloorDiv: op.floordiv,
}

# Allowed names: safe math functions and constants
_ALLOWED_NAMES = {
    name: getattr(math, name)
    for name in (
        "sin",
        "cos",
        "tan",
        "asin",
        "acos",
        "atan",
        "atan2",
        "sinh",
        "cosh",
        "tanh",
        "asinh",
        "acosh",
        "atanh",
        "log",     # natural log; log(x, base) supported via two-arg call
        "log10",
        "log2",
        "sqrt",
        "exp",
        "pow",
        "fabs",
        "floor",
        "ceil",
        "factorial",
        "gamma",
        "lgamma",
    )
}
# Add constants
_ALLOWED_NAMES.update({"pi": math.pi, "e": math.e})

class SafeEvalError(Exception):
    pass

def _eval_node(node: ast.AST) -> Any:
    """Recursively evaluate an AST node in a safe subset."""
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    # Numbers
    if isinstance(node, ast.Constant):  # python 3.8+: Constant used for numbers
        if isinstance(node.value, (int, float)):
            return node.value
        raise SafeEvalError(f"Unsupported constant type: {type(node.value).__name__}")

    if isinstance(node, ast.Num):  # for older ast variants
        return node.n

    # Binary ops: + - * / ** %
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        op_type = type(node.op)
        if op_type in _ALLOWED_OPERATORS:
            return _ALLOWED_OPERATORS[op_type](left, right)
        raise SafeEvalError(f"Unsupported binary operator: {op_type.__name__}")

    # Unary ops: +x, -x
    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand)
        op_type = type(node.op)
        if op_type in _ALLOWED_OPERATORS:
            return _ALLOWED_OPERATORS[op_type](operand)
        raise SafeEvalError(f"Unsupported unary operator: {op_type.__name__}")

    # Parentheses handled by AST structure (no separate node)

    # Function calls (only allowed math functions)
    if isinstance(node, ast.Call):
        # Only allow direct name calls (no attribute access)
        if isinstance(node.func, ast.Name):
            func_name = node.func.id
            if func_name not in _ALLOWED_NAMES:
                raise SafeEvalError(f"Function `{func_name}` is not allowed.")
            func = _ALLOWED_NAMES[func_name]
            args = [_eval_node(arg) for arg in node.args]
            # disallow keyword args
            if node.keywords:
                raise SafeEvalError("Keyword arguments are not supported.")
            try:
                return func(*args)
            except Exception as e:
                raise SafeEvalError(f"Error when calling {func_name}: {e}")
        raise SafeEvalError("Only direct function calls are allowed (no attributes).")

    # Name nodes: pi, e
    if isinstance(node, ast.Name):
        if node.id in _ALLOWED_NAMES:
            return _ALLOWED_NAMES[node.id]
        raise SafeEvalError(f"Name `{node.id}` is not allowed.")

    raise SafeEvalError(f"Unsupported expression: {ast.dump(node)}")

def safe_eval(expr: str) -> float:
    """
    Evaluate a math expression safely.
    Allowed: numbers, + - * / ** % parentheses, selected math.* functions and constants.
    Examples:
      - 2 + 3 * (4 - 1)
      - sqrt(16) + sin(pi/2)
      - log(8,2)  # if you pass two args to log it works (math.log)
    """
    try:
        parsed = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise SafeEvalError(f"Syntax error: {e}")

    # Walk to ensure no disallowed nodes like Import, Exec, Lambda, Attribute, Subscript
    for node in ast.walk(parsed):
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Lambda, ast.Global, ast.Nonlocal, ast.With)):
            raise SafeEvalError(f"Disallowed expression element: {type(node).__name__}")
        # Disallow attribute access (e.g., __import__, os.system)
        if isinstance(node, ast.Attribute):
            raise SafeEvalError("Attribute access is not allowed.")
        # Disallow comprehensions, generators
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            raise SafeEvalError("Comprehensions/generators are not allowed.")
    result = _eval_node(parsed)
    if isinstance(result, (int, float)):
        return result
    else:
        raise SafeEvalError("Result is not a number.")

# -------- Streamlit UI --------

st.set_page_config(page_title="Simple Calculator", page_icon="🧮", layout="centered")

st.title("🧮 Simple Calculator")
st.caption("Button input + expression entry. Safe evaluation (no `eval`).")

if "history" not in st.session_state:
    st.session_state.history = []  # list of (expr, result or error)

# Sidebar: quick help and functions
with st.sidebar:
    st.header("Help & functions")
    st.write(
        """
- Enter expressions in the textbox (e.g. `2 + 3 * (4 - 1)`).
- Use math functions like `sqrt(16)`, `sin(pi/2)`, `log(8,2)`.
- Allowed: `+ - * / % **` and parentheses.
- History is saved during the session and can be exported.
"""
    )
    if st.button("Clear history"):
        st.session_state.history.clear()
        st.success("History cleared.")

# Main input area
expr_input = st.text_input("Expression", value="", placeholder="e.g. 12/4 + sqrt(16) or 2**8")
cols = st.columns([1, 1, 1, 1])

# Quick insert buttons (appends to text input when clicked)
def append_to_input(s: str):
    current = st.session_state.get("_expr_buffer", expr_input)
    st.session_state._expr_buffer = current + s

# Keep a buffer in session_state to allow button appends to show immediately
if "_expr_buffer" not in st.session_state:
    st.session_state._expr_buffer = expr_input

# Show the editable text input bound to session buffer
st.session_state._expr_buffer = st.text_input("Edit expression (or use buttons)", value=st.session_state._expr_buffer, key="expr_box")

b1, b2, b3, b4 = st.columns(4)
if b1.button("7"):
    append_to_input("7")
if b2.button("8"):
    append_to_input("8")
if b3.button("9"):
    append_to_input("9")
if b4.button("/"):
    append_to_input("/")

c1, c2, c3, c4 = st.columns(4)
if c1.button("4"):
    append_to_input("4")
if c2.button("5"):
    append_to_input("5")
if c3.button("6"):
    append_to_input("6")
if c4.button("*"):
    append_to_input("*")

d1, d2, d3, d4 = st.columns(4)
if d1.button("1"):
    append_to_input("1")
if d2.button("2"):
    append_to_input("2")
if d3.button("3"):
    append_to_input("3")
if d4.button("-"):
    append_to_input("-")

e1, e2, e3, e4 = st.columns(4)
if e1.button("0"):
    append_to_input("0")
if e2.button("."):
    append_to_input(".")
if e3.button("("):
    append_to_input("(")
if e4.button(")"):
    append_to_input(")")

f1, f2, f3 = st.columns([1, 1, 2])
if f1.button("**"):
    append_to_input("**")
if f2.button("%"):
    append_to_input("%")
if f3.button("+"):
    append_to_input("+")

# Insert common functions
g1, g2, g3 = st.columns(3)
if g1.button("sqrt("):
    append_to_input("sqrt(")
if g2.button("sin("):
    append_to_input("sin(")
if g3.button("log("):
    append_to_input("log(")

st.markdown("---")

# Evaluate button
evaluate = st.button("Calculate")

expr_to_eval = st.session_state._expr_buffer.strip()

# Provide examples for users (collapsible)
with st.expander("Examples", expanded=False):
    st.write(
        """
- `2 + 3 * (4 - 1)`
- `sqrt(16) + sin(pi / 2)`
- `log(8, 2)`  (log base 2 of 8)
- `2**10`
- `factorial(5)`  (use integers)
"""
    )

result_display = None
error_msg = None

if evaluate:
    if not expr_to_eval:
        error_msg = "Please enter an expression."
    else:
        try:
            val = safe_eval(expr_to_eval)
            # Format: if integer-like, show int
            if isinstance(val, float) and val.is_integer():
                val_out = int(val)
            else:
                # limit float display length
                val_out = float(val)
            result_display = val_out
            st.session_state.history.insert(0, (expr_to_eval, str(val_out)))
        except SafeEvalError as e:
            error_msg = f"Error: {e}"
            st.session_state.history.insert(0, (expr_to_eval, f"Error: {e}"))
        except Exception as e:
            error_msg = f"Unexpected error: {e}"
            st.session_state.history.insert(0, (expr_to_eval, f"Error: {e}"))

# Show result or error
if result_display is not None:
    st.success(f"Result: {result_display}")
elif error_msg:
    st.error(error_msg)
else:
    st.info("Enter an expression and press Calculate ▶")

st.markdown("---")

# History panel
st.subheader("Session history")
if st.session_state.history:
    # show up to 50 entries
    max_show = 50
    for i, (expr, out) in enumerate(st.session_state.history[:max_show]):
        st.write(f"**{expr}**  →  `{out}`")
    # Export history
    history_text = "\n".join(f"{expr} => {out}" for expr, out in st.session_state.history)
    st.download_button("Download history", data=history_text, file_name="calculator_history.txt")
else:
    st.write("No history yet. Results appear here after you Calculate.")

st.markdown("---")

# Footer with quick notes
st.caption(
    "Note: This app uses a restricted AST-based evaluator to avoid running arbitrary code. "
    "If you need more functions, open the file and add allowed functions/constants to _ALLOWED_NAMES."
)

# Keep session buffer visible (so user sees appended text)
# (No extra UI required)
