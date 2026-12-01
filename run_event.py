"""
Week 14 integration runner for USILang (Final Project entry point).

    python run_event.py examples/event.txt          # prints: attendees = 15
    python run_event.py --all examples/event.txt    # prints every binding

Pipeline (each stage is the student's own PA module):

    source text --PA2 tokenize--> tokens --PA3 parse--> AST
        --PA4 check_program--> (names verified, metadata discarded)
        --PA7 evaluate / Cell / assign_through--> runtime Environment

Exit status: 0 = program ran; 1 = a language error was reported
(lexical, syntax, name, or runtime); 2 = the runner itself was misused
(no file given, file not found).
"""

import sys

from lexer import LexError, tokenize
from parser import Assignment, ConstDeclaration, Declaration, ParseError, parse
from symtable import Environment, SemanticError, check_program
from parameters import Cell, assign_through, evaluate


class USIRuntimeError(Exception):
    """A language-level error raised while evaluating a checked program."""


def _execute(source: str):
    """Run `source` through every stage; return (runtime_env, program_ast)."""
    tree = parse(tokenize(source))  # PA2 tokens -> PA3 AST
    check_program(tree)  # PA4: names checked BEFORE anything executes
    return execute(tree), tree


def execute(tree) -> Environment:
    """PA7 evaluation stage: run an already-checked Program AST."""
    runtime = Environment()  # separate runtime env: holds PA7 Cells, never line numbers
    const_names = set()
    for stmt in tree.statements:
        if not isinstance(stmt, (Declaration, ConstDeclaration, Assignment)):
            raise TypeError(f"Unsupported statement: {type(stmt).__name__}")
        try:
            value = evaluate(stmt.expr, runtime)
        except ZeroDivisionError:
            raise USIRuntimeError(f"Line {stmt.line}: division by zero.") from None
        if isinstance(stmt, (Declaration, ConstDeclaration)):
            runtime.define(stmt.name, Cell(value))  # a declaration creates a Cell
            if isinstance(stmt, ConstDeclaration):
                const_names.add(stmt.name)
        elif isinstance(stmt, Assignment):
            # PA4 already rejects this; the runtime guard keeps the invariant
            # even if a caller executes an unchecked tree.
            if stmt.name in const_names:
                raise USIRuntimeError(f"Line {stmt.line}: cannot assign to const '{stmt.name}'.")
            assign_through(runtime, stmt.name, value)  # an assignment updates the existing Cell
    return runtime


def run(source: str) -> Environment:
    """Workshop interface: execute `source` and return the runtime Environment."""
    runtime, _tree = _execute(source)
    return runtime


def _format(value) -> str:
    return repr(value) if isinstance(value, str) else str(value)


# Error class -> the pipeline stage that rejects it (used in diagnostics).
STAGES = (
    (LexError, "PA2 lexer"),
    (ParseError, "PA3 parser"),
    (SemanticError, "PA4 name check"),
    (USIRuntimeError, "PA7 evaluation"),
    (TypeError, "runner"),
)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    show_all = "--all" in args
    files = [a for a in args if a != "--all"]
    if len(files) != 1:
        print("usage: python run_event.py [--all] <source-file>", file=sys.stderr)
        return 2
    path = files[0]
    try:
        # utf-8-sig: PowerShell's Out-File writes a BOM that is not USILang source.
        with open(path, encoding="utf-8-sig") as fh:
            source = fh.read()
    except OSError as exc:
        print(f"error: cannot read {path!r}: {exc.strerror}", file=sys.stderr)
        return 2

    try:
        runtime, tree = _execute(source)
    except tuple(cls for cls, _ in STAGES) as exc:
        stage = next(name for cls, name in STAGES if isinstance(exc, cls))
        print(f"{path}: error [{stage}]: {exc}", file=sys.stderr)
        return 1

    if show_all:
        for name, cell in runtime.bindings().items():
            print(f"{name} = {_format(cell.value)}")
    elif tree.statements:
        last = tree.statements[-1].name
        print(f"{last} = {_format(runtime.resolve(last).value)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
