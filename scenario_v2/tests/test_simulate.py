import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scenario_v2 import config
from scenario_v2.simulate import base, distribution, role, variable
from scenario_v2.simulate.base import N_REF, REF_SEED, sigmoid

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


def test_role_matches_old_code():
    d = OLD / "role_scenario"
    if not (d / "simulation.py").exists():
        pytest.skip("không còn role_scenario cũ")
    sys.path.insert(0, str(d))
    old = __import__("simulation")
    for name in role.SCENARIOS:
        assert role.params(name) == {**old.BASE_PARAMS, **old.SCENARIOS[name]["params"]}
        assert role.observed(name) == old.SCENARIOS[name]["observed"]
        assert {k: v["adjust"] for k, v in old.SCENARIOS[name]["strategies"].items()} == role.analyses(name)
        new = role.generate(name, 300, 11)
        ref = old.RoleSimulation(name).generate(300, seed=11)
        pd.testing.assert_frame_equal(new[ref.columns], ref)
    assert {k: v for k, v in old.SWEEPS.items()} == role.SWEEPS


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
