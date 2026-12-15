#!/usr/bin/env python3
"""Write the ideal RF kick from the classical RK4 quadrature."""
import math
from pathlib import Path

C = 299792458.0
REST_MEV = 0.51099895
DT = 1e-10
U0 = 2.5
EDGE = 0.014

phase = 2 * math.pi * 100e6 * DT
impulse = 10 * C * DT / REST_MEV


def midpoint_z(u):
    return 0.5 * C * DT * u / math.hypot(1, u)


if __name__ == "__main__":
    assert midpoint_z(U0) < EDGE < midpoint_z(U0 + impulse / 2)
    uz = U0 + impulse * (1 + 4 * math.cos(phase / 2) + math.cos(phase)) / 6
    energy = REST_MEV * (math.hypot(1, uz) - 1)
    columns = ("t", "numParticles", "charge", "ref_pz", "energy", "rms_ps", "rms_px", "rms_py")
    values = (DT * 1e9, 4, -4e-12, uz, energy, 0.0, 0.0, 0.0)
    path = Path(__file__).resolve().parent / "reference/RK4-CenteredCavityBoundary.stat"
    with path.open("w") as output:
        output.write("SDDS1\n")
        for column in columns:
            output.write(f"&column\n    name={column},\n    type=double\n&end\n")
        output.write("&data\n    mode=ascii,\n    no_row_counts=1\n&end\n")
        output.write("\t".join(f"{value:.16e}" for value in values) + "\n")
