"""Generate the original synthetic Rend CSVs without reading any measurements."""

import csv
from math import sqrt
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "examples" / "data"
HEADER = ("TestType", "Tag", "Stretch_1", "Stretch_2", "Stretch_3", "Stress_1", "Stress_2")


def samples(start, stop, count):
    return (start + (stop - start) * i / (count - 1) for i in range(count))


def fiber_weights(dispersions):
    # Diagonals of H_i = kappa_i I + (1 - 3 kappa_i) a_i ⊗ a_i.
    return tuple(
        tuple(kappa + (1 - 3 * kappa) * (axis == direction) for axis in range(3))
        for direction, kappa in enumerate(dispersions)
    )


def biaxial(paths, count, shear_modulus, fibers, dispersions=(0.0, 0.0, 0.0)):
    # W = mu/2 * (I1 - 3) + sum(k_i/4 * (H_i:C - 1)^2).
    weights = fiber_weights(dispersions)
    axis_weights = tuple(zip(*weights, strict=True))
    for tag, extension_1, extension_2 in paths:
        for t in samples(0.0, 1.0, count):
            l1, l2 = 1 + t * extension_1, 1 + t * extension_2
            l3 = 1 / (l1 * l2)
            stretches = (l1, l2, l3)
            strains = tuple(stretch**2 - 1 for stretch in stretches)
            fiber_terms = [
                k * sum(weight * strain for weight, strain in zip(diagonal, strains, strict=True))
                for k, diagonal in zip(fibers, weights, strict=True)
            ]
            axis_terms = [
                sum(term * weight for term, weight in zip(fiber_terms, diagonal, strict=True))
                for diagonal in axis_weights
            ]
            elastic = [
                (shear_modulus + term) * stretch
                for stretch, term in zip(stretches, axis_terms, strict=True)
            ]
            pressure = elastic[2] * l3  # P33 = 0 on the thickness face.
            yield "biaxial", tag, l1, l2, "", elastic[0] - pressure / l1, elastic[1] - pressure / l2


def fiber_composite():
    shear_modulus = 1.8  # kPa
    fibers = (8.0, 5.0, 2.0)
    dispersions = (0.05, 0.15, 0.10)
    paths = (
        ("1:1", 0.12, 0.12),
        ("1:0.75", 0.12, 0.09),
        ("0.75:1", 0.09, 0.12),
        ("1:0.5", 0.12, 0.06),
        ("0.5:1", 0.06, 0.12),
    )
    yield from biaxial(paths, 17, shear_modulus, fibers, dispersions)
    # In F = I + gamma * e_i ⊗ e_j, each H:C - 1 is gamma² times its jth weight.
    shear_coefficients = tuple(
        sum(k * weight**2 for k, weight in zip(fibers, diagonal, strict=True))
        for diagonal in zip(*fiber_weights(dispersions), strict=True)
    )
    for tag, column in (("fs", 1), ("fn", 2), ("sf", 0), ("sn", 2), ("nf", 0), ("ns", 1)):
        for gamma in samples(-0.45, 0.45, 19):
            stress = (shear_modulus + shear_coefficients[column] * gamma**2) * gamma
            yield "shear", tag, gamma, "", "", stress, ""


def reinforced_membrane():
    paths = (
        ("0.5:1", 0.12, 0.24),
        ("1:0.5", 0.24, 0.12),
        ("1:1", 0.24, 0.24),
        ("1:0", 0.24, 0.0),
        ("0:1", 0.0, 0.24),
    )
    yield from biaxial(paths, 61, 0.075, (0.0, 0.65, 0.0))  # MPa


def foam(shear_modulus, volumetric_modulus):
    # W = mu/2 * (I1 - 3 - 2 log J) + kappa/2 * (J - 1)^2.
    # Solve P22 = P33 = 0 for the common lateral stretch squared.
    for tag, end in (("tension", 1.28), ("compression", 0.48)):
        for axial in samples(1.0, end, 81):
            a = volumetric_modulus * axial**2
            b = shear_modulus - volumetric_modulus * axial
            lateral_squared = 2 * shear_modulus / (b + sqrt(b**2 + 4 * a * shear_modulus))
            lateral = sqrt(lateral_squared)
            stress = shear_modulus * (axial - lateral_squared / axial)
            yield "uniaxial", tag, axial, lateral, lateral, stress, ""


def write_csv(name, rows):
    with (DATA / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for row in rows:
            writer.writerow(f"{value:.12g}" if isinstance(value, float) else value for value in row)


if __name__ == "__main__":
    write_csv("fiber_composit.csv", fiber_composite())
    write_csv("reinforced_membran.csv", reinforced_membrane())
    write_csv("foam.csv", foam(0.18, 0.26))
    write_csv("foam_mid.csv", foam(0.11, 0.38))
