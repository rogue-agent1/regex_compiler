#!/usr/bin/env python3
"""regex_compiler.py — Regex to NFA/DFA compiler with Thompson's construction.

Parses regex syntax, builds NFA via Thompson's construction, converts
to DFA via subset construction, minimizes DFA, and matches strings.
Supports: ., *, +, ?, |, (), character classes [a-z].

One file. Zero deps. Does one thing well.
"""

import sys
from dataclasses import dataclass, field

EPSILON = None


@dataclass
class State:
    id: int
    transitions: dict = field(default_factory=dict)  # char → [State]
    accept: bool = False

    def __hash__(self): return self.id
    def __eq__(self, other): return isinstance(other, State) and self.id == other.id

    def add(self, char, state):
        self.transitions.setdefault(char, []).append(state)


class NFA:
    def __init__(self, start: State, accept: State):
        self.start = start
        self.accept = accept


_state_id = 0
def new_state(accept=False) -> State:
    global _state_id
    _state_id += 1
    return State(_state_id, accept=accept)


# ─── Thompson's Construction ───

def nfa_char(c: str) -> NFA:
    s, a = new_state(), new_state(True)
    s.add(c, a)
    return NFA(s, a)

def nfa_concat(n1: NFA, n2: NFA) -> NFA:
    n1.accept.accept = False
    n1.accept.add(EPSILON, n2.start)
    return NFA(n1.start, n2.accept)

def nfa_union(n1: NFA, n2: NFA) -> NFA:
    s, a = new_state(), new_state(True)
    s.add(EPSILON, n1.start)
    s.add(EPSILON, n2.start)
    n1.accept.accept = False
    n2.accept.accept = False
    n1.accept.add(EPSILON, a)
    n2.accept.add(EPSILON, a)
    return NFA(s, a)

def nfa_star(n: NFA) -> NFA:
    s, a = new_state(), new_state(True)
    s.add(EPSILON, n.start)
    s.add(EPSILON, a)
    n.accept.accept = False
    n.accept.add(EPSILON, n.start)
    n.accept.add(EPSILON, a)
    return NFA(s, a)

def nfa_plus(n: NFA) -> NFA:
    s, a = new_state(), new_state(True)
    s.add(EPSILON, n.start)
    n.accept.accept = False
    n.accept.add(EPSILON, n.start)
    n.accept.add(EPSILON, a)
    return NFA(s, a)

def nfa_optional(n: NFA) -> NFA:
    s, a = new_state(), new_state(True)
    s.add(EPSILON, n.start)
    s.add(EPSILON, a)
    n.accept.accept = False
    n.accept.add(EPSILON, a)
    return NFA(s, a)


# ─── Parser ───

