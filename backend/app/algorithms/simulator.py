from typing import List, Tuple, Optional
from ..models import DFAModel, ExecutionResult, SimulateResponse


def tokenize_input(input_str: str, alphabet: List[str]) -> Tuple[List[str], Optional[str]]:
    """
    Tokenizes input_str into symbols from alphabet.
    Supports single-character symbols (letters, digits, punctuation/operators)
    as well as multi-character symbols (either concatenated or whitespace-separated).
    """
    if input_str == "":
        return [], None

    alphabet_set = {sym for sym in alphabet if sym != ""}
    if not alphabet_set:
        return [], "Alphabet is empty."

    if all(len(sym) == 1 for sym in alphabet_set):
        tokens = list(input_str)
        invalid_chars = [c for c in tokens if c not in alphabet_set]
        if invalid_chars:
            invalid_str = ", ".join(sorted(set(invalid_chars)))
            alpha_str = ", ".join(sorted(alphabet_set))
            return [], f"Invalid symbol(s) '{invalid_str}' not in alphabet {{{alpha_str}}}"
        return tokens, None

    # Multi-character alphabet support:
    # 1. If whitespace is not an alphabet symbol and input uses spaces, try space-separated tokens
    if " " not in alphabet_set and any(ch.isspace() for ch in input_str):
        parts = input_str.split()
        if parts and all(part in alphabet_set for part in parts):
            return parts, None

    # 2. Longest-match DP decomposition across the raw string
    ordered_syms = sorted(alphabet_set, key=lambda s: (-len(s), s))
    n = len(input_str)
    memo: dict[int, Optional[List[str]]] = {n: []}

    for i in range(n - 1, -1, -1):
        best: Optional[List[str]] = None
        for sym in ordered_syms:
            if input_str.startswith(sym, i) and (i + len(sym)) in memo and memo[i + len(sym)] is not None:
                best = [sym] + memo[i + len(sym)]  # type: ignore[operator]
                break
        memo[i] = best

    if memo[0] is not None:
        return memo[0], None

    alpha_str = ", ".join(sorted(alphabet_set))
    return [], f"Input '{input_str}' contains invalid symbol(s) not in alphabet {{{alpha_str}}}"


def simulate_dfa(dfa: DFAModel, input_str: str, tokens: Optional[List[str]] = None) -> ExecutionResult:
    if tokens is None:
        parsed_tokens, err = tokenize_input(input_str, dfa.alphabet)
        if err:
            return ExecutionResult(
                accepted=False,
                path=[dfa.start_state],
                error=err
            )
    else:
        parsed_tokens = tokens

    current = dfa.start_state
    path = [current]

    for sym in parsed_tokens:
        trans = dfa.transitions.get(current, {})
        nxt = trans.get(sym)
        if not nxt:
            return ExecutionResult(
                accepted=False,
                path=path,
                error=f"No transition defined from state '{current}' on input '{sym}'"
            )
        current = nxt
        path.append(current)

    is_accepted = current in dfa.accept_states
    return ExecutionResult(
        accepted=is_accepted,
        path=path,
        error=None
    )


def run_simulation(original_dfa: DFAModel, minimal_dfa: Optional[DFAModel], input_str: str) -> SimulateResponse:
    tokens, alphabet_error = tokenize_input(input_str, original_dfa.alphabet)

    if alphabet_error:
        return SimulateResponse(
            input_string=input_str,
            tokens=[],
            is_valid_alphabet=False,
            alphabet_error=alphabet_error,
            original_result=ExecutionResult(accepted=False, path=[original_dfa.start_state], error="Invalid alphabet symbol"),
            minimized_result=None,
            agreement=False
        )

    orig_result = simulate_dfa(original_dfa, input_str, tokens=tokens)
    min_result = simulate_dfa(minimal_dfa, input_str, tokens=tokens) if minimal_dfa else None

    agreement = (orig_result.accepted == min_result.accepted) if min_result else True

    return SimulateResponse(
        input_string=input_str,
        tokens=tokens,
        is_valid_alphabet=True,
        alphabet_error=None,
        original_result=orig_result,
        minimized_result=min_result,
        agreement=agreement
    )
