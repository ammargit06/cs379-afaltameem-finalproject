"""
Final Project, Part C: negative cases for the combined language.

Run: python test_negative_cases.py
Prints NEGATIVE_CASES_VERIFIED and exits 0 only if every invalid input
is rejected with the expected error, by the expected stage. A case that
is silently accepted counts as a FAILURE.

Source-syntax errors go through the real pipeline (tokenize -> parse ->
check_program -> evaluate). USILang has no call or method syntax, so
wrong-arity calls and undefined methods are exercised through the
PA7 / PA8 Python runtime APIs, as the project allows.
"""

import os
import subprocess
import sys

from dispatcher import ClassDecl, MethodNotFoundError, USIObject, build_vtable, dispatch
from frames import ActivationRecord
from lexer import LexError, tokenize
from parameters import Closure, FunctionDecl, bind_parameters, declare
from parser import BinOp, Number, ParseError, Variable, parse
from run_event import USIRuntimeError, run
from symtable import Environment, SemanticError, check_program

HERE = os.path.dirname(os.path.abspath(__file__))


def pipeline(source: str):
    """Full source pipeline, exactly what the CLI runs."""
    return lambda: run(source)


def front_end(source: str):
    """Stop after the PA4 name check (no evaluation)."""
    return lambda: check_program(parse(tokenize(source)))


def wrong_arity_closure():
    add = Closure(FunctionDecl(["a", "b"], BinOp("+", Variable("a", 1), Variable("b", 1), 1)), Environment())
    return add.call([1], Environment())  # add(1): expected 2 arguments


def wrong_arity_bind():
    caller = Environment()
    declare(caller, "x", 1)
    record = ActivationRecord("f", {}, Environment(), "ret", None, None)
    bind_parameters([("a", "value"), ("b", "value")], [Variable("x", 1)], caller, record)  # f(x)


def undefined_method():
    animal = build_vtable(ClassDecl("Animal", {"speak": Closure(FunctionDecl(["self"], Number(1, 1)), Environment())}))
    return dispatch(USIObject(animal, {}), "fly", [], Environment())


# (case, expected error class, message fragment, rejecting stage, action)
CASES = [
    ("invalid token '@'  `let attendees = @;`", LexError, "'@'", "PA2 lexer",
     pipeline("let attendees = @;")),
    ("invalid token '$'  `let x = 3 $ 4;`", LexError, "'$'", "PA2 lexer",
     pipeline("let x = 3 $ 4;")),
    ("malformed: missing operand  `let attendees = 2 + ;`", ParseError, "found SEMI", "PA3 parser",
     pipeline("let attendees = 2 + ;")),
    ("malformed: unclosed paren  `let x = (1 + 2;`", ParseError, "expected RPAREN", "PA3 parser",
     pipeline("let x = (1 + 2;")),
    ("malformed: missing ';'  `let x = 1 let y = 2;`", ParseError, "expected SEMI", "PA3 parser",
     pipeline("let x = 1 let y = 2;")),
    ("undeclared name 'group' (bad_name.txt)", SemanticError, "'group'", "PA4 name check",
     pipeline("let groups = 3;\nlet attendees = 2 + group * 4;")),
    ("use before declaration  `let x = x;`", SemanticError, "'x'", "PA4 name check",
     pipeline("let x = x;")),
    ("assignment to undeclared  `total = 1;`", SemanticError, "'total'", "PA4 name check",
     pipeline("total = 1;")),
    ("duplicate declaration  `let a = 1; let a = 2;`", SemanticError, "Duplicate declaration", "PA4 name check",
     pipeline("let a = 1;\nlet a = 2;")),
    ("wrong-arity call: Closure add(a, b) called with 1 arg", TypeError, "expected 2 argument(s), got 1",
     "PA7 Closure.call", wrong_arity_closure),
    ("wrong-arity call: bind_parameters f(a, b) given 1 arg", TypeError, "expected 2 argument(s), got 1",
     "PA7 bind_parameters", wrong_arity_bind),
    ("undefined method: Animal.fly()", MethodNotFoundError, "'fly'", "PA8 dispatch", undefined_method),
    ("division by zero  `let attendees = 1 / 0;`", USIRuntimeError, "division by zero", "PA7 evaluation",
     pipeline("let attendees = 1 / 0;")),
    # --- malformed extension (const) programs ---
    ("ext: const without name  `const = 8;`", ParseError, "expected IDENT", "PA3 parser",
     pipeline("const = 8;")),
    ("ext: const without '='  `const limit 10;`", ParseError, "expected ASSIGN", "PA3 parser",
     pipeline("const limit 10;")),
    ("ext: const without initializer  `const x = ;`", ParseError, "found SEMI", "PA3 parser",
     pipeline("const x = ;")),
    ("ext: assignment to a const", SemanticError, "Cannot assign to const 'max_groups'", "PA4 name check",
     front_end("const max_groups = 6;\nlet groups = 3;\nmax_groups = groups + 1;")),
    ("ext: duplicate const  `const a = 1; const a = 2;`", SemanticError, "Duplicate declaration", "PA4 name check",
     front_end("const a = 1;\nconst a = 2;")),
]

# CLI: (example file, expected exit status, stage tag that must appear on stderr)
CLI_CASES = [
    ("event.txt", 0, None),
    ("event_five.txt", 0, None),
    ("const_event.txt", 0, None),
    ("bad_token.txt", 1, "[PA2 lexer]"),
    ("bad_syntax.txt", 1, "[PA3 parser]"),
    ("bad_name.txt", 1, "[PA4 name check]"),
    ("zero_divide.txt", 1, "[PA7 evaluation]"),
    ("bad_const_syntax.txt", 1, "[PA3 parser]"),
    ("bad_const_missing_assign.txt", 1, "[PA3 parser]"),
    ("bad_const_assign.txt", 1, "[PA4 name check]"),
]


def check(label: str, condition: bool, failures: list, detail: str = "") -> None:
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}{('  -- ' + detail) if detail else ''}")
    if not condition:
        failures.append(label)


def run_api_cases(failures: list) -> None:
    print("Rejections through the pipeline and runtime APIs")
    print(f"  {'stage':<20} {'expected error':<20} case")
    for label, error_type, fragment, stage, action in CASES:
        try:
            action()
        except error_type as exc:
            ok = fragment in str(exc)
            detail = f"{error_type.__name__}: {exc}" if ok else f"wrong message: {exc}"
        except Exception as exc:  # rejected, but by the wrong stage / error type
            ok, detail = False, f"raised {type(exc).__name__} instead: {exc}"
        else:
            ok, detail = False, "NOT rejected -- program was accepted"
        check(f"{stage:<20} {error_type.__name__:<20} {label}", ok, failures, detail)


def run_cli_cases(failures: list) -> None:
    print("\nCLI exit status: python run_event.py examples/<file>")
    for name, expected_status, tag in CLI_CASES:
        proc = subprocess.run(
            [sys.executable, "run_event.py", f"examples/{name}"],
            capture_output=True, text=True, cwd=HERE,
        )
        ok = proc.returncode == expected_status and (tag is None or tag in proc.stderr)
        shown = (proc.stdout or proc.stderr).strip().splitlines()[-1] if (proc.stdout or proc.stderr).strip() else ""
        check(f"{name:<30} exit {proc.returncode} (expected {expected_status})", ok, failures, shown)


def main() -> int:
    failures: list = []
    run_api_cases(failures)
    run_cli_cases(failures)
    if failures:
        print(f"\n{len(failures)} check(s) FAILED.")
        return 1
    print("\nNEGATIVE_CASES_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
