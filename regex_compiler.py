#!/usr/bin/env python3
"""Regex to NFA/DFA compiler with visualization."""
import sys

class State:
    _id = 0
    def __init__(self):
        State._id += 1; self.id = State._id; self.transitions = {}; self.epsilon = []
        self.accepting = False

def compile_regex(pattern):
    pos = [0]
    def expr():
        t = term()
        while pos[0] < len(pattern) and pattern[pos[0]] == '|':
            pos[0] += 1; t2 = term()
            s, e = State(), State(); s.epsilon = [t[0], t2[0]]
            t[1].epsilon.append(e); t2[1].epsilon.append(e); t = (s, e)
        return t
    def term():
        f = None
        while pos[0] < len(pattern) and pattern[pos[0]] not in '|)':
            a = factor()
            f = (f[0], a[1]) if f else a
            if f != a: f[1].epsilon = [a[0]] if not hasattr(f[1], '_linked') else f[1].epsilon; f = (f[0], a[1])
        return f or (State(), State())
    def factor():
        a = atom()
        if pos[0] < len(pattern):
            if pattern[pos[0]] == '*':
                pos[0] += 1; s, e = State(), State()
                s.epsilon = [a[0], e]; a[1].epsilon = [a[0], e]; return (s, e)
            if pattern[pos[0]] == '+':
                pos[0] += 1; s, e = State(), State()
                s.epsilon = [a[0]]; a[1].epsilon = [a[0], e]; return (s, e)
            if pattern[pos[0]] == '?':
                pos[0] += 1; s, e = State(), State()
                s.epsilon = [a[0], e]; a[1].epsilon = [e]; return (s, e)
        return a
    def atom():
        if pos[0] < len(pattern) and pattern[pos[0]] == '(':
            pos[0] += 1; e = expr()
            if pos[0] < len(pattern) and pattern[pos[0]] == ')': pos[0] += 1
            return e
        if pos[0] < len(pattern) and pattern[pos[0]] == '.':
            pos[0] += 1; s, e = State(), State(); s.transitions['.'] = [e]; return (s, e)
        if pos[0] < len(pattern):
            c = pattern[pos[0]]; pos[0] += 1
            s, e = State(), State(); s.transitions[c] = [e]; return (s, e)
        s = State(); return (s, s)

    start, end = expr(); end.accepting = True
    return start, end

def epsilon_closure(states):
    stack = list(states); result = set(states)
    while stack:
        s = stack.pop()
        for e in s.epsilon:
            if e not in result: result.add(e); stack.append(e)
    return frozenset(result)

def nfa_to_dfa(start):
    initial = epsilon_closure({start}); dfa_states = {initial: 0}
    transitions = {}; accepting = set(); queue = [initial]; idx = 1
    while queue:
        current = queue.pop(0); state_id = dfa_states[current]
        if any(s.accepting for s in current): accepting.add(state_id)
        moves = {}
        for s in current:
            for c, targets in s.transitions.items():
                moves.setdefault(c, set()).update(targets)
        for c, targets in moves.items():
            next_state = epsilon_closure(targets)
            if next_state not in dfa_states:
                dfa_states[next_state] = idx; idx += 1; queue.append(next_state)
            transitions[(state_id, c)] = dfa_states[next_state]
    return dfa_states, transitions, accepting

def match_dfa(transitions, accepting, text):
    state = 0
    for c in text:
        if (state, c) in transitions: state = transitions[(state, c)]
        elif (state, '.') in transitions: state = transitions[(state, '.')]
        else: return False
    return state in accepting

def main():
    if len(sys.argv) < 2:
        print("Usage: regex_compiler.py <pattern> [text]"); print("Demo:"); pattern = "a(b|c)*d"
    else: pattern = sys.argv[1]
    start, end = compile_regex(pattern)
    states, transitions, accepting = nfa_to_dfa(start)
    print(f"Pattern: /{pattern}/")
    print(f"DFA: {len(states)} states, {len(transitions)} transitions, {len(accepting)} accepting")
    if len(sys.argv) > 2:
        text = sys.argv[2]
        result = match_dfa(transitions, accepting, text)
        print(f"Match '{text}': {result}")
    else:
        tests = ["abd", "abbd", "accd", "abcbcd", "ad", "aed", ""]
        for t in tests: print(f"  '{t}' -> {match_dfa(transitions, accepting, t)}")

if __name__ == "__main__": main()
