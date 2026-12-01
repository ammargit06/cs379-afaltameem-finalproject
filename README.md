# USILang — CS 379 Final Project

USILang is the small language built across PA1–PA10. This folder holds **one current copy** of every stage, connected so a saved plain-text program is lexed, parsed, name-checked and evaluated. It also adds one new language feature: **`const` declarations**.

```
python run_event.py examples/event.txt      ->  attendees = 15
```

---

## 1. Setup (clean terminal)

Requirements: **Python 3** (tested with CPython 3.14.5 on Windows 11). Only the standard library is used, so there is nothing to install and no `requirements.txt` entries are needed. No IDE is required.

```powershell
git clone <repository-url>
cd <repository-folder>          # the folder that contains this README
python --version
python run_event.py examples/event.txt
```

**Working folder:** every command in this README is run from this folder, the one containing `README.md`. The layout is flat: all modules and tests sit side by side, so the original PA imports (`from lexer import tokenize`, ...) resolve to the files here, not to old weekly copies.

---

## 2. Run a source file

```powershell
python run_event.py examples/event.txt        # attendees = 15
$LASTEXITCODE                                 # 0
python run_event.py examples/event_five.txt   # attendees = 23
python run_event.py --all examples/const_event.txt   # print every binding
```

`run_event.py` reads the file again on every run and starts with fresh runtime state. It prints the variable written by the program's last statement (`--all` prints every binding).

| Exit status | Meaning |
|---|---|
| `0` | program ran successfully |
| `1` | a language error was reported (lexical, syntax, name, or runtime) |
| `2` | runner misuse (no file argument, file not found) |

Errors go to stderr, tagged with the stage that rejected the program:

```
examples/bad_name.txt: error [PA4 name check]: Use of undeclared variable 'group' (line 2).
```

### Example programs (`examples/`)

| File | Source | Expected result | Exit |
|---|---|---|---|
| `event.txt` | `let groups = 3; let attendees = 2 + groups * 4; attendees = attendees + 1;` | `attendees = 15` | 0 |
| `event_five.txt` | same with `let groups = 5;` | `attendees = 23` | 0 |
| `const_event.txt` | extension example (see §4) | `capacity = 30` | 0 |
| `bad_token.txt` | `let attendees = @;` | `[PA2 lexer] Unexpected character '@' at line 1` | 1 |
| `bad_syntax.txt` | `let attendees = 2 + ;` | `[PA3 parser] Line 1: expected NUMBER, IDENT, or LPAREN, found SEMI (';').` | 1 |
| `bad_name.txt` | `let groups = 3; let attendees = 2 + group * 4;` | `[PA4 name check] Use of undeclared variable 'group' (line 2).` | 1 |
| `zero_divide.txt` | `let attendees = 1 / 0;` | `[PA7 evaluation] Line 1: division by zero.` | 1 |
| `bad_const_syntax.txt` | `const = 8;` | `[PA3 parser] Line 1: expected IDENT, found ASSIGN ('=').` | 1 |
| `bad_const_missing_assign.txt` | `const limit 10;` | `[PA3 parser] Line 1: expected ASSIGN, found NUMBER ('10').` | 1 |
| `bad_const_assign.txt` | `const max_groups = 6; let groups = 3; max_groups = groups + 1;` | `[PA4 name check] Cannot assign to const 'max_groups' (line 3; declared const on line 1).` | 1 |
| `bench.txt` | 6,004-line generated program used by `measure.py` | `acc = 2757148.8666666667` | 0 |

Language note: `/` is true division in `parameters.evaluate` (the PA7 "given" evaluator), so `7 / 2` is `3.5`.

---

## 3. Architecture

