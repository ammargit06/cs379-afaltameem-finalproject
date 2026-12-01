"""
Final Project, Part B: tests for the `const` declaration extension.

Run: python test_extended_parser.py
Prints EXTENSION_VERIFIED and exits 0 only if every check passes.

  * positive parser tests  -- valid `const` programs build the right AST shape
  * negative parser tests  -- malformed `const` syntax raises ParseError
  * evaluation tests       -- valid programs run end to end through run_event.run
  * name-check tests       -- const-specific semantic rules enforced by PA4
"""

import os
import sys

from lexer import tokenize
from parser import Assignment, BinOp, ConstDeclaration, Declaration, Number, ParseError, Program, Variable, parse
from parameters import Cell
from run_event import run
from symtable import SemanticError, check_program

HERE = os.path.dirname(os.path.abspath(__file__))


def check(label: str, condition: bool, failures: list) -> None:
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}")
    if not condition:
        failures.append(label)


def parses_to(source: str):
    return parse(tokenize(source))


def rejects(source: str, error_type) -> bool:
    """True only if the expected error is raised -- a silent success FAILS."""
    try:
        parse(tokenize(source)) if error_type is ParseError else check_program(parses_to(source))
    except error_type:
        return True
    return False


def lexer_tests(failures: list) -> None:
    print("Lexer (PA2) -- keyword recognition")
    toks = tokenize("const constant = 1;")
    check("'const' lexes as the CONST keyword", toks[0].type == "CONST" and toks[0].lexeme == "const", failures)
    check("'constant' stays one IDENT (maximal munch, keyword not split out)",
          toks[1].type == "IDENT" and toks[1].lexeme == "constant", failures)


def positive_parser_tests(failures: list) -> None:
    print("Parser (PA3) -- positive AST-shape tests")

    tree = parses_to("const x = 5;")
    check("P1: `const x = 5;` -> Program([ConstDeclaration('x', Number(5))])",
          tree == Program([ConstDeclaration("x", Number(5, 1), 1)]), failures)

    tree = parses_to("const area = (2 + 3) * 4;")
    expected = ConstDeclaration(
        "area", BinOp("*", BinOp("+", Number(2, 1), Number(3, 1), 1), Number(4, 1), 1), 1
    )
    check("P2: const initializer keeps precedence: (2 + 3) * 4 -> BinOp('*', BinOp('+'), 4)",
          tree.statements == [expected], failures)

    tree = parses_to("let a = 1;\nconst b = a + 2 * 3;\na = b;")
    kinds = [type(s) for s in tree.statements]
    check("P3: mixed program keeps statement order Declaration, ConstDeclaration, Assignment",
          kinds == [Declaration, ConstDeclaration, Assignment], failures)
    const_stmt = tree.statements[1]
    check("P3: the const records its own line (2) and a '+' root with '*' nested on the right",
          const_stmt.line == 2 and const_stmt.expr.op == "+" and const_stmt.expr.right.op == "*"
          and const_stmt.expr.left == Variable("a", 2), failures)

    tree = parses_to("# header comment\nconst  limit=10 ;  # trailing\n")
    check("P4: whitespace and comments around a const are ignored",
          tree.statements == [ConstDeclaration("limit", Number(10, 2), 2)], failures)


def negative_parser_tests(failures: list) -> None:
    print("Parser (PA3) -- negative tests (malformed const syntax must raise ParseError)")
    cases = [
        ("N1: missing name        `const = 8;`", "const = 8;"),
        ("N2: missing '='         `const limit 10;`", "const limit 10;"),
        ("N3: missing initializer `const x = ;`", "const x = ;"),
        ("N4: missing ';'         `const x = 5`", "const x = 5"),
        ("N5: number as name      `const 5 = 5;`", "const 5 = 5;"),
        ("N6: keyword as name     `const let = 1;`", "const let = 1;"),
    ]
    for label, source in cases:
        check(label, rejects(source, ParseError), failures)


def evaluation_tests(failures: list) -> None:
    print("Evaluation (PA4 check -> PA7 Cells) -- valid const programs run end to end")
    with open(os.path.join(HERE, "examples", "const_event.txt"), encoding="utf-8") as fh:
        env = run(fh.read())
    check("E1: examples/const_event.txt -> capacity = 30", env.resolve("capacity").value == 30, failures)
    check("E1: the const itself evaluates to 8 and is stored in a PA7 Cell",
          isinstance(env.resolve("seats_per_table"), Cell) and env.resolve("seats_per_table").value == 8, failures)

    env = run("const base = 2;\nlet total = base * 10;\ntotal = total + base;")
    check("E2: `const base = 2; let total = base * 10; total = total + base;` -> total = 22",
          env.resolve("total").value == 22, failures)

    env = run("const k = 7;")
    check("E3: a lone const program binds k = 7", env.bindings().keys() == {"k"} and env.resolve("k").value == 7,
          failures)


def name_check_tests(failures: list) -> None:
    print("Name check (PA4) -- const rules")
    check("S1: assigning to a const is rejected before execution",
          rejects("const max = 6;\nmax = 7;", SemanticError), failures)
    check("S2: `let` cannot redeclare a const name", rejects("const a = 1;\nlet a = 2;", SemanticError), failures)
    check("S3: a const initializer cannot use an undeclared name",
          rejects("const a = b + 1;", SemanticError), failures)
    check("S4: a const can be read by later declarations (no false rejection)",
          not rejects("const a = 1;\nlet b = a;\nb = a + b;", SemanticError), failures)


def main() -> int:
    failures: list = []
    lexer_tests(failures)
    positive_parser_tests(failures)
    negative_parser_tests(failures)
    evaluation_tests(failures)
    name_check_tests(failures)
    if failures:
        print(f"\n{len(failures)} check(s) FAILED.")
        return 1
    print("\nEXTENSION_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
