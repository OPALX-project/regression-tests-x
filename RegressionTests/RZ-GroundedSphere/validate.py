#!/usr/bin/env python3
"""Generate and check the analytic, short-time grounded-sphere reference."""

import argparse
from hashlib import md5
from itertools import product
import math
from pathlib import Path
import re
from statistics import fmean, pstdev

ROOT = Path(__file__).resolve().parent
NAME = "RZ-GroundedSphere"
N, STEPS = 4096, 8
DT, RADIUS, CENTER, CHARGE = 1e-12, .010, .011, -2e-9
C, E, ME, EPS0 = 299792458., 1.602176634e-19, 9.1093837139e-31, 8.8541878188e-12
BETA = .001
U = BETA / math.sqrt(1 - BETA**2)
COLUMNS = ("t", "numParticles", "charge", "mean_s",
           "rms_x", "rms_y", "rms_s", "rms_px", "rms_py", "rms_ps")
REL_TOL = 0.03


def radical_inverse(index, base):
    value = 0.
    weight = 1. / base
    while index:
        index, digit = divmod(index, base)
        value += digit * weight
        weight /= base
    return value


def write_launch(path):
    with path.open("w") as out:
        out.write(f"{N}\nx y z px py pz\n")
        signs = tuple(product((-1, 1), repeat=3))
        for index in range(1, N // len(signs) + 1):
            radius = RADIUS * radical_inverse(index, 2)**.2
            mu = radical_inverse(index, 3)
            phi = math.pi/2 * radical_inverse(index, 5)
            xy = radius * math.sqrt(1 - mu*mu)
            for sx, sy, sz in signs:
                x, y, z = sx*xy*math.cos(phi), sy*xy*math.sin(phi), CENTER+sz*radius*mu
                out.write(f"{x:.12e} {y:.12e} {z:.12e} 0 0 {U:.16g}\n")


def launch_moments(path):
    positions = []
    accelerations = []
    scale = E * abs(CHARGE) / (4*math.pi*EPS0*ME)
    with path.open() as source:
        next(source)
        next(source)
        for line in source:
            x, y, z, *_ = map(float, line.split())
            offset = x, y, z - CENTER
            image = x, y, z + CENTER
            strength = sum(component**2 for component in offset)/RADIUS**5
            inverse_cube = sum(component**2 for component in image)**-1.5
            positions.append(offset)
            accelerations.append(tuple(scale*(strength*r-inverse_cube*s)
                                       for r,s in zip(offset,image)))
    if len(positions) != N:
        raise ValueError(f"{path}: expected {N} particles")
    return list(zip(*positions)), list(zip(*accelerations))


def reference_rows(positions, acceleration):
    centroid_acceleration = fmean(acceleration[2])
    for step in range(1, STEPS+1):
        time = step*DT
        displacement_factor = time*time/2
        sizes = [pstdev(r + displacement_factor*a for r,a in zip(plane, force))
                 for plane,force in zip(positions,acceleration)]
        momenta = [pstdev(force)*time/C for force in acceleration]
        yield (time*1e9, N, CHARGE, centroid_acceleration*displacement_factor, *sizes, *momenta)


def generate():
    launch = ROOT/"launch.dist"
    write_launch(launch)
    reference = ROOT/"reference"/f"{NAME}.stat"
    with reference.open("w") as out:
        out.write("SDDS1\n")
        for column in COLUMNS:
            out.write(f"&column\n    name={column},\n    type=double\n&end\n")
        out.write("&data\n    mode=ascii,\n    no_row_counts=1\n&end\n")
        for row in reference_rows(*launch_moments(launch)):
            out.write(" ".join(f"{value:.14e}" for value in row)+"\n")
    digest = md5(reference.read_bytes()).hexdigest()
    reference.with_suffix(".stat.md5").write_text(f"{digest}  {reference.name}\n")


def read_stat(path):
    header, data = path.read_text().split("&data", 1)
    descriptor, body = data.split("&end", 1)
    if not re.search(r"no_row_counts\s*=\s*1", descriptor):
        raise ValueError(f"{path}: expected uncounted ASCII SDDS rows")
    names = re.findall(r'&column\s+name\s*=\s*"?([^,"\s]+)', header)
    parameters = len(re.findall(r"&parameter\b", header))
    lines = [line for line in body.splitlines() if line.strip() and not line.lstrip().startswith("!")]
    rows = []
    for line in lines[parameters:]:
        values = list(map(float,line.split()))
        if len(values) != len(names) or not all(map(math.isfinite, values)):
            raise ValueError(f"{path}: malformed or nonfinite SDDS row")
        rows.append(dict(zip(names,values)))
    return rows


def validate(path):
    actual = read_stat(path)
    expected = read_stat(ROOT/"reference"/f"{NAME}.stat")
    if len(actual) != STEPS or len(expected) != STEPS:
        raise ValueError(f"Expected {STEPS} samples, got {len(actual)} run and {len(expected)} reference rows")
    positions, _ = launch_moments(ROOT/"launch.dist")
    initial_sizes = dict(zip(("rms_x","rms_y","rms_s"), map(pstdev,positions)))
    max_error = 0.
    for got, ref in zip(actual, expected):
        for name, value in ref.items():
            if name == "t":
                limit = 1e-12  # ns
            elif name == "numParticles":
                limit = 0.
            elif name == "charge":
                limit = 1e-20  # C
            else:
                scale = abs(value - initial_sizes.get(name,0.))
                limit = REL_TOL*scale
                max_error = max(max_error,abs(got[name]-value)/scale)
            if abs(got[name]-value) > limit:
                raise ValueError(f"t={ref['t']:g} ns, {name}: got {got[name]:.16g}, "
                                 f"expected {value:.16g}, absolute tolerance {limit:.3g}")
    print(f"{NAME}: {STEPS} analytic samples passed, maximum relative change error {100*max_error:.3g}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--generate", action="store_true")
    mode.add_argument("--stat", type=Path)
    args = parser.parse_args()
    try:
        generate() if args.generate else validate(args.stat)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