```mermaid
flowchart LR
    SRC["examples/*.txt<br/>source text"] --> RUN["run_event.py<br/>reads file, reports errors,<br/>sets exit status"]
    RUN --> LEX["PA2 lexer.py<br/>tokenize()<br/>★ CONST keyword"]
    BNF["PA1 usilang.bnf<br/>★ &lt;const_declaration&gt;"] -. validated by validate_bnf.py .-> LEX
    LEX -- "Token list" --> PAR["PA3 parser.py<br/>parse()<br/>★ ConstDeclaration node"]
    PAR -- "Program AST" --> CHK["PA4 symtable.py<br/>check_program()<br/>★ reject assignment to const"]
    CHK -- "checked AST<br/>(line metadata discarded)" --> EVAL["PA7 parameters.py<br/>evaluate · Cell · assign_through<br/>★ run_event.execute handles const"]
    EVAL --> ENV["runtime Environment<br/>name → Cell"]
    ENV --> OUT["stdout: name = value<br/>exit 0"]

    LEX -. LexError .-> ERR["stderr: error [stage]<br/>exit 1"]
    PAR -. ParseError .-> ERR
    CHK -. SemanticError .-> ERR
    EVAL -. "division by zero" .-> ERR

    subgraph RT["Runtime components (Python APIs, no source syntax)"]
        SCOPE["PA5 scope_resolver.py<br/>static / dynamic lookup"]
        FR["PA6 frames.py<br/>ActivationRecord · CallStack"]
        CL["PA7 parameters.py<br/>bind_parameters · Closure"]
        DISP["PA8 dispatcher.py<br/>VTable · dispatch"]
        HEAP["PA9 gc_heap.py<br/>GCHeap refcounting"]
        CH["PA10 channels.py<br/>Channel · producer/consumer"]
    end
    SCOPE --> ENV
    FR --> CL
    CL --> ENV
    DISP --> CL
    FR --> HEAP
    CL --> HEAP
    DISP --> HEAP
    CH --> HEAP
```

★ = changed for the `const` extension. Plain-text version of the source pipeline:

```
source .txt ─► PA2 tokenize ─► tokens ─► PA3 parse ─► AST ─► PA4 check_program ─► PA7 execute ─► runtime Environment (name → Cell)
                 │ LexError            │ ParseError         │ SemanticError         │ division by zero
                 └─────────────────────┴────────────────────┴───────────────────────┴──► stderr "error [stage]: ..." , exit 1
```

Boundaries the pipeline follows (Week 14 workshop):

1. `tokenize` produces PA2 tokens; `parse` builds the PA3 tree.
2. `check_program` checks every name **before** any statement executes.
3. Name checking uses its own `Environment` holding declaration **line numbers**. Execution uses a **separate** runtime `Environment` holding PA7 `Cell` objects, so a line number is never a runtime value.
4. A `Declaration` (or `ConstDeclaration`) creates a `Cell`; an `Assignment` writes through the existing `Cell` with `assign_through`.
5. Unknown statement types raise `TypeError("Unsupported statement: ...")` instead of being skipped.

PA5–PA10 (scope modes, frames, parameter modes and closures, dispatch, heap, channels) have no source syntax in USILang. As the project allows, they are exercised through their Python APIs by their original harnesses, `test_negative_cases.py` and `measure.py`. The heap is wired into frames (`CallStack.pop` decrefs locals), parameters (`bind_parameters`, `declare`, `assign_through` with `heap=`), objects (`USIObject.set_field`) and channels (`put` increfs, `get` transfers).

### Files

| File | Role |
|---|---|
| `usilang.bnf` | PA1 grammar (incl. extension) |
| `validate_bnf.py` | PA1 check: grammar well-formedness + agreement with `lexer.py` |
| `lexer.py`, `parser.py`, `symtable.py` | PA2–PA4 front end |
| `scope_resolver.py`, `frames.py`, `parameters.py`, `dispatcher.py`, `gc_heap.py`, `channels.py` | PA5–PA10 runtime |
| `run_event.py` | Week 14 runner / CLI entry point |
| `test_*.py` (10 files) | original PA harnesses, unchanged |
| `test_extended_parser.py` | extension tests (Part B) |
| `test_negative_cases.py` | negative tests (Part C) |
| `measure.py` | measurements (Part D) |
| `run_all_checks.py` | runs every check in sequence |
| `results/` | recorded output of the final version |