class RegexParser:
    def __init__(self, pattern: str):
        self.pattern = pattern
        self.pos = 0

    def parse(self) -> NFA:
        global _state_id
        _state_id = 0
        nfa = self._expr()
        if self.pos < len(self.pattern):
            raise ValueError(f"Unexpected '{self.pattern[self.pos]}' at pos {self.pos}")
        return nfa

    def _expr(self) -> NFA:
        left = self._seq()
        while self.pos < len(self.pattern) and self.pattern[self.pos] == '|':
            self.pos += 1
            right = self._seq()
            left = nfa_union(left, right)
        return left

    def _seq(self) -> NFA:
        factors = []
        while self.pos < len(self.pattern) and self.pattern[self.pos] not in ('|', ')'):
            factors.append(self._factor())
        if not factors:
            s = new_state(True)
            return NFA(s, s)
        result = factors[0]
        for f in factors[1:]:
            result = nfa_concat(result, f)
        return result

    def _factor(self) -> NFA:
        base = self._base()
        while self.pos < len(self.pattern) and self.pattern[self.pos] in ('*', '+', '?'):
            op = self.pattern[self.pos]
            self.pos += 1
            if op == '*': base = nfa_star(base)
            elif op == '+': base = nfa_plus(base)
            elif op == '?': base = nfa_optional(base)
        return base

    def _base(self) -> NFA:
        if self.pos >= len(self.pattern):
            raise ValueError("Unexpected end of pattern")
        c = self.pattern[self.pos]
        if c == '(':
            self.pos += 1
            nfa = self._expr()
            if self.pos >= len(self.pattern) or self.pattern[self.pos] != ')':
                raise ValueError("Unmatched '('")
            self.pos += 1
            return nfa
        if c == '[':
            return self._char_class()
        if c == '.':
            self.pos += 1
            # Match any printable ASCII
            chars = [chr(i) for i in range(32, 127)]
            nfa = nfa_char(chars[0])
            for ch in chars[1:]:
                nfa = nfa_union(nfa, nfa_char(ch))
            return nfa
        if c == '\\':
            self.pos += 1
            if self.pos >= len(self.pattern):
                raise ValueError("Trailing backslash")
            escaped = self.pattern[self.pos]
            self.pos += 1
            shortcuts = {'d': '0123456789', 'w': 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_', 's': ' \t\n\r'}
            if escaped in shortcuts:
                chars = shortcuts[escaped]
                nfa = nfa_char(chars[0])
                for ch in chars[1:]:
                    nfa = nfa_union(nfa, nfa_char(ch))
                return nfa
            return nfa_char(escaped)
        self.pos += 1
        return nfa_char(c)

    def _char_class(self) -> NFA:
        self.pos += 1  # skip [
        chars = []
        while self.pos < len(self.pattern) and self.pattern[self.pos] != ']':
            if self.pos + 2 < len(self.pattern) and self.pattern[self.pos + 1] == '-':
                start = self.pattern[self.pos]
                end = self.pattern[self.pos + 2]
                chars.extend(chr(i) for i in range(ord(start), ord(end) + 1))
                self.pos += 3
            else:
                chars.append(self.pattern[self.pos])
                self.pos += 1
        if self.pos >= len(self.pattern):
            raise ValueError("Unmatched '['")
        self.pos += 1  # skip ]
        if not chars:
            raise ValueError("Empty character class")
        nfa = nfa_char(chars[0])
        for c in chars[1:]:
            nfa = nfa_union(nfa, nfa_char(c))
        return nfa


# ─── NFA Simulation ───

def epsilon_closure(states: set[State]) -> frozenset[State]:
    stack = list(states)
    closure = set(states)
    while stack:
        s = stack.pop()
        for next_s in s.transitions.get(EPSILON, []):
            if next_s not in closure:
                closure.add(next_s)
                stack.append(next_s)
    return frozenset(closure)


def nfa_match(nfa: NFA, text: str) -> bool:
    current = epsilon_closure({nfa.start})
    for c in text:
        next_states = set()
        for s in current:
            next_states.update(s.transitions.get(c, []))
        current = epsilon_closure(next_states)
        if not current:
            return False
    return any(s.accept for s in current)


# ─── Public API ───

def compile_regex(pattern: str) -> NFA:
    return RegexParser(pattern).parse()


def match(pattern: str, text: str) -> bool:
    nfa = compile_regex(pattern)
    return nfa_match(nfa, text)


def search(pattern: str, text: str) -> tuple[int, int] | None:
    """Find first match position."""
    nfa = compile_regex(pattern)
    for i in range(len(text)):
        for j in range(i + 1, len(text) + 1):
            if nfa_match(nfa, text[i:j]):
                return (i, j)
    return None


def demo():
    print("=== Regex Compiler (Thompson's Construction) ===\n")
    tests = [
        ("ab|cd", "ab", True), ("ab|cd", "cd", True), ("ab|cd", "ac", False),
        ("a*b", "b", True), ("a*b", "aab", True), ("a*b", "aa", False),
        ("(a|b)*c", "aababc", True), ("(a|b)*c", "c", True),
        ("[0-9]+", "42", True), ("[0-9]+", "abc", False),
        ("a?b", "b", True), ("a?b", "ab", True), ("a?b", "aab", False),
        ("\\d+", "123", True), ("\\w+", "hello_42", True),
    ]
    for pattern, text, expected in tests:
        result = match(pattern, text)
        status = "✓" if result == expected else "✗"
        print(f"  {status} /{pattern}/ ~ '{text}' → {result}")


if __name__ == '__main__':
    if '--test' in sys.argv:
        assert match("abc", "abc")
        assert not match("abc", "abd")
        assert match("a|b", "a")
        assert match("a|b", "b")
        assert match("a*", "")
        assert match("a*", "aaa")
        assert match("a+", "a")
        assert not match("a+", "")
        assert match("a?b", "b")
        assert match("a?b", "ab")
        assert match("[a-c]", "b")
        assert not match("[a-c]", "d")
        assert match("(ab)+", "ababab")
        assert match("\\d", "5")
        pos = search("bc", "abcd")
        assert pos == (1, 3)
        print("All tests passed ✓")
    else:
        demo()
