import pytest
from backend.app.main import validate_endpoint, minimize_endpoint, simulate_endpoint, health_check
from backend.app.models import DFAModel, ValidationRequest, MinimizeRequest, SimulateRequest

TEXTBOOK_DFA = DFAModel(
    states=["A", "B", "C", "D", "E", "F"],
    alphabet=["0", "1"],
    start_state="A",
    accept_states=["C", "D"],
    transitions={
        "A": {"0": "B", "1": "C"},
        "B": {"0": "A", "1": "D"},
        "C": {"0": "E", "1": "E"},
        "D": {"0": "F", "1": "E"},
        "E": {"0": "E", "1": "F"},
        "F": {"0": "F", "1": "F"}
    }
)

ALREADY_MINIMAL_DFA = DFAModel(
    states=["q0", "q1"],
    alphabet=["0", "1"],
    start_state="q0",
    accept_states=["q1"],
    transitions={
        "q0": {"0": "q1", "1": "q0"},
        "q1": {"0": "q0", "1": "q1"}
    }
)

UNREACHABLE_DFA = DFAModel(
    states=["q0", "q1", "u1", "u2"],
    alphabet=["0", "1"],
    start_state="q0",
    accept_states=["q1", "u2"],
    transitions={
        "q0": {"0": "q1", "1": "q0"},
        "q1": {"0": "q1", "1": "q0"},
        "u1": {"0": "u2", "1": "q0"},
        "u2": {"0": "u1", "1": "u2"}
    }
)

SINGLE_STATE_DFA = DFAModel(
    states=["q0"],
    alphabet=["0", "1"],
    start_state="q0",
    accept_states=["q0"],
    transitions={
        "q0": {"0": "q0", "1": "q0"}
    }
)

ALL_ACCEPT_DFA = DFAModel(
    states=["s1", "s2", "s3"],
    alphabet=["a", "b"],
    start_state="s1",
    accept_states=["s1", "s2", "s3"],
    transitions={
        "s1": {"a": "s2", "b": "s3"},
        "s2": {"a": "s3", "b": "s1"},
        "s3": {"a": "s1", "b": "s2"}
    }
)

NO_ACCEPT_DFA = DFAModel(
    states=["r1", "r2"],
    alphabet=["0", "1"],
    start_state="r1",
    accept_states=[],
    transitions={
        "r1": {"0": "r2", "1": "r1"},
        "r2": {"0": "r1", "1": "r2"}
    }
)


def test_health():
    res = health_check()
    assert res["status"] == "ok"


def test_validation():
    # Valid DFA
    res = validate_endpoint(ValidationRequest(dfa=TEXTBOOK_DFA))
    assert res.is_valid is True
    assert res.is_complete is True
    assert len(res.missing_transitions) == 0

    # Incomplete DFA
    incomplete = DFAModel(
        states=TEXTBOOK_DFA.states,
        alphabet=TEXTBOOK_DFA.alphabet,
        start_state=TEXTBOOK_DFA.start_state,
        accept_states=TEXTBOOK_DFA.accept_states,
        transitions={"A": {"0": "B"}}
    )
    res_inc = validate_endpoint(ValidationRequest(dfa=incomplete))
    assert res_inc.is_complete is False
    assert len(res_inc.missing_transitions) > 0


def test_minimize_textbook_table_filling_and_moore():
    # Table-Filling (Myhill-Nerode)
    res_tf = minimize_endpoint(MinimizeRequest(dfa=TEXTBOOK_DFA, algorithm="table_filling"))
    assert len(res_tf.minimal_dfa.states) == 3
    assert res_tf.state_mapping["A"] == res_tf.state_mapping["B"]
    assert res_tf.state_mapping["C"] == res_tf.state_mapping["D"]
    assert res_tf.state_mapping["E"] == res_tf.state_mapping["F"]

    # Moore
    res_m = minimize_endpoint(MinimizeRequest(dfa=TEXTBOOK_DFA, algorithm="moore"))
    assert len(res_m.minimal_dfa.states) == 3
    assert res_m.state_mapping["A"] == res_m.state_mapping["B"]
    assert res_m.state_mapping["C"] == res_m.state_mapping["D"]
    assert res_m.state_mapping["E"] == res_m.state_mapping["F"]

    # Both Table-Filling and Moore produce identical minimal quotient state equivalence
    assert res_tf.minimal_dfa.states == res_m.minimal_dfa.states


def test_minimize_already_minimal():
    res = minimize_endpoint(MinimizeRequest(dfa=ALREADY_MINIMAL_DFA, algorithm="table_filling"))
    assert len(res.minimal_dfa.states) == 2
    assert res.is_already_minimal is True


def test_minimize_unreachable_removal():
    res = minimize_endpoint(MinimizeRequest(dfa=UNREACHABLE_DFA, algorithm="table_filling"))
    assert set(res.unreachable_states) == {"u1", "u2"}
    assert "u1" not in res.pruned_dfa.states
    assert "u2" not in res.pruned_dfa.states


def test_edge_cases():
    # Single-state DFA
    res_single = minimize_endpoint(MinimizeRequest(dfa=SINGLE_STATE_DFA, algorithm="table_filling"))
    assert len(res_single.minimal_dfa.states) == 1

    # All-accept DFA merges into 1
    res_all = minimize_endpoint(MinimizeRequest(dfa=ALL_ACCEPT_DFA, algorithm="moore"))
    assert len(res_all.minimal_dfa.states) == 1

    # No-accept DFA merges into 1
    res_none = minimize_endpoint(MinimizeRequest(dfa=NO_ACCEPT_DFA, algorithm="table_filling"))
    assert len(res_none.minimal_dfa.states) == 1