---

## 4. Language feature: `const` declarations

**Syntax**

```bnf
<statement>         ::= <declaration> | <const_declaration> | <assignment>
<const_declaration> ::= 'const' IDENT '=' <expr> ';'
```

**What it does.** `const NAME = expr;` declares `NAME` exactly like `let`: it is in the same scope, a duplicate declaration is an error, and the initializer may only use names declared earlier. The difference is that a `const` can never be the target of a later assignment. The PA4 name check rejects `NAME = ...;` **before the program runs** and reports both the offending line and the line where the name was declared `const`. Reading a const is unrestricted. `const` is now a reserved word, so `const` cannot be used as a variable name, but `constant` is still an ordinary identifier (maximal munch).

**Files changed**

| File | Change |
|---|---|
| `usilang.bnf` | new `<const_declaration>` rule; `<statement>` gains an alternative |
| `lexer.py` | `"const": "CONST"` added to `KEYWORDS` |
| `parser.py` | new `ConstDeclaration(name, expr, line)` node, `parse_const_declaration`, `CONST` branch in `parse_statement` (original AST nodes unchanged) |
| `symtable.py` | `check_program` defines const names like declarations, records them, rejects assignment to them |
| `run_event.py` | `execute` creates a `Cell` for a `ConstDeclaration`; a runtime guard also refuses a const write if an unchecked tree is executed |

**Example** (`examples/const_event.txt`)

```
# Extension: const declarations
const seats_per_table = 8;
let tables = 4;
let capacity = tables * seats_per_table;
capacity = capacity - 2;
```

Expected: `python run_event.py examples/const_event.txt` prints `capacity = 30` and exits 0. Adding `seats_per_table = 10;` makes it exit 1 with `error [PA4 name check]: Cannot assign to const 'seats_per_table' ...`.

---

## 5. Tests

### Everything at once

```powershell
python run_all_checks.py <your-usi-username>
```

The PA2–PA5 harnesses ask for a USI username to print their Success Token; this wrapper passes it to them. The wrapper exits 0 only if all 15 checks pass.

### Original PA checks (working folder: this folder)

| PA | Command | Pass marker |
|---|---|---|
| 1 Grammar | `python validate_bnf.py usilang.bnf` | `GRAMMAR_VERIFIED` |
| 2 Lexer | `python test_lexer.py` | `ALL CHECKS PASSED -- PA02` |
| 3 Parser | `python test_parser.py` | `ALL CHECKS PASSED -- PA03` |
| 4 Names | `python test_symtable.py` | `ALL CHECKS PASSED -- PA04` |
| 5 Scope | `python test_scope_resolver.py` | `ALL CHECKS PASSED -- PA05` |
| 6 Frames | `python test_frames.py` | `ACTIVATION_RECORD_VERIFIED` |
| 7 Parameters and closures | `python test_parameters.py` | `PARAMETER_BINDING_VERIFIED` |
| 8 Dispatch | `python test_dispatcher.py` | `VTABLE_DISPATCH_VERIFIED` |
| 9 Heap | `python test_gc.py` | `GC_HEAP_VERIFIED` |
| 10 Channels | `python test_channels.py` | `CHANNEL_SYNC_VERIFIED` |

Tests 2–5 prompt for a username. Type it, or pipe it in: `"<username>" | python test_lexer.py`.

The PA2–PA10 harnesses are copied **unchanged** from the PA repositories. `usilang.bnf` and `validate_bnf.py` were not in any PA repository or this folder, and the workshop zip was not available. So the grammar was rewritten from the rules implemented in `parser.py` (plus the extension), and `validate_bnf.py` was written to check it. The validator checks that the grammar parses, that no rule is duplicated, undefined or unreachable, and that there is no left recursion. It also checks that every token class and quoted literal agrees with `lexer.py`. If the instructor's own `validate_bnf.py` is available, it can replace this one.

### Extension tests

```powershell
python test_extended_parser.py      # EXTENSION_VERIFIED
```

