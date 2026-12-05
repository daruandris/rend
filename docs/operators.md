# Operator reference

Each material profile has a default collection of mathematical building blocks (operators). The choice of profile therefore determines not only the compressibility of the material but also the types of material symmetry and directional behavior that can be represented. Most users should start with that preset and only customize it when an application requires it. The table below defines the preset operators and their reference-state shifts. See [advanced search configuration](configuration.md#optional-advanced-search) before changing an operator.

## Profiles

Start with the preset for your material profile. Use `SearchConfig(add_operators=(Operator.X,))` to add an operator or `exclude_operators` to remove one. Exclusions take precedence. Use `SearchConfig().resolve_operators(profile)` to inspect the exact list for a `MaterialProfile`.

**Basic operators:** `Operator.ADD`, `Operator.SUBTRACT`, `Operator.MULTIPLY`, `Operator.SQUARE`, `Operator.EXP`, `Operator.SQRT`, `Operator.LOG`, `Operator.CUBE`, `Operator.DIVIDE`, `Operator.RIGHT_CAUCHY_GREEN`.

### `incompressible_isotropic`

Designed for volume-preserving materials whose mechanical response is independent of material orientation.

**Assumptions and limitations:**

- Incompressibility is assumed ($J=1$).
- No preferred material directions are permitted.
- Direction-dependent stiffness and anisotropic reinforcement
  cannot be represented.
- Volumetric deformation and bulk compressibility cannot be identified.

See the [Treloar rubber](examples/treloar.md) example.

**Default operators:**

Basic operators plus `Operator.ISOCHORIC_I1`, `Operator.ISOCHORIC_I2`, `Operator.DEVIATORIC_J2` and `Operator.DEVIATORIC_J3`.

### `incompressible_anisotropic`

Designed for volume-preserving materials exhibiting fiber-induced anisotropy. The isotropic operator set is extended with the directional
invariants $I_4$ and $I_5$, as well as a smoothly activated fiber invariant that enables tension-only fiber contributions.


**Assumptions and limitations:**

- Incompressibility is assumed ($J=1$).
- One to three unit reference fiber directions must be specified.
- Anisotropy is restricted to the supplied fiber directions
  and their associated invariants.
- A single fiber direction results in a transversely isotropic
  constitutive family.
- Explicit mixed-direction invariants between distinct fibers
  are not included in the default preset, although products of
  individual fiber invariants can be constructed.
- Fiber orientation dispersion is not explicitly represented.
- This is not a general-purpose anisotropic constitutive formulation.

See the [reinforced membrane](examples/reinforced_membran.md) example.

**Default operators:**

Basic operators plus `Operator.ISOCHORIC_I1`, `Operator.ISOCHORIC_I2`, `Operator.DEVIATORIC_J2`, `Operator.DEVIATORIC_J3`, `Operator.I4`, `Operator.I5` and `Operator.ACTIVE_I4`.

### `incompressible_anisotropic_dispersive`

Designed for volume-preserving materials in which reinforcing
fibers are distributed around preferred reference directions,
rather than being perfectly aligned. This is particularly
relevant for biological soft tissues.

The preset introduces dispersed directional invariants and
the mixed-direction invariant $I_8$, allowing the search to
represent fiber dispersion and interactions between material
directions.

The dispersion parameter is bounded by
$\kappa \in [0,1/3]$, where $\kappa=0$ corresponds to perfectly
aligned fibers and $\kappa=1/3$ corresponds to the isotropic
limit of the dispersion representation.

**Assumptions and limitations:**

- Incompressibility is assumed ($J=1$).
- One to three unit reference fiber directions must be specified.
- Fiber dispersion is restricted to the implemented
  generalized invariant formulation.
- Arbitrary fiber orientation distributions cannot be represented
  explicitly.
- Preferred reference directions must be supplied by the user.
  Their orientations are not discovered automatically.
- General anisotropy or orthotropic symmetry is not automatically
  guaranteed by supplying multiple material directions.
- The tension-only activation operator `Operator.ACTIVE_I4`
  is not included in this default preset.

See the [fiber composite](examples/fiber_composit.md) example.

**Default operators:**

Basic operators plus `Operator.ISOCHORIC_I1`, `Operator.ISOCHORIC_I2`, `Operator.I4`, `Operator.I5`, `Operator.I8`, `Operator.DISPERSED_I4` and `Operator.DISPERSED_I5`.

### `compressible_isotropic`

Designed for materials that undergo significant volume changes
during deformation while exhibiting an orientation-independent
mechanical response. In addition to isochoric and deviatoric invariants, the preset
includes non-volume-normalized invariants and the volume
ratio $J$, allowing the search to represent both distortional
and volumetric deformation.


**Assumptions and limitations:**

- Volume changes are permitted, subject to $J>0$.
- No preferred material directions are permitted.
- Anisotropic reinforcement and direction-dependent stiffness
  cannot be represented.
- An additive separation into isochoric and volumetric energy
  contributions is not enforced.
- Reliable identification of volumetric behavior requires
  sufficient experimental information about volume changes.

See the [synthetic foam](examples/foam.md) example.

**Default operators:**

Basic operators plus `Operator.ISOCHORIC_I1`, `Operator.ISOCHORIC_I2`, `Operator.DEVIATORIC_J2`, `Operator.DEVIATORIC_J3`, `Operator.I1`, `Operator.I2` and `Operator.J`.


### `compressible_cubic`

Designed for compressible materials exhibiting cubic material
symmetry, particularly effective continuum representations
of architected materials, periodic lattice structures and
metamaterials with cubic symmetry.

The compressible isotropic operator set is extended with the
cubic invariants $J_7$, $J_8$ and $J_9$. These invariants allow
direction-dependent mechanical responses while preserving
the symmetry associated with the three cubic material axes.

**Assumptions and limitations:**

- Volume changes are permitted, subject to $J>0$.
- Exactly three orthonormal reference material directions
  must be specified, with an orthonormality tolerance of $10^{-6}$.
- These directions represent lattice or material symmetry axes,
  not individual reinforcing fibers.
- The constitutive response respects the 24 proper rotations
  of the cubic symmetry group.
- The three cubic axes are symmetry-equivalent.
- General orthotropy, arbitrary anisotropy and independent
  stiffness along the three cubic axes cannot be represented
  by the default cubic invariant family.
- The model describes an effective continuum response rather
  than the individual geometric features of a lattice structure.

See the [BCC soft-beam lattice](examples/soft_beam.md) example.

**Default operators:**

Basic operators plus `Operator.ISOCHORIC_I1`, `Operator.ISOCHORIC_I2`, `Operator.DEVIATORIC_J2`, `Operator.DEVIATORIC_J3`, `Operator.I1`, `Operator.I2`, `Operator.J`, `Operator.CUBIC_J7`, `Operator.CUBIC_J8` and `Operator.CUBIC_J9`.

## Mathematical meaning


The table below lists the available operators, their corresponding instructions in the symbolic regression engine, their input arguments and their mathematical definitions.

The following notation is used:

- $a,b,p\in\mathbb R$: scalar arguments.
- $\mathbf F\in\mathbb R^{3\times3}$: deformation gradient.
- $\mathbf C(\mathbf F)=\mathbf F^\mathsf T\mathbf F$: right Cauchy–Green tensor.
- $\mathbf A\in\mathbb R^{3\times3}$: general second-order tensor.
- $\mathbf a,\mathbf b,\mathbf a_k\in\mathbb R^3$: reference material direction vectors.
- $\mathbf I$: identity tensor.
- $\operatorname{dev}\mathbf A=\mathbf A-\frac13\operatorname{tr}(\mathbf A)\mathbf I$: deviatoric part of a tensor.

All operators listed below return a scalar, except `Operator.RIGHT_CAUCHY_GREEN`, which returns a $3\times3$ matrix.

Several material operators subtract their value in the undeformed reference configuration. These shifts are separate from the final energy normalization, which sets $W(\mathbf I)=0$.

| Operator enum | Exact instruction | Input arguments | Mathematical meaning |
|---|---|---|---|
| `Operator.ADD` | `Basic:AddF` | $a,b$ | $a+b$ |
| `Operator.SUBTRACT` | `Basic:SubF` | $a,b$ | $a-b$ |
| `Operator.MULTIPLY` | `Basic:MulF` | $a,b$ | $ab$ |
| `Operator.DIVIDE` | `Basic:DivF` | $a,b$ | $a/b$ |
| `Operator.SQUARE` | `Basic:SqrF` | $a$ | $a^2$ |
| `Operator.CUBE` | `Basic:CubeF` | $a$ | $a^3$ |
| `Operator.EXP` | `Basic:ExpF` | $a$ | $e^a$ |
| `Operator.LOG` | `Basic:LnF` | $a$ | $\ln(a)$ |
| `Operator.SQRT` | `Basic:SqrtF` | $a$ | $\sqrt{a}$ |
| `Operator.RIGHT_CAUCHY_GREEN` | `Solid:RightCauchyGreenM3` | $\mathbf F$ | $\mathbf C(\mathbf F)=\mathbf F^\mathsf T\mathbf F$ |
| `Operator.ISOCHORIC_I1` | `Solid:IsochoricInvariant1` | $\mathbf F$ | $\bar I_1(\mathbf F)-3=J(\mathbf C(\mathbf F))^{-2/3}I_1(\mathbf C(\mathbf F))-3$ |
| `Operator.ISOCHORIC_I2` | `Solid:IsochoricInvariant2` | $\mathbf F$ | $\bar I_2(\mathbf F)-3=J(\mathbf C(\mathbf F))^{-4/3}I_2(\mathbf C(\mathbf F))-3$ |
| `Operator.DEVIATORIC_J2` | `Solid:InvariantJ2M3` | $\mathbf A$ | $J_2(\mathbf A)=\frac12\operatorname{tr}[(\operatorname{dev}\mathbf A)^2]$ |
| `Operator.DEVIATORIC_J3` | `Solid:InvariantJ3M3` | $\mathbf A$ | $J_3(\mathbf A)=\det(\operatorname{dev}\mathbf A)$ |
| `Operator.I1` | `Solid:InvariantI1` | $\mathbf C$ | $I_1(\mathbf C)-3=\operatorname{tr}(\mathbf C)-3$ |
| `Operator.I2` | `Solid:Invariant2M3` | $\mathbf C$ | $I_2(\mathbf C)-3=\frac12[(\operatorname{tr}\mathbf C)^2-\operatorname{tr}(\mathbf C^2)]-3$ |
| `Operator.J` | `Solid:InvariantJ` | $\mathbf C$ | $J(\mathbf C)=\sqrt{\det\mathbf C}$ |
| `Operator.I4` | `Solid:InvariantI4` | $\mathbf C,\mathbf a$ | $I_4(\mathbf C,\mathbf a)-1=\frac{\mathbf a^\mathsf T\mathbf C\mathbf a}{\lVert\mathbf a\rVert^2}-1$ |
| `Operator.I5` | `Solid:InvariantI5` | $\mathbf C,\mathbf a$ | $I_5(\mathbf C,\mathbf a)-1=\frac{\lVert\mathbf C\mathbf a\rVert^2}{\lVert\mathbf a\rVert^2}-1$ |
| `Operator.ACTIVE_I4` | `Solid:InvariantI4Active` | $\mathbf C,\mathbf a$ | $A_{0.02}(I_4(\mathbf C,\mathbf a)-1)$ |
| `Operator.DISPERSED_I4` | `Solid:DispersedI4` | $\mathbf C,\mathbf a,p$ | $I_4^*(\mathbf C,\mathbf a,\kappa)-1=\kappa I_1(\mathbf C)+(1-3\kappa)I_4(\mathbf C,\mathbf a)-1$ |
| `Operator.DISPERSED_I5` | `Solid:DispersedI5` | $\mathbf C,\mathbf a,p$ | $I_5^*(\mathbf C,\mathbf a,\kappa)-1=\kappa\operatorname{tr}(\mathbf C^2)+(1-3\kappa)I_5(\mathbf C,\mathbf a)-1$ |
| `Operator.I8` | `Solid:InvariantI8` | $\mathbf C,\mathbf a,\mathbf b$ | $I_8(\mathbf C,\mathbf a,\mathbf b)-I_8^0=\frac{\mathbf a^\mathsf T\mathbf C\mathbf b}{\lVert\mathbf a\rVert\lVert\mathbf b\rVert}-I_8^0$ |
| `Operator.SOFTPLUS` | `Solid:SoftplusF` | $a,b$ | $\operatorname{softplus}(a,b)=\frac{\ln(e^{20a}+e^{20b})}{20}$ |
| `Operator.CUBIC_J7` | `Solid:InvariantJ7` | $\mathbf C,\mathbf a_1,\mathbf a_2,\mathbf a_3$ | $J_7(\mathbf C,\mathbf a_1,\mathbf a_2,\mathbf a_3)-3=\sum_{k=1}^3 c_k^2-3$ |
| `Operator.CUBIC_J8` | `Solid:InvariantJ8` | $\mathbf C,\mathbf a_1,\mathbf a_2,\mathbf a_3$ | $J_8(\mathbf C,\mathbf a_1,\mathbf a_2,\mathbf a_3)-3=\sum_{k=1}^3 c_k^3-3$ |
| `Operator.CUBIC_J9` | `Solid:InvariantJ9` | $\mathbf C,\mathbf a_1,\mathbf a_2,\mathbf a_3$ | $J_9(\mathbf C,\mathbf a_1,\mathbf a_2,\mathbf a_3)-3=\sum_{k=1}^3 c_k d_k-3$ |


**Fiber activation.** The active fiber invariant uses a smooth approximation to the positive-part function:

$$
A_\delta(x)=\delta\left(t^3-\frac{t^4}{2}\right)+\max(x-\delta,0),
$$

where

$$
t=\operatorname{clamp}\left(\frac{x}{\delta},0,1\right),
\qquad \delta=0.02.
$$

**Fiber dispersion.** The scalar argument $p$ determines the dispersion parameter:

$$
\kappa=\frac{1+\sin(p)}{6},
\qquad \kappa\in[0,1/3].
$$

Here, $\kappa=0$ corresponds to aligned fibers, while $\kappa=1/3$ corresponds to the isotropic limit of the dispersion representation.

**Mixed-direction invariant.** The reference value of $I_8$ is

$$
I_8^0=
\frac{\mathbf a^\mathsf T\mathbf b}
{\lVert\mathbf a\rVert\lVert\mathbf b\rVert}.
$$

**Cubic invariants.** For each of the three orthonormal material directions $\mathbf a_k$, define

$$
c_k=\mathbf a_k^\mathsf T\mathbf C\mathbf a_k,
\qquad
d_k=\lVert\mathbf C\mathbf a_k\rVert^2.
$$

The three material directions must form an orthonormal reference frame.

**Softplus.** The smooth maximum is evaluated using a numerically stable formulation.

