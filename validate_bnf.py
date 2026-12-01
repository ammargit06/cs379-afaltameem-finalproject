"""
PA 1 check: validate usilang.bnf and cross-check it against lexer.py.

    python validate_bnf.py usilang.bnf

Checks performed (each prints PASS/FAIL):
  1. The file parses as BNF: every rule is `<name> ::= ...`, brackets balance.
  2. No non-terminal is defined twice.
  3. Every non-terminal used on a right-hand side is defined.
  4. Every rule is reachable from the start symbol (the first rule).
  5. No left recursion (direct or indirect) -- recursive descent needs this.
  6. Every UPPERCASE token class is one the lexer actually emits.
  7. Every quoted literal lexes to exactly ONE token.
  8. Every token type the lexer emits is used somewhere in the grammar.
Prints GRAMMAR_VERIFIED and exits 0 only if every check passes.
"""

import re
import sys

from lexer import KEYWORDS, LexError, _TOKEN_SPEC, tokenize

_BNF_TOKEN = re.compile(
    r"\s*(?:(?P<NT><[A-Za-z_][A-Za-z0-9_]*>)|(?P<LIT>'[^']*')|(?P<TOK>[A-Z][A-Z_]*)"
    r"|(?P<DEF>::=)|(?P<SYM>[|{}()]))"
)
_DISCARDED_KINDS = {"COMMENT", "NEWLINE", "SKIP", "MISMATCH"}


class BNFError(Exception):
    pass


def _lex_bnf(text: str, line_no: int):
    out, pos = [], 0
    text = text.rstrip()
    while pos < len(text):
        m = _BNF_TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise BNFError(f"line {line_no}: cannot read {text[pos:].strip()!r}")
        out.append((m.lastgroup, m.group(m.lastgroup)))
        pos = m.end()
    return out


def read_rules(path: str):
    """Return [(name, token_list, line_no)] in file order."""
    rules = []
    with open(path, encoding="utf-8-sig") as fh:
        for line_no, raw in enumerate(fh, 1):
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                continue
            toks = _lex_bnf(stripped, line_no)
            if len(toks) >= 2 and toks[0][0] == "NT" and toks[1][0] == "DEF":
                rules.append([toks[0][1], toks[2:], line_no])
            elif rules:
                rules[-1][1].extend(toks)  # continuation line of the previous rule
            else:
                raise BNFError(f"line {line_no}: text before the first rule")
    return rules


def parse_alternatives(toks, pos=0, closer=None):
    """alternatives := seq { '|' seq } ; returns (list_of_seqs, next_pos)."""
    alts, seq = [], []
    while pos < len(toks):
        kind, text = toks[pos]
        if kind == "SYM" and text == "|":
            alts.append(seq)
            seq, pos = [], pos + 1
        elif kind == "SYM" and text in "{(":
            inner, pos = parse_alternatives(toks, pos + 1, "}" if text == "{" else ")")
            seq.append(("rep" if text == "{" else "grp", inner))
        elif kind == "SYM" and text in "})":
            if text != closer:
                raise BNFError(f"unbalanced {text!r}")
            alts.append(seq)
            return alts, pos + 1
        elif kind == "DEF":
            raise BNFError("'::=' inside a right-hand side (missing line break?)")
        else:
            seq.append((kind, text))
            pos += 1
    if closer is not None:
        raise BNFError(f"missing closing {closer!r}")
    alts.append(seq)
    return alts, pos


def _walk(alts):
    for seq in alts:
        for item in seq:
            if item[0] in ("rep", "grp"):
                yield from _walk(item[1])
            else:
                yield item


def _nullable_rules(grammar):
    nullable = set()

    def item_nullable(item):
        if item[0] == "rep":
            return True
        if item[0] == "grp":
            return any(all(item_nullable(i) for i in seq) for seq in item[1])
        return item[0] == "NT" and item[1] in nullable

    changed = True
    while changed:
        changed = False
        for name, alts in grammar.items():
            if name not in nullable and any(all(item_nullable(i) for i in seq) for seq in alts):
                nullable.add(name)
                changed = True
    return nullable, item_nullable


def _left_corners(alts, item_nullable):
    """Non-terminals that can appear first in a derivation of `alts`."""
    corners = set()
    for seq in alts:
        for item in seq:
            if item[0] in ("rep", "grp"):
                corners |= _left_corners(item[1], item_nullable)
            elif item[0] == "NT":
                corners.add(item[1])
            if not item_nullable(item):
                break
    return corners


def validate(path: str) -> list:
    failures = []

    def check(label, ok, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}{(' -- ' + detail) if detail and not ok else ''}")
        if not ok:
            failures.append(label)

    print(f"Validating {path}")
    try:
        raw_rules = read_rules(path)
        grammar, order, dupes = {}, [], []
        for name, toks, line_no in raw_rules:
            alts, _ = parse_alternatives(toks)
            if name in grammar:
                dupes.append(f"{name} (line {line_no})")
            grammar[name] = alts
            order.append(name)
    except (BNFError, OSError) as exc:
        check("grammar file parses as BNF", False, str(exc))
        return failures
    check("grammar file parses as BNF", bool(grammar), "no rules found")
    if not grammar:
        return failures
    check("no non-terminal is defined twice", not dupes, ", ".join(dupes))

    used = [i for alts in grammar.values() for i in _walk(alts)]
    undefined = sorted({t for k, t in used if k == "NT" and t not in grammar})
    check("every non-terminal used is defined", not undefined, ", ".join(undefined))

    start = order[0]
    seen, stack = {start}, [start]
    while stack:
        for k, t in _walk(grammar.get(stack.pop(), [])):
            if k == "NT" and t not in seen and t in grammar:
                seen.add(t)
                stack.append(t)
    unreachable = [n for n in order if n not in seen]
    check(f"every rule is reachable from {start}", not unreachable, ", ".join(unreachable))

    _nullable, item_nullable = _nullable_rules(grammar)
    corners = {n: _left_corners(a, item_nullable) for n, a in grammar.items()}
    left_recursive = []
    for n in grammar:
        reach, frontier = set(), list(corners[n])
        while frontier:
            m = frontier.pop()
            if m not in reach:
                reach.add(m)
                frontier.extend(corners.get(m, ()))
        if n in reach:
            left_recursive.append(n)
    check("no left recursion (recursive-descent safe)", not left_recursive, ", ".join(left_recursive))

    emitted = {k for k, _ in _TOKEN_SPEC if k not in _DISCARDED_KINDS} | set(KEYWORDS.values())
    token_classes = {t for k, t in used if k == "TOK"}
    unknown = sorted(token_classes - emitted)
    check("every token class is emitted by lexer.py", not unknown, ", ".join(unknown))

    literal_types, bad_literals = set(), []
    for lit in sorted({t for k, t in used if k == "LIT"}):
        try:
            toks = tokenize(lit[1:-1])
        except LexError as exc:
            bad_literals.append(f"{lit}: {exc}")
            continue
        if len(toks) != 2:
            bad_literals.append(f"{lit} -> {len(toks) - 1} tokens")
        else:
            literal_types.add(toks[0].type)
    check("every quoted literal lexes to exactly one token", not bad_literals, "; ".join(bad_literals))

    unused = sorted(emitted - token_classes - literal_types)
    check("every token the lexer emits appears in the grammar", not unused, ", ".join(unused))

    print(f"  rules: {', '.join(order)}")
    return failures


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python validate_bnf.py <grammar.bnf>", file=sys.stderr)
        return 2
    failures = validate(args[0])
    if failures:
        print(f"\n{len(failures)} check(s) failed.")
        return 1
    print("\nGRAMMAR_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