The suite has 4 positive AST-shape tests (`P1`–`P4`) and 6 negative parser tests (`N1`–`N6`). It also runs 3 end-to-end evaluations (`E1`–`E3`, including `examples/const_event.txt -> capacity = 30`) and 4 const name-check rules (`S1`–`S4`).

### Negative tests

```powershell
python test_negative_cases.py       # NEGATIVE_CASES_VERIFIED
```

If an invalid input is accepted, or is rejected by the wrong stage or with the wrong error, that case **fails**.

| Case | Expected error | Rejecting stage |
|---|---|---|
| invalid token `@`, `$` | `LexError: Unexpected character '@' at line 1` | PA2 lexer |
| missing operand `2 + ;`, unclosed `(`, missing `;` | `ParseError: Line 1: expected ...` | PA3 parser |
| undeclared name `group`, `let x = x;`, `total = 1;` | `SemanticError: Use of undeclared variable ...` | PA4 name check |
| duplicate declaration `let a = 1; let a = 2;` | `SemanticError: Duplicate declaration of 'a' ...` | PA4 name check |
| wrong-arity call `add(a, b)` given 1 arg (`Closure.call`, `bind_parameters`) | `TypeError: expected 2 argument(s), got 1` | PA7 runtime API |
| undefined method `Animal.fly()` | `MethodNotFoundError: class 'Animal' has no method 'fly' ...` | PA8 dispatch API |
| `1 / 0` | `USIRuntimeError: Line 1: division by zero.` | PA7 evaluation |
| ext: `const = 8;`, `const limit 10;`, `const x = ;` | `ParseError` | PA3 parser |
| ext: assignment to a const; duplicate const | `SemanticError` | PA4 name check |
| CLI: all 10 `examples/*.txt` files | exit 0 for valid, exit 1 + correct `[stage]` tag for invalid | `run_event.py` |

---

## 6. Measurements

```powershell
python measure.py            # full run (results below); regenerates examples/bench.txt
python measure.py --quick    # smaller sizes, a few seconds
```

Recorded on CPython 3.14.5, Windows 11, AMD64. Full output: `results/measurements.txt`.

### Stage timings (`time.perf_counter`, median of 9 runs, ms)

Input: `examples/bench.txt`, generated by `make_program(2000)`. It has 6,004 lines, 275,000 chars, 88,016 tokens and 6,003 statements, and uses `let`, `const`, assignment, all four operators, parentheses and comments. Each stage is timed alone: the token list is reused for parsing and the AST for checking and evaluation.

| Stage | Median ms | Min ms | µs / statement | Share |
|---|---|---|---|---|
| PA2 lexer `tokenize` | 59.12 | 54.61 | 9.85 | 59.8% |
| PA3 parser `parse` | 21.74 | 20.11 | 3.62 | 22.0% |
| PA4 names `check_program` | 5.77 | 5.60 | 0.96 | 5.8% |
| PA7 evaluation `execute` | 12.26 | 12.13 | 2.04 | 12.4% |
| full `run()` end to end | 110.12 | 96.18 | | |

`cProfile` on one full run agrees: `lexer.py:tokenize` has the largest own time (0.111 s of 0.188 s cumulative), and `re.Pattern.match` is called 158,029 times.

### PA9 heap under load

| Workload | Value |
|---|---|
| A: linked list of 20,000 `USIObject`s, only the head bound to a variable | live_count 20,000 |
| B: 5,000 call frames binding the head by value, then popped | head refcount after = 1 (no leak) |
| C: 500 two-node `HeapNode` cycles, variables dropped | — |
| **peak `GCHeap.live_count()`** | **21,000** |
| **live_count after releasing all workload references** | **1,000** |

Releasing the single `head` variable freed all 20,000 list objects: `decref`'s worklist cascade followed each `next` field. The 1,000 objects that remain are exactly the 500 cycles × 2 nodes. Each node in a cycle still holds a reference to its peer, so neither refcount can reach zero after the variables are dropped. Pure reference counting cannot reclaim an unreachable cycle, and this heap intentionally has no backup tracing collector (see `gc_heap.py`'s cycle note and `test_gc.py`).

