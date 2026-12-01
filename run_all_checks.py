"""
Run every check for the Final Project in one go (a convenience wrapper --
each command below can also be run on its own, see README.md).

    python run_all_checks.py <usi-username>

The PA2-PA5 harnesses ask for a USI username to print their Success
Token; it is passed to them on stdin. Exits 0 only if every check passes.
"""

import subprocess
import sys

CHECKS = [
    ("PA1  grammar", ["validate_bnf.py", "usilang.bnf"]),
    ("PA2  lexer", ["test_lexer.py"]),
    ("PA3  parser", ["test_parser.py"]),
    ("PA4  names", ["test_symtable.py"]),
    ("PA5  scope", ["test_scope_resolver.py"]),
    ("PA6  frames", ["test_frames.py"]),
    ("PA7  parameters/closures", ["test_parameters.py"]),
    ("PA8  dispatch", ["test_dispatcher.py"]),
    ("PA9  heap", ["test_gc.py"]),
    ("PA10 channels", ["test_channels.py"]),
    ("Ext  const parser/eval", ["test_extended_parser.py"]),
    ("Neg  negative cases", ["test_negative_cases.py"]),
    ("Run  examples/event.txt", ["run_event.py", "examples/event.txt"]),
    ("Run  examples/event_five.txt", ["run_event.py", "examples/event_five.txt"]),
    ("Run  examples/const_event.txt", ["run_event.py", "examples/const_event.txt"]),
]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python run_all_checks.py <usi-username>", file=sys.stderr)
        return 2
    user = sys.argv[1]
    results = []
    for label, args in CHECKS:
        proc = subprocess.run([sys.executable, *args], input=user + "\n", capture_output=True, text=True)
        lines = [l.strip() for l in (proc.stdout + proc.stderr).splitlines() if l.strip()]
        marker = next((l for l in reversed(lines) if "VERIFIED" in l or "ALL CHECKS PASSED" in l), None)
        summary = marker or (lines[-1] if lines else "")
        results.append((label, proc.returncode, summary))
        print(f"[{'PASS' if proc.returncode == 0 else 'FAIL'}] {label:<30} exit={proc.returncode}  {summary}")
    failed = [r for r in results if r[1] != 0]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
