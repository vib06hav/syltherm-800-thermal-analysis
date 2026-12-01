"""Lumped, fixed-mass sensible-heat estimate; this is not a Fluent result."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import quad, solve_ivp
import yaml

ROOT = Path(__file__).resolve().parents[1]
cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
g = json.loads((ROOT / "geometry" / "prepared_metadata.json").read_text())
data = np.genfromtxt(ROOT / "materials" / "syltherm_800_saturated_liquid.csv", delimiter=",", names=True)
t0 = cfg["thermal"]["initial_temperature_K"]
ta = cfg["thermal"]["ambient_temperature_K"]
area = g["external_area_mm2"] * 1e-6
mo = g["oil"]["volume_mm3"] * 1e-9 * np.interp(t0 - 273.15, data["temperature_C"], data["density_kg_m3"])
mc = g["copper"]["volume_mm3"] * 1e-9 * 8933.0
D = cfg["geometry"]["expected_outer_diameter_m"]

def oil_cp(T):
    return float(np.interp(T - 273.15, data["temperature_C"], data["cp_J_kg_K"]))

def copper_cp(T):
    x = T / 1000.0
    return (17.72891 + 28.09870*x - 31.25289*x*x + 13.97243*x**3 + 0.068611/x**2) / 0.063546

def h_air(T):
    film = (T + ta) / 2
    k = float(np.interp(film, [300, 400, 500], [0.0264, 0.0335, 0.0399]))
    cp = float(np.interp(film, [300, 500], [29.15, 29.83])) / 0.028965
    mu = 1.716e-5 * (film/273.15)**1.5 * (273.15+110.4)/(film+110.4)
    rho = cfg["thermal"]["ambient_pressure_Pa"]/(287.05*film)
    nu = mu/rho
    alpha = k/(rho*cp)
    pr = nu/alpha
    ra = 9.80665 * max(T-ta, 0) * D**3/(film*nu*alpha)
    Nu = (0.6 + 0.387*ra**(1/6)/(1+(0.559/pr)**(9/16))**(8/27))**2
    return Nu*k/D, ra

def solve(eps):
    def rhs(time, state):
        T, qout = state
        h, _ = h_air(T)
        loss = area * (h*(T-ta) + eps*5.670374419e-8*(T**4-ta**4))
        return [-loss/(mo*oil_cp(T)+mc*copper_cp(T)), loss]
    times = np.arange(0, cfg["thermal"]["duration_s"] + 1, cfg["thermal"]["output_interval_s"])
    sol = solve_ivp(rhs, (0, times[-1]), [t0, 0], t_eval=times, rtol=1e-9, atol=1e-8, max_step=30)
    assert sol.success and len(sol.t) == 121 and np.all(np.diff(sol.y[0]) <= 1e-6)
    return sol

def energy(T):
    # Integrate through table knots so piecewise-linear cp is handled exactly.
    points = data["temperature_C"] + 273.15
    return quad(lambda x: mo*oil_cp(x)+mc*copper_cp(x), ta, T,
                points=[p for p in points if ta < p < T], epsabs=1e-5)[0]

if __name__ == "__main__":
    base_eps = cfg["thermal"]["emissivity_assumption"]
    cases = {eps: solve(eps) for eps in [base_eps] + cfg["thermal"]["emissivity_sensitivity"]}
    initial_energy = energy(t0)
    base = cases[base_eps]
    err = abs(initial_energy - energy(base.y[0,-1]) - base.y[1,-1]) / initial_energy
    assert err < 1e-5, f"Energy residual {err}"
    with (ROOT / "results" / "analytical_baseline.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time_s", "temperature_C", "drop_C", "retained_energy_J", "retained_fraction", "cumulative_heat_loss_J"])
        for t, T, loss in zip(base.t, *base.y):
            e = energy(T)
            writer.writerow([int(t), T-273.15, t0-T, e, e/initial_energy, loss])
    fig, ax = plt.subplots(figsize=(7.3, 4.5), constrained_layout=True)
    for eps, sol in cases.items():
        ax.plot(sol.t/3600, sol.y[0]-273.15, label=f"emissivity {eps:g}", linewidth=2 if eps == base_eps else 1.2)
    ax.axhline(ta-273.15, color="black", linestyle=":", linewidth=1, label="ambient")
    ax.set(xlabel="Time (hours)", ylabel="Lumped temperature (°C)", title="Analytical baseline: emissivity sensitivity")
    ax.grid(alpha=.25); ax.legend(); fig.savefig(ROOT / "results" / "analytical_baseline.png", dpi=220)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(7.3, 4.5), constrained_layout=True)
    ax.plot(base.t/3600, t0-base.y[0], color="#ae3c22", linewidth=2)
    ax.set(xlabel="Time (hours)", ylabel="Temperature drop (°C)", title="Analytical baseline: temperature drop")
    ax.grid(alpha=.25); fig.savefig(ROOT / "results" / "analytical_temperature_drop.png", dpi=220); plt.close(fig)
    summary = {"oil_mass_kg_fixed": mo, "copper_mass_kg": mc, "external_area_m2": area,
               "initial_stored_energy_J_above_ambient": initial_energy, "energy_balance_relative_residual": err,
               "initial_h_W_m2K": h_air(t0)[0], "initial_Ra": h_air(t0)[1],
               "cases": {str(e): {"temperature_C_at_10h": float(s.y[0,-1]-273.15),
                                  "retained_fraction_at_10h": energy(s.y[0,-1])/initial_energy} for e,s in cases.items()}}
    (ROOT / "results" / "analytical_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
