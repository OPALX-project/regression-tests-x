# Fast analytic tracking regressions

## RZ-ColdSphere

The launch is an equal-weight cold electron sphere with initial rest-frame
density proportional to radius squared. It has a 10 mm rest-frame radius,
−200 pC total charge and an axial boost of 0.01c. A reflected Sobol sample of
8,192 particles is initialized on an equal lab-time surface. The straight
drift uses 30 × 64 nominal radial–axial cells, fresh open-boundary space-charge
solves with midpoint LF2/Boris, and twenty 50 ps steps. External fields,
cathode emission, and images are absent.

The reference uses the relativistic spherical shell solution from
`opalx-ex-4/sphere.py`. A shell starting at radius $a$ encloses charge
$Q(a)=Q(a/R)^5$. Its energy and flight time determine its momentum and radius.
The generator evaluates the equal-lab-time boost and uses 128 radial and 24
polar Gauss–Legendre nodes to integrate the moments. It writes positions and
RMS sizes in metres and normalized emittances in m·rad.

The validator checks all twenty clocks, charge, particle count, and each RMS
size to 0.5% relative. It checks each emittance from 0.5 to 1 ns to 7.5%
relative, after the early growth transient. Across the one- and two-rank Mac
runs the observed maxima were approximately 0.053% in RMS size and 3.8% in
emittance over those windows. Disabling space charge caused the first RMS
failure at 0.20 ns.

## RZ-GroundedSphere

This axisymmetric LF2 midpoint drift preloads a −2 nC cold sphere of
radius 10 mm with its center 11 mm from a planar conductor at zero
potential. The initial density is proportional to the squared distance
from the center. A deterministic octant-reflected Halton launch uses
4,096 particles on a nominal 32 × 64 mesh. A uniform axial velocity of
0.001c supplies the tracking reference. The case uses fresh fields on
eight 1 ps steps and enables the grounded plane on its preloaded source.

The validation uses the exact electrostatic launch acceleration sampled
on the same points. The real charge encloses $Q(r/R)^5$, and the
opposite-sign reflected sphere contributes the exterior field of a point
charge at the reflected center. The short-time approximation holds the
launch acceleration fixed to obtain momentum spreads and the quadratic
position change. The centroid displacement is measured relative to the
drifting reference. The tolerance for an RMS size applies to its change
from launch, so the nearly constant initial size cannot mask field errors.
The `.rt` checks the final row with absolute tolerances, and the `.local`
wrapper applies the field-sensitive 3% tolerances at all eight times.

Regenerate the inputs and independent reference with
`python3 -B validate.py --generate` in the case folder. Regeneration and
runtime validation both use the Python standard library.

On the Mac Release build with Kokkos Serial, the maximum deviation of the
checked field-induced changes was 0.62% with either one or two MPI ranks.
Turning the mirror off caused the centroid displacement check to fail
at the first 1 ps sample.

## RK4-CenteredCavityBoundary

Four identical electrons start on axis with (p_z/(mc)=2.5). One 100 ps RK4
step advances them through adjacent 100 MHz ideal RF cavities with the same
−10 MV/m accelerating field and zero phase. Space charge is disabled. The two
midpoint stage positions (13.918 and 14.113 mm) straddle the 14 mm junction.
The reference generator applies the classical RK4 weights to the analytic
time-dependent force. The resulting $p_z/(mc)$ is 3.086293265424 and the
kinetic energy is 1.146813178296 MeV.

The validator checks the reference momentum and the bunch mean energy to
$10^{-10}$ absolute in their respective units. It also checks the zero
momentum spreads, row count, clock, charge and full population. An archived
pre-fix binary completed the step with 1.005058984582 MeV and failed the check.

## Execution and timing

Each case is self-contained. In a clean copy of the case directory, run
`./<case>.local` with `OPALX_EXE_PATH` pointing at the directory containing the
OPALX executable. The defaults are one MPI rank and one OpenMP thread.
Set `OPALX_MPI_RANKS=2` for the two-rank run. `OPALX_MPIEXEC` and
`OPALX_PYTHON` may select the launcher and interpreter.

Three clean runs per configuration on the Mac with Release/OpenMP gave the
following elapsed ranges, including MPI launch and analytic validation:

| Case | One rank | Two ranks |
|---|---:|---:|
| RZ-ColdSphere | 0.43–1.00 s | 0.42–0.51 s |
| RK4-CenteredCavityBoundary | 0.24–0.30 s | 0.25–0.31 s |

The analytic generators produce the checked-in `reference/*.stat` directly
from the physics, including final values for direct-launch `.rt` checks.
They do not use output from OPALX. The r–z generator requires NumPy and SciPy
to regenerate the launch and reference. The RK4 generator and both runtime
validators use the Python standard library. After regenerating a reference,
refresh its `.md5` with `md5sum <case>.stat > <case>.stat.md5` from the
reference directory.

Direct-launch CI runners that only read `.rt` check the analytic final row.
For all-sample and zero-spread checks they must also invoke the case-local
`validate.py --stat <case>.stat` after OPALX exits.
