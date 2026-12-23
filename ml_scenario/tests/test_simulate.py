import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml_scenario import config
from ml_scenario.simulate import base, distribution, role, variable
from ml_scenario.simulate.base import N_REF, REF_SEED, sigmoid

OLD = Path(__file__).resolve().parents[2] / "scenario"  # code cũ, test tự skip khi đã xóa


def test_write_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    path = base.write(variable, "T5", 40, R=7, chunk=3)
    df = base.load(variable, "T5", 40)
    assert len(df) == 7 * 40 and sorted(df.rep.unique()) == list(range(7))
    rep3 = variable.generate("T5", 40, config.seed_for("variable", "T5", 40, 3))
    pd.testing.assert_frame_equal(df[df.rep == 3].drop(columns="rep").reset_index(drop=True), rep3, check_dtype=False)
    assert base.write(variable, "T5", 40, R=7) == path            # đã có thì bỏ qua
    base.write(variable, "T5", 40, R=8)                            # khác R => sinh lại, 7 rep đầu không đổi
    df8 = base.load(variable, "T5", 40)
    assert len(df8) == 8 * 40
    pd.testing.assert_frame_equal(df8[df8.rep < 7].reset_index(drop=True), df)


def test_seed_streams_differ():
    s = [config.seed_for("g", "s", 100, 0, k).generate_state(1)[0] for k in range(3)]
    assert len(set(s)) == 3
    assert config.seed_for("g", "s", 100, 1).generate_state(1)[0] != config.seed_for("g", "s", 100, 0).generate_state(1)[0]


@pytest.mark.parametrize("scenario", list(variable.SCENARIOS))
def test_variable_calibration(scenario):
    s = variable.SCENARIOS[scenario]
    X, lin, _, tau = variable._draw(s, N_REF, np.random.default_rng(REF_SEED))
    g0, shift = variable.intercepts(scenario)
    e = sigmoid(g0 + lin + shift * (X["X2"] == 2))
    assert abs(e.mean() - s["target"]) < 1e-3
    assert abs(tau.mean() - variable.TAU) < 0.02
    if s["rare"]:
        assert abs(e[X["X2"] == 2].mean() - s["rare"]) < 1e-3


def test_variable_design_and_balance_columns():
    df = variable.generate("T6", 500, 0)
    assert variable.design(df, "T6", "binned_5").shape == (500, 6)
    assert variable.covariates(df, "T6", "binned_5").shape[1] == 1 + 5
    assert list(variable.omitted(df, "T6", "binned_5")) == ["X2"]
    df = variable.generate("V1", 500, 0)
    assert list(variable.omitted(df, "V1", "S2")) == ["X3"] and variable.omitted(df, "V1", "S3").shape[1] == 0
    df = variable.generate("T4", 500, 0)
    assert list(variable.covariates(df, "T4", "label")) == ["X1", "X2_0", "X2_1", "X2_2", "X2_3"]


def test_distribution_names_roundtrip():
    name = distribution.location(3, 0.25)
    distribution.SCENARIOS.pop(name)
    assert distribution._get(name)["x2"] == ("normal", 3.0, 1.0)


def test_role_scenarios_and_roles():
    assert role.truth("mediator") == 2.0
    assert role.params(role.key("collider", k_a=2, k_y=2))["k_a"] == 2
    roles = role.classify_roles(role.edges("all"))
    assert roles["C1"] == "confounder" and roles["Z"] == "instrument" and roles["P"] == "precision"
    assert roles["M"] == "mediator" and roles["K"].startswith("collider") and roles["K0"] == "collider (M-bias)"
    assert role.recommended_adjustment_set("all") == ["C1", "C2", "P"]


NEW_ROLES = ["omitted_confounder", "multiple_confounder", "correlated_confounder", "opposite_confounder"]


def _separated(edges, a, y, given):
    """d-separation của a và y khi biết given: đồ thị moral của các tổ tiên, bỏ given, không còn đường nối a với y."""
    keep = set().union({a, y}, given, *(role.ancestors(edges, v) for v in (a, y, *given)))
    e = [(s, d) for s, d in edges if d in keep]
    e += [(p, q) for p, c in e for q, c2 in e if c == c2 and p != q]
    links = [(s, d) for s, d in e + [(d, s) for s, d in e] if not {s, d} & set(given)]
    return y not in role.descendants(links, a)


@pytest.mark.parametrize("name", role.SCENARIOS)
def test_role_valid_sets_are_the_backdoor_sets(name):
    edges = [(s, d) for s, d, _ in role.edges(name)]
    back = [(s, d) for s, d in edges if s != "A"]                  # bỏ cạnh đi ra từ A: chỉ còn đường cửa sau
    ok = [k for k, adj in role.analyses(name).items()
          if not set(adj) & role.descendants(edges, "A") and _separated(back, "A", "Y", adj)]
    assert ok == role.valid_sets(name)