### PA10 channel throughput (50,000 messages, `producer_consumer_driver`)

| Capacity | Consumers | Elapsed ms | Messages/s | Live handles after |
|---|---|---|---|---|
| 1 | 1 | 663.9 | 75,308 | 0 |
| 1 | 4 | 682.4 | 73,276 | 0 |
| 4 | 1 | 218.3 | 229,075 | 0 |
| 4 | 4 | 567.0 | 88,179 | 0 |
| 16 | 1 | 160.7 | 311,163 | 0 |
| 16 | 4 | 231.0 | 216,443 | 0 |
| 64 | 1 | 118.4 | 422,373 | 0 |
| 64 | 4 | 127.0 | 393,849 | 0 |
| 256 | 1 | 116.5 | 429,084 | 0 |
| 256 | 4 | 108.8 | 459,607 | 0 |

Every run delivered all 50,000 values and left 0 live handles.

### Bottleneck

**The largest measured bottleneck is the PA2 lexer.** It takes about 60% of pipeline time: 2.7× the parser and 4.8× evaluation. It is the only stage that works on every character of the source, and it does one Python-level loop iteration per *lexeme*, including the whitespace, newlines and comments it throws away. On `bench.txt` that is 158,029 regex matches for 88,016 emitted tokens, so about 44% of iterations produce no token. Each iteration tries a 14-way named-group alternation, calls `m.lastgroup`, `m.group()` and `m.end()`, runs an `if/elif` chain, and allocates a `Token` dataclass. The parser and evaluator, by contrast, do a few cheap `peek`/`isinstance` operations per token or AST node. The lexer could be sped up by skipping whitespace and newline runs with one match and counting lines with `str.count("\n")`, or by using `re.finditer`. Those changes were not made, so that the PA2 implementation stays the one its original harness verified. For channels, **small capacity is the bottleneck**. At capacity 1 each `put` must wait for a `get`, so every message costs a condition-variable handoff between threads, and throughput is about 75k msg/s versus about 430k at capacity 64+. With 4 consumers at small capacities, lock contention lowers throughput further (88k vs 229k at capacity 4).

---

## 7. Recorded results (`results/`)

All files were produced from this final version, run from a **clean copy** of this folder (no `__pycache__`) in PowerShell. Each file includes its command and `$LASTEXITCODE`.

| File | Contents |
|---|---|
| `results/all_checks.txt` | `python run_all_checks.py` — 15/15 checks passed |
| `results/pa_validate_bnf.txt`, `results/pa_test_*.txt` | each original PA check |
| `results/test_extended_parser.txt` | extension tests — `EXTENSION_VERIFIED` |
| `results/test_negative_cases.txt` | negative tests — `NEGATIVE_CASES_VERIFIED` |
| `results/cli_runs.txt` | every `examples/*.txt` through `run_event.py` with its exit status |
| `results/measurements.txt` | full `python measure.py` output |

---

## 8. AI usage note

**Tool:** Claude Code (Anthropic, model Claude Opus 5.5), in VS Code.

**Prompt:** "I want you to follow the instructions made in the Workshop PDF to integrate USILang, and after that follow the Final Project PDF to complete it. Make sure everything stays in the Final Project folder." The workshop and final-project PDFs were attached.

**What it did:** it compared the PA repositories with this folder to confirm these are the latest module versions, copied the original PA test harnesses in unchanged, and ran them. It wrote `run_event.py` (from the workshop's `run()` sketch), the `examples/` programs, `usilang.bnf` (reconstructed from `parser.py`), `validate_bnf.py`, `test_extended_parser.py`, `test_negative_cases.py`, `measure.py`, `run_all_checks.py` and this README. It implemented the `const` extension in `lexer.py`, `parser.py` and `symtable.py`. The PA1–PA10 implementations themselves are my own earlier work. I reviewed the generated code and outputs.

**External resources:** the CS 379 Week 14 PA Integration Workshop handout and the Final Project handout. No other external code was used.