def test_simulate_endpoint():
    min_res = minimize_endpoint(MinimizeRequest(dfa=TEXTBOOK_DFA, algorithm="table_filling"))
    min_dfa = min_res.minimal_dfa

    # Valid string accepted: 01 (A -> B -> D)
    res = simulate_endpoint(SimulateRequest(
        original_dfa=TEXTBOOK_DFA,
        minimal_dfa=min_dfa,
        input_string="01"
    ))
    assert res.is_valid_alphabet is True
    assert res.original_result.accepted is True
    assert res.minimized_result.accepted is True
    assert res.agreement is True

    # Empty string (ε) test: A is not accept state
    res_empty = simulate_endpoint(SimulateRequest(
        original_dfa=TEXTBOOK_DFA,
        minimal_dfa=min_dfa,
        input_string=""
    ))
    assert res_empty.original_result.accepted is False
    assert res_empty.agreement is True

    # Invalid alphabet character (e.g. '2')
    res_invalid = simulate_endpoint(SimulateRequest(
        original_dfa=TEXTBOOK_DFA,
        minimal_dfa=min_dfa,
        input_string="0120"
    ))
    assert res_invalid.is_valid_alphabet is False
    assert "Invalid symbol" in res_invalid.alphabet_error


def test_arbitrary_symbols_and_large_alphabet():
    # 10 mixed symbols: letters, digits, and special characters (including LaTeX-sensitive symbols)
    alphabet = ["a", "Z", "0", "9", "$", "#", "+", "*", "_", ","]
    transitions = {
        "q0": {sym: ("q2" if sym in ["$", "#"] else ("q3" if sym == "+" else "q1")) for sym in alphabet},
        "q1": {sym: ("q2" if sym in ["$", "#"] else ("q3" if sym == "+" else "q0")) for sym in alphabet},
        "q2": {sym: "q2" for sym in alphabet},
        # q3 is reachable via '+' and transitions to q0 on $/# so it is distinguished from q0/q1 on $ or #
        "q3": {sym: ("q0" if sym in ["$", "#"] else "q1") for sym in alphabet},
    }
    dfa = DFAModel(
        states=["q0", "q1", "q2", "q3"],
        alphabet=alphabet,
        start_state="q0",
        accept_states=["q2"],
        transitions=transitions,
    )

    val = validate_endpoint(ValidationRequest(dfa=dfa))
    assert val.is_valid is True
    assert val.is_complete is True

    # q0 and q1 are equivalent; q2 and q3 are distinct -> minimal DFA has 3 states
    res_tf = minimize_endpoint(MinimizeRequest(dfa=dfa, algorithm="table_filling"))
    res_m = minimize_endpoint(MinimizeRequest(dfa=dfa, algorithm="moore"))
    assert len(res_tf.minimal_dfa.states) == 3
    assert len(res_m.minimal_dfa.states) == 3
    assert res_tf.state_mapping["q0"] == res_tf.state_mapping["q1"]
    assert res_tf.state_mapping["q0"] != res_tf.state_mapping["q3"]

    # Ensure LaTeX special chars in notation were escaped (e.g. \# or \$)
    notations = [step.notation or "" for step in res_tf.trace]
    assert any(r"\#" in n or r"\$" in n for n in notations)

    # Simulate mixed letters, digits, and special symbols
    sim = simulate_endpoint(SimulateRequest(
        original_dfa=dfa,
        minimal_dfa=res_tf.minimal_dfa,
        input_string="aZ09+*,_$"
    ))
    assert sim.is_valid_alphabet is True
    assert sim.tokens == ["a", "Z", "0", "9", "+", "*", ",", "_", "$"]
    assert sim.original_result.accepted is True
    assert sim.minimized_result.accepted is True
    assert sim.agreement is True


def test_multi_char_symbols_simulation():
    dfa = DFAModel(
        states=["s0", "s1", "s2"],
        alphabet=["id", "+", "num"],
        start_state="s0",
        accept_states=["s2"],
        transitions={
            "s0": {"id": "s1", "+": "s0", "num": "s1"},
            "s1": {"id": "s1", "+": "s2", "num": "s1"},
            "s2": {"id": "s2", "+": "s2", "num": "s2"},
        },
    )
    res_m = minimize_endpoint(MinimizeRequest(dfa=dfa, algorithm="moore"))
    assert len(res_m.minimal_dfa.states) == 3

    sim_concat = simulate_endpoint(SimulateRequest(
        original_dfa=dfa,
        minimal_dfa=res_m.minimal_dfa,
        input_string="id+num"
    ))
    assert sim_concat.is_valid_alphabet is True
    assert sim_concat.tokens == ["id", "+", "num"]
    assert sim_concat.original_result.accepted is True
    assert sim_concat.agreement is True

    sim_spaced = simulate_endpoint(SimulateRequest(
        original_dfa=dfa,
        minimal_dfa=res_m.minimal_dfa,
        input_string="id + num"
    ))
    assert sim_spaced.is_valid_alphabet is True
    assert sim_spaced.tokens == ["id", "+", "num"]
    assert sim_spaced.original_result.accepted is True
    assert sim_spaced.agreement is True