def test_role_sets_and_truth_columns():
    assert role.SCENARIOS[1:5] == NEW_ROLES and all(role.truth(s) == 2 for s in role.SCENARIOS)
    assert sum(len(role.analyses(s)) for s in role.SCENARIOS) == 55          # 45 + 10 tập thêm ở commit 63b39bd
    assert sum(len(role.learner_sets(s)) for s in role.SCENARIOS) == 37
    assert role.analyses("multiple_confounder")["3-2"] == ["C1", "C2", "C3", "C6", "C7"] and len(role.OMIT_SETS) == 11
    assert {(s, k) for s in role.SCENARIOS for k in role.analyses(s) if role.has_all_causes(s, k)} == {
        ("confounder", "C1"), ("omitted_confounder", "C1+C2"), ("multiple_confounder", "5-5"), ("correlated_confounder", "C1+C2"),
        ("opposite_confounder", "C1+C2"), ("instrument", "C1+Z"), ("precision", "C1+P"), ("mediator", "C1"), ("collider", "C1"),
        ("m_bias", "V1+V2"), ("m_bias", "V1+V2+K0")}
    df = role.generate("all", 100_000, 0)
    assert role.design(df, "all", "oracle").shape[1] == 1 + 6       # C1, C2, Z, P, V1, V2
    assert (df.Y - df.mu0)[df.A == 0].mean() == pytest.approx(0, abs=0.02)
    assert (df.Y - df.mu0)[df.A == 1].mean() == pytest.approx(2, abs=0.02)


def test_role_correlated_confounders():
    df = role.generate(role.key("correlated_confounder", rho=0.9), 100_000, 0)
    assert df.C2.std() == pytest.approx(1, abs=0.01) and df.C1.corr(df.C2) == pytest.approx(0.9, abs=0.01)


def test_role_sweep_points_parse_back():
    for name, (_, pts) in role.SWEEPS.items():
        for _, ov in pts:
            assert role.params(role.key(name, **ov)) == pytest.approx({**role.params(name), **ov}, nan_ok=True)
    weak = role.params(role.key("multiple_confounder", **role.SWEEPS["multiple_confounder"][1][3][1]))
    assert weak["g_c10"] == pytest.approx(0.45 * weak["g_c1"]) and weak["b_c10"] == pytest.approx(0.45 * weak["b_c1"])


def test_role_bias_follows_the_product_formula():
    """B(s) = (tổng g_j b_j các biến bị bỏ) * E[e(1-e)] / (ē(1-ē)) khi không hiệu chỉnh gì; ē = 1/2 vì g0 = 0."""
    for name, gb in (("confounder", 1.0), ("multiple_confounder", 5 * 0.45 + 5 * 0.0045), ("opposite_confounder", 0.0)):
        df = role.generate(name, 400_000, 1)
        naive = df.Y[df.A == 1].mean() - df.Y[df.A == 0].mean() - 2
        assert naive == pytest.approx(gb * (df.e * (1 - df.e)).mean() / 0.25, abs=0.015)


def test_role_matches_old_code():
    d = OLD / "role_scenario"
    if not (d / "simulation.py").exists():
        pytest.skip("không còn role_scenario cũ")
    sys.path.insert(0, str(d))
    old = __import__("simulation")
    assert [s for s in role.SCENARIOS if s not in NEW_ROLES] == list(old.SCENARIOS)
    for name in old.SCENARIOS:
        assert {k: role.params(name)[k] for k in old.BASE_PARAMS} == {**old.BASE_PARAMS, **old.SCENARIOS[name]["params"]}
        assert role.observed(name) == old.SCENARIOS[name]["observed"]
        sets = {k: v["adjust"] for k, v in old.SCENARIOS[name]["strategies"].items()}
        assert {k: role.analyses(name)[k] for k in sets} == sets          # giữ mọi tập cũ; tập mới được thêm vào
        new = role.generate(name, 300, 11)
        ref = old.RoleSimulation(name).generate(300, seed=11)
        pd.testing.assert_frame_equal(new[ref.columns], ref)
    assert {k: role.SWEEPS[k] for k in old.SWEEPS} == old.SWEEPS


def test_distribution_matches_old_code():
    d = OLD / "distribution_scenario"
    if not (d / "module" / "distribution.py").exists():
        pytest.skip("không còn distribution_scenario cũ")
    sys.path.insert(0, str(d))
    old = __import__("module.distribution", fromlist=["Simulation"])
    for name in distribution.SHAPE:
        ref = old.Simulation(name).generate(300, seed=5)
        new = distribution.generate(name, 300, 5)
        assert distribution.gamma0(name) == pytest.approx(old.Simulation(name).gamma0, abs=1e-12)
        pd.testing.assert_frame_equal(new[["X1", "X2", "A", "e", "Y"]], ref[["X1", "X2", "A", "e", "Y"]])
