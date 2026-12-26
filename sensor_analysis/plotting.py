"""Programmatic scientific figures using audited observations and computed metrics."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from .data import NOMINAL_SONAR_MIN_CM, load_verified

SENSORS = (
    ("rotary_potentiometer", "Rotary", "angle_deg", "°", "Angle (°)"),
    ("ultrasonic_distance_sensor", "Ultrasonic", "distance_cm", "cm", "Distance (cm)"),
    ("piezoresistive_sensor", "Beam", "beam_position_cm", "cm", "Displacement (cm)"),
)
NAMES = ["Rotary potentiometer", "Ultrasonic distance", "Piezoresistive beam"]
VI = "recorded_vi"
OLS = "ols_all"
RESTRICTED = ("ols_without_180_sensitivity", "ols_20_to_70_sensitivity")
NAVY, TEAL, ORANGE, INK, GREY = "#183C55", "#007D79", "#B65A1E", "#253541", "#8C98A1"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 10,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": GREY,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "grid.color": "#E2E8EC",
        "grid.linewidth": 0.65,
        "pdf.fonttype": 42,
        "figure.facecolor": "white",
    }
)


def save(fig, name: str, directory: Path, formats=("pdf", "png")) -> None:
    for extension in formats:
        fig.savefig(
            directory / f"{name}.{extension}",
            dpi=300,
            bbox_inches="tight",
            pad_inches=0.06,
        )
    plt.close(fig)


def prep(ax, xlabel, ylabel, title):
    ax.set(xlabel=xlabel, ylabel=ylabel, title=title)
    ax.grid(axis="y")
    ax.set_axisbelow(True)


def make_figures(datasets, lookup, residuals, sens, val, directory: Path) -> None:
    # The report figures deliberately re-layout the Phase II plots at the
    # actual printed width; no experimental values or model fits are changed.
    fig, axes = plt.subplots(1, 3, figsize=(7.8, 2.8))
    fig.subplots_adjust(left=0.085, right=0.98, bottom=0.22, top=0.77, wspace=0.50)
    for ax, (sensor, _, _, _, ylabel), name in zip(axes, SENSORS, NAMES):
        d = np.array(datasets[sensor], dtype=float)
        v = np.linspace(d[:, 0].min(), d[:, 0].max(), 100)
        for mod, colour, ls in [(VI, ORANGE, "--"), (OLS, TEAL, "-")]:
            r = lookup[sensor, mod]
            ax.plot(
                v,
                float(r["slope"]) * v + float(r["intercept"]),
                color=colour,
                ls=ls,
                lw=1.5,
            )
        ax.scatter(d[:, 0], d[:, 1], s=30, color=NAVY, zorder=3)
        prep(ax, "Output (V)", ylabel, name)
    fig.legend(
        handles=[
            Line2D(
                [], [], color=NAVY, marker="o", linestyle="None", label="Recorded pairs"
            ),
            Line2D([], [], color=ORANGE, ls="--", label="Recorded VI"),
            Line2D([], [], color=TEAL, label="All-row OLS"),
        ],
        loc="upper center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 1.01),
    )
    save(fig, "01_calibration", directory)

    fig, axes = plt.subplots(1, 3, figsize=(7.8, 2.8))
    fig.subplots_adjust(left=0.09, right=0.98, bottom=0.22, top=0.77, wspace=0.56)
    for ax, (sensor, _, _, unit, xlabel), name in zip(axes, SENSORS, NAMES):
        for mod, colour, marker in [(VI, ORANGE, "s"), (OLS, TEAL, "o")]:
            sub = [r for r in residuals if r["sensor"] == sensor and r["model"] == mod]
            ax.scatter(
                [float(r["reference_value"]) for r in sub],
                [float(r["residual"]) for r in sub],
                s=34,
                color=colour,
                marker=marker,
                alpha=0.85,
                zorder=3,
            )
        ax.axhline(0, color=GREY, ls=":", lw=1)
        prep(ax, xlabel, f"Residual ({unit})", name)
    fig.legend(
        handles=[
            Line2D(
                [], [], marker="s", linestyle="None", color=ORANGE, label="Recorded VI"
            ),
            Line2D(
                [], [], marker="o", linestyle="None", color=TEAL, label="All-row OLS"
            ),
        ],
        loc="upper center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, 1.01),
    )
    save(fig, "02_residuals", directory)

    for mobile in (False, True):
        fig, axes = (
            plt.subplots(2, 1, figsize=(5.4, 6.6))
            if mobile
            else plt.subplots(1, 2, figsize=(7.8, 3.4))
        )
        if mobile:
            fig.subplots_adjust(
                left=0.14, right=0.97, bottom=0.08, top=0.80, hspace=0.45
            )
        else:
            fig.subplots_adjust(
                left=0.095, right=0.98, bottom=0.17, top=0.72, wspace=0.36
            )
        for j, (ax, (sensor, _, _, _, ylabel)) in enumerate(zip(axes, SENSORS[:2])):
            d = np.array(datasets[sensor], dtype=float)
            idx = len(d) - 1 if j == 0 else 0
            mask = np.arange(len(d)) != idx
            for model, colour, ls, dp in [
                (OLS, NAVY, "--", d),
                (RESTRICTED[j], TEAL, "-", d[mask]),
            ]:
                r = lookup[sensor, model]
                v = np.linspace(dp[:, 0].min(), dp[:, 0].max(), 100)
                ax.plot(
                    v,
                    float(r["slope"]) * v + float(r["intercept"]),
                    color=colour,
                    ls=ls,
                    lw=1.5,
                )
            ax.scatter(d[mask, 0], d[mask, 1], s=30, color=NAVY, zorder=3)
            ax.scatter(
                d[idx, 0],
                d[idx, 1],
                s=55,
                facecolor="none",
                edgecolor=ORANGE,
                lw=1.7,
                zorder=4,
            )
            ax.scatter(
                d[idx, 0],
                float(sens[sensor]["omitted_prediction"]),
                s=35,
                marker="x",
                color=TEAL,
                zorder=4,
            )
            if j == 1:
                ax.axhline(float(NOMINAL_SONAR_MIN_CM), color=ORANGE, ls=":", lw=1)
            prep(
                ax,
                "Output (V)",
                ylabel,
                ["Rotary: 180° endpoint", "Sonar: below nominal minimum"][j],
            )
        fig.legend(
            handles=[
                Line2D(
                    [],
                    [],
                    color=NAVY,
                    marker="o",
                    linestyle="None",
                    label="Recorded pairs",
                ),
                Line2D([], [], color=NAVY, ls="--", label="Full OLS"),
                Line2D([], [], color=TEAL, label="Restricted OLS"),
                Line2D(
                    [],
                    [],
                    marker="o",
                    markerfacecolor="none",
                    linestyle="None",
                    color=ORANGE,
                    label="Sensitivity omission",
                ),
                Line2D(
                    [],
                    [],
                    marker="x",
                    color=TEAL,
                    linestyle="None",
                    label="Restricted prediction",
                ),
                Line2D([], [], color=ORANGE, ls=":", label="Nominal minimum (sonar)"),
            ],
            loc="upper center",
            ncol=2 if mobile else 3,
            frameon=False,
            bbox_to_anchor=(0.5, 0.99),
        )
        save(fig, "03_sensitivity", directory, ("png",) if mobile else ("pdf",))

    fig, axes = plt.subplots(1, 3, figsize=(7.8, 2.7))
    fig.subplots_adjust(left=0.09, right=0.97, bottom=0.24, top=0.88, wspace=0.55)
    for ax, (sensor, _, _, unit, xlabel), name in zip(axes, SENSORS, NAMES):
        rr = sorted(
            (r for r in val if r["sensor"] == sensor),
            key=lambda r: float(r["reference_value"]),
        )
        labels = [r["reference_value"] for r in rr]
        es = [float(r["signed_error"]) for r in rr]
        ax.axhline(0, color=GREY, lw=0.8)
        ax.vlines(range(2), [0] * 2, es, color=NAVY, lw=1.5)
        ax.scatter(range(2), es, color=NAVY, s=32, zorder=3)
        lim = max(abs(x) for x in es)
        lim = max(lim * 1.35, 0.1)
        ax.set_ylim(-lim, lim)
        for i, e in enumerate(es):
            ax.annotate(
                f"{e:+.1f}" if e != 0 else "0.0",
                (i, e),
                xytext=(0, 5 if e >= 0 else -11),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
        ax.set_xlim(-0.35, 1.35)
        ax.set_xticks(range(2), labels)
        prep(ax, xlabel, f"Indication error ({unit})", name)
    save(fig, "04_checks", directory)


def create_figures(snapshot: Path, results: dict, directory: Path) -> None:
    """Render the checked datasets and results; PNG sensitivity layout is mobile-friendly."""
    calibration, _ = load_verified(snapshot)
    datasets = {c.spec.key: list(zip(c.voltage, c.reference)) for c in calibration}
    lookup = {
        (row["sensor"], row["model"]): row for row in results["calibration_metrics"]
    }
    sens = {row["sensor"]: row for row in results["sensitivity_analysis"]}
    directory.mkdir(parents=True, exist_ok=True)
    make_figures(
        datasets,
        lookup,
        results["calibration_residuals"],
        sens,
        results["validation_observations"],
        directory,
    )
