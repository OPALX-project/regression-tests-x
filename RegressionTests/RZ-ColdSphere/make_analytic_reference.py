#!/usr/bin/env python3
"""Regenerate the deterministic launch and independent cold-shell reference.

Shell equations and equal-time boost adapted from opalx-ex-4/sphere.py.
Uses NumPy and SciPy for regeneration only.
"""

from pathlib import Path

import numpy as np
from scipy import constants
from scipy.stats import qmc

ROOT = Path(__file__).resolve().parent
C = constants.c
RADIUS_M = 0.01
CHARGE_C = 2e-10
CENTER_M = np.array([0., 0., 0.2])
ETA_EDGE = constants.e * CHARGE_C / (4*np.pi*constants.epsilon_0*constants.m_e*C**2*RADIUS_M)
BETA = 0.01
GAMMA = 1 / np.sqrt(1-BETA**2)
REFERENCE_PC_GEV = GAMMA*BETA*constants.m_e*C**2/(1e9*constants.e)


def time_integral(h, eta):
    """Primitive for dimensionless flight time, zero at launch."""
    d = 2 + eta
    return (1+eta)*h*np.sqrt(2 + d*h*h)/(2*d) + np.arcsinh(h*np.sqrt(d/2))/d**1.5


def shells(a, time_s, *, eta_edge=ETA_EDGE):
    """Return shell radii in m and radial momentum in units of mc."""
    eta = eta_edge*(a/RADIUS_M)**4
    target = time_s*C*np.sqrt(eta_edge)*a/(2*RADIUS_M**2)
    # The integrand is increasing and at least 1/sqrt(2); Newton starts above the root.
    h = np.sqrt(2)*target
    for _ in range(12):
        integral = time_integral(h, eta)
        derivative = (1+(1+eta)*h*h)/np.sqrt(2+(2+eta)*h*h)
        h -= (integral - target)/derivative
    np.testing.assert_allclose(time_integral(h, eta), target, rtol=2e-14, atol=1e-15)
    y = eta*h*h/(1+h*h)
    return a*(1+h*h), np.sqrt(y*(2+y))


def analytic_moments(time_s, order, *, eta_edge=ETA_EDGE):
    nodes, weights = np.polynomial.legendre.leggauss(order)
    a = RADIUS_M*(nodes+1)/2
    weights *= 2.5*(a/RADIUS_M)**4
    r, u = shells(a, time_s[:, None], eta_edge=eta_edge)
    x2 = (r*r) @ weights / 3
    xu = (r*u) @ weights / 3
    residual = u - (xu / x2)[:, None]*r
    emit = np.sqrt(x2*((residual*residual) @ weights)/3)
    return np.column_stack((np.sqrt(x2)*1e3, emit*1e6))


def lab_shells(a, mu, time_s, *, eta_edge=ETA_EDGE):
    """Evaluate every shell at an equal lab time, including simultaneity."""
    tau = time_s/GAMMA - BETA*mu*a/C
    for _ in range(5):
        r, _ = shells(a, np.abs(tau), eta_edge=eta_edge)
        tau = time_s/GAMMA - BETA*mu*r/C
    r, u = shells(a, np.abs(tau), eta_edge=eta_edge)
    np.testing.assert_allclose(tau+BETA*mu*r/C-time_s/GAMMA, 0, atol=1e-21, rtol=0)
    u *= np.sign(tau)
    return r, u, GAMMA*(mu*u + BETA*np.sqrt(1+u*u))


def lab_moments(time_s, radial_order, angular_order, *, eta_edge=ETA_EDGE):
    nodes, radial_weights = np.polynomial.legendre.leggauss(radial_order)
    mu, angular_weights = np.polynomial.legendre.leggauss(angular_order)
    a = RADIUS_M*(nodes+1)/2
    weights = (2.5*(a/RADIUS_M)**4*radial_weights)[:, None]*angular_weights/2
    r, u, uz = lab_shells(a[:, None], mu, time_s[:, None, None], eta_edge=eta_edge)
    transverse = np.sqrt((1-mu*mu)/2)
    x, ux = r*transverse, u*transverse
    z = r*mu/GAMMA
    z -= np.sum(z*weights, axis=(1, 2), keepdims=True)
    uz -= np.sum(uz*weights, axis=(1, 2), keepdims=True)
    sizes, emits = [], []
    for position, momentum in ((x, ux), (z, uz)):
        variance = np.sum(position**2*weights, axis=(1, 2))
        slope = np.sum(position*momentum*weights, axis=(1, 2))/variance
        residual = momentum - slope[:, None, None]*position
        sizes.append(np.sqrt(variance)*1e3)
        emits.append(np.sqrt(variance*np.sum(residual**2*weights, axis=(1, 2)))*1e6)
    return np.column_stack((sizes[0], sizes[0], sizes[1], emits[0], emits[0], emits[1]))


def launch(power, *, count=None, eta_edge=ETA_EDGE):
    count = 2**power if count is None else count
    if count < 8 or count % 8:
        raise ValueError("Particle count must be a positive multiple of eight")
    per_octant = count // 8
    sample = qmc.Sobol(3, scramble=True, seed=3718).random_base2(
        (per_octant-1).bit_length())[:per_octant]
    radius = RADIUS_M*sample[:, 0]**0.2
    mu = sample[:, 1]
    phi = np.pi/2*sample[:, 2]
    meridian = np.sqrt(1-mu*mu)
    points = radius[:, None]*np.column_stack((meridian*np.cos(phi), meridian*np.sin(phi), mu))
    signs = np.array(np.meshgrid(*[[-1, 1]]*3)).reshape(3, 8).T
    direction = (points[:, None, :]*signs).reshape(-1, 3)/np.repeat(radius, 8)[:, None]
    r, u, uz = lab_shells(np.repeat(radius, 8), direction[:, 2], 0, eta_edge=eta_edge)
    position = CENTER_M + r[:, None]*direction/[1, 1, GAMMA]
    momentum = u[:, None]*direction
    momentum[:, 2] = uz
    return np.column_stack((position, momentum))


if __name__ == "__main__":
    particles = launch(13)
    np.savetxt(ROOT / "launch.dist", particles, fmt="%.12e",
               header="8192\nx y z px py pz", comments="")
    time_ns = np.arange(1, 21) * 0.05
    table = lab_moments(time_ns * 1e-9, 128, 24)
    table[:, :3] *= 1e-3  # mm to m
    table[:, 3:] *= 1e-6  # mm mrad to m rad
    columns = "t numParticles charge rms_x rms_y rms_s emit_x emit_y emit_s".split()
    reference = ROOT / "reference/RZ-ColdSphere.stat"
    with reference.open("w") as output:
        output.write("SDDS1\n")
        for column in columns:
            output.write(f"&column\n    name={column},\n    type=double\n&end\n")
        output.write("&data\n    mode=ascii,\n    no_row_counts=1\n&end\n")
        rows = np.column_stack((time_ns, np.full(20, len(particles)), np.full(20, -CHARGE_C), table))
        np.savetxt(output, rows, delimiter="\t", fmt="%.15e")
