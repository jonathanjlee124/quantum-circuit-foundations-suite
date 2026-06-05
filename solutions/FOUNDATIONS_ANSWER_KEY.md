# Quantum Circuit Foundations Suite — Answer Key & Errata

Companion to [FOUNDATIONS.md](../FOUNDATIONS.md). This document does two things:

1. **Errata** — code that is wrong or that will not run against the toolchain actually
   installed in this repo's `.venv`, each finding reproduced with a real traceback.
2. **Answer key** — section-by-section expected outputs, the conceptual answers the
   guide implicitly asks for, and the corrected, *tested* code.

**Verified environment** (`.venv`, June 2026):
`qiskit 2.4.1`, `qiskit-ibm-runtime 0.47.0`, `qiskit-aer 0.17.2`, Python 3.14.
`qiskit-experiments` **0.14.1** is now installed (needed for §4.1b / §6.2 / §9) — see E0.

Everything labelled "verified" below was actually executed against these versions.

> **Status (2026-06-03):** the code bugs **E1, E2, E3 have been fixed directly in
> [FOUNDATIONS.md](../FOUNDATIONS.md)** §7/§5.5, and the patched §7 block was re-run verbatim to
> confirm it works. The errata below are kept as the record of *what* was wrong and *why* the
> fix is shaped the way it is. E0 is an environment gap (install step), not a guide edit.
>
> **Complete runnable code → [solution.py](solution.py).** It consolidates the whole project and
> covers BOTH execution targets:
> - **Offline demo** (`python solution.py`) — circuit zoo + harness on the simulator, no IBM
>   credentials, verified end-to-end (Bell > GHZ-3 > GHZ-5 fidelity ladder + teleportation).
> - **Real hardware** — `run_on_hardware(circuit, backend_names=...)` connects via the `.env`
>   pattern (§1 answer), selects backends, and runs the *same* `characterize()` on real QPUs.
>   The `__main__` demo stays simulator-only so nothing spends QPU time by accident.
>
> This answer key has two parts: **Answer key — by section** (for each guide section, the concept
> answers *and* the exact solution code for its ▶ YOUR TASK), then **Errata** (tested bugs we found
> and fixed) at the end.
>
> **Two ways to work the project:**
> - **Learn by doing (scaffold):** implement the stubs in **`foundations.py`** and check each with
>   the verify cells in **`foundations.ipynb`**. The guide is written for this mode (▶ YOUR TASK
>   boxes). For each task, the matching **§N** below has the exact code to check against.
> - **Read & run (reference):** just run **`solution.py`** — the whole project assembled in one file.

---

## Answer key — by section

### §1 — Environment & account

**The credential failure mode from this project (carry it forward):** loading secrets from a
`.env` requires *calling* the loader. `find_dotenv()` only **returns a path string**; it loads
nothing. The symptom is `InvalidAccountError: Invalid 'token' value … got 'None'` because
`os.getenv("API_TOKEN")` is `None`. Also: a notebook's working directory is the notebook's
folder, so a bare `load_dotenv(".env")` misses a repo-root `.env`. Correct pattern:

```python
import os
from dotenv import load_dotenv, find_dotenv
from qiskit_ibm_runtime import QiskitRuntimeService

load_dotenv(find_dotenv())          # find_dotenv() walks UP to the repo-root .env;
                                    # load_dotenv() is what actually populates os.environ
QiskitRuntimeService.save_account(
    channel="ibm_quantum_platform",
    token=os.getenv("API_TOKEN"),
    instance=os.getenv("CRN"),
    overwrite=True, set_as_default=True,
)
service = QiskitRuntimeService(channel="ibm_quantum_platform")
```

`save_account` writes to `~/.qiskit/qiskit-ibm.json` **once**; after that a bare
`QiskitRuntimeService()` reloads the default. Never commit `.env` — add it to `.gitignore`.

**Execution modes (§1.3):** Job = one-shot into the shared queue (use for the core project);
Batch = many independent jobs scheduled together (best-qubit sweep); Session = reserved QPU
for back-to-back dependent jobs (tomography) — but it bills idle time, so don't sit in one.

---

### §2 — Bell states

**Input → Bell map (the §2.1 table), answer:** H(q0) then CX(0→1) sends `|ab⟩` to
`|00⟩→Φ+`, `|01⟩→Ψ+`, `|10⟩→Φ−`, `|11⟩→Ψ−`. The first bit (`a`) flips the **relative phase**
(Φ+ ↔ Φ−); the second bit (`b`) flips **which pair** of basis states (Φ ↔ Ψ).

**✅ §2.1 solution — `bell_state`:**
```python
def bell_state(a: int = 0, b: int = 0) -> QuantumCircuit:
    """Prepare a Bell state from computational-basis input |a b>."""
    qc = QuantumCircuit(2, name=f"bell_{a}{b}")
    if a:
        qc.x(0)        # selects the relative-phase (minus) family
    if b:
        qc.x(1)        # selects the |01>/|10> (Psi) family
    qc.h(0)            # superposition source
    qc.cx(0, 1)        # entangler
    return qc
```

**§2.2 expected statevector output (verified pattern):**
```
sv.data              -> [0.707+0j, 0, 0, 0.707+0j]
sv.probabilities_dict-> {'00': 0.5, '11': 0.5}
```
Φ+ and Φ− differ **only** in the sign of the `|11⟩` amplitude (`+0.707` vs `−0.707`).

**§2.3 expected counts (4096 shots):** ≈`{'00': 2048, '11': 2048}`, each ±~32
(`√(0.25·4096)≈32`). No `01`/`10`.

**The key conceptual answer (returns in §6):** Z-basis counts **cannot** distinguish Φ+ from
Φ−, nor an entangled Bell state from the classical mixture `½|00⟩⟨00| + ½|11⟩⟨11|`. All three
give `{00:0.5, 11:0.5}`. The sign / coherence lives off-diagonal and is invisible to any
single-basis population measurement.

---

### §3 — GHZ states

**Chain vs. star (the §3 design question), answer:** Both prepare the same ideal state. The
**star** (`cx(0,i)` for all i) has shallow logical depth but most pairs are non-adjacent on a
linear/heavy-hex coupling map, so the transpiler inserts SWAP cascades → more two-qubit gates,
more depth, more error. The **linear chain** (`cx(i,i+1)`) maps onto a physical path with zero
routing overhead. On real hardware the chain wins. This is the first instance of
"logical circuit ≠ executed circuit."

**✅ §3 solution — `ghz_state`:**
```python
def ghz_state(n: int) -> QuantumCircuit:
    """n-qubit GHZ via a linear CX chain (topology-friendly: no SWAP overhead)."""
    qc = QuantumCircuit(n, name=f"ghz_{n}")
    qc.h(0)
    for i in range(n - 1):
        qc.cx(i, i + 1)            # linear chain, NOT a star cx(0, i)
    return qc
```

**§3 expected output:** `Statevector(ghz_state(3)).probabilities_dict() == {'000':0.5,'111':0.5}`.

**The "run GHZ-3 and GHZ-5 across ideal / noisy / hardware" instruction (§3), answer:** that is
**not** a §3 step — it's the core experiment, run by the **harness** once you reach §7. You build the
two circuits in §3; in §7 you call `characterize(ghz_state(3), specs)` and
`characterize(ghz_state(5), specs)`, where `specs` lists the targets:
```python
specs = [RunSpec(backend=None, label="ideal"),        # ideal (StatevectorSampler)
         RunSpec(backend=noisy_sim, label="aer_noise"),# noisy Aer model (guide §5.4)
         RunSpec(backend=backend_a, label="dev_a"),    # real backend
         RunSpec(backend=backend_b, label="dev_b")]    # real backend
```
The `RunSpec(backend=None)` row is the ideal reference; `backend=noisy_sim` is the noisy-Aer
rehearsal; the two real backends are the hardware runs. The §7 harness verify cell does the
ideal + noisy-Aer version automatically.

**Why fidelity falls off a cliff n=3→5:** GHZ-5 has more entangling gates (each a discrete
error event) **and** a longer wall-clock duration (more T1/T2 decoherence). Both scale with n.
That n=3 vs n=5 gap is the core project's headline result — **expected numbers in §10 (Expected final
output):** under noise, GHZ-3 ≈ 0.905 vs GHZ-5 ≈ 0.835 fidelity (ideal ≈ 1.0 for both).

---

### §4 — Teleportation

**✅ §4 solution — `teleportation_circuit` + `teleportation_verify_circuit`:**
```python
def teleportation_circuit(theta: float) -> QuantumCircuit:
    q = QuantumRegister(3, "q")          # q0: payload, q1: Alice, q2: Bob
    crz = ClassicalRegister(1, "crz")    # Z-correction bit
    crx = ClassicalRegister(1, "crx")    # X-correction bit
    qc = QuantumCircuit(q, crz, crx, name="teleport")
    qc.ry(theta, 0)                      # 1. payload on q0
    qc.h(1); qc.cx(1, 2); qc.barrier()   # 2. Bell pair (q1,q2)
    qc.cx(0, 1); qc.h(0)                 # 3. Alice's Bell-basis measurement
    qc.measure(0, crz); qc.measure(1, crx); qc.barrier()
    with qc.if_test((crx, 1)):           # 4. Bob's conditional corrections (feedforward)
        qc.x(2)
    with qc.if_test((crz, 1)):
        qc.z(2)
    return qc

def teleportation_verify_circuit(theta: float) -> QuantumCircuit:
    qc = teleportation_circuit(theta)
    out = ClassicalRegister(1, "out")
    qc.add_register(out)
    qc.ry(-theta, 2)                     # undo the known prep on the receiver q2
    qc.measure(2, out)
    qc.name = "teleport_verify"
    return qc
```

**Why Step 3 measures after CX+H (not directly):** CX(0,1) then H(0) rotates the **Bell basis
into the computational basis**, so a computational-basis measurement of q0,q1 *is* a Bell-basis
measurement — that's what projects Bob's q2 into one of four Pauli-related states.

**Why the corrections are X-then-Z conditioned as written:** `crx` (from q1) selects the X
correction on q2; `crz` (from q0) selects the Z correction. `with qc.if_test((reg, val)):` is
the modern replacement for the removed `c_if`; the condition compares a whole classical
register to an integer.

**Deferred-measurement equivalent (§4 note), answer:** replace the two `if_test` blocks with
coherent gates *before* measuring: `cx(1, 2)` then `cz(0, 2)`. Same final statistics, runs on
any backend, but it is **not** real classical communication — say so in the writeup, since the
core project asks for the protocol *with* feedforward.

**§4.1 — how to check teleportation worked.** No new circuit code here, so no solution snippet —
the runnable code for both checks lives in the **guide §4.1**. Measuring q2 in the Z basis only gives
populations, not phase, so it can't fully confirm the state. Two checks:
- **(a) The "undo it" trick = your `teleportation_verify_circuit`.** Built with `Ry(θ)`, so `Ry(−θ)`
  on q2 sends it back to `|0⟩`; measure q2 → read `0` nearly always if it worked. **Ideal
  `P(out=0) = 1.0`** (verified); the shortfall below 1.0 on hardware is the teleportation error. This
  `P(0)` is the headline number. Limitation: certifies *this* known θ, not an arbitrary state.
- **(b) Full state tomography (rigorous, optional).** Measure the qubit in X/Y/Z, reconstruct ρ,
  compute `⟨ψ|ρ|ψ⟩` — certifies *any* state but ~3× the runs and needs `qiskit-experiments`. The
  guide §4.1 has a runnable demo on a directly-prepared state (→ `state_fidelity ≈ 1.0`).
  Tomographing the *teleported* q2 (3-qubit dynamic circuit) needs extra layout setup — beyond the
  project; use (a).

**Gotcha:** the teleportation circuit is **dynamic**, so it cannot be run by `StatevectorSampler`
or `Statevector` (Erratum E1). Use Aer (ideal) or hardware for its reference.

---

### §7 — The corrected harness  (now applied in the guide)

Bugs E1 and E2 are fixed in [FOUNDATIONS.md](../FOUNDATIONS.md) §7. The shipped diff: two new
imports, a type-based control-flow detector + dynamic-aware `ideal_counts`, and a
measure-before-transpile guard at the top of `_run_one`. The exact code as it now stands:

```python
# new §7 imports
from qiskit.circuit import ControlFlowOp
from qiskit_aer import AerSimulator

def _has_control_flow(qc) -> bool:
    """Detect dynamic constructs by TYPE, not name: if_test compiles to IfElseOp, but
    while_loop/for_loop/switch are all ControlFlowOp too — type-checking covers them all."""
    return any(isinstance(instr.operation, ControlFlowOp) for instr in qc.data)

def ideal_counts(circuit, shots: int) -> dict:
    """Exact, noise-free reference. StatevectorSampler is the clean exact reference for static
    circuits but cannot execute ControlFlowOp; for dynamic circuits run through the runtime
    SamplerV2 over an ideal AerSimulator (no noise model). Routing the dynamic path through
    SamplerV2 (not bare AerSimulator().run()) preserves the per-register res.data.<creg> shape."""
    qc = circuit.copy()
    if not qc.cregs:
        qc.measure_all()
    creg = qc.cregs[-1].name
    if _has_control_flow(qc):
        sampler = RuntimeSampler(mode=AerSimulator())     # ideal: no noise model attached
        sampler.options.default_shots = shots
        res = sampler.run([qc]).result()[0]
    else:
        res = StatevectorSampler().run([qc], shots=shots).result()[0]
    return getattr(res.data, creg).get_counts()
```

**✅ §7 solution — `_run_one` (the two errata fixes are baked in: measure-before-transpile, and
`ideal_counts` handles the dynamic path):**
```python
    def _run_one(self, circuit, spec, ref, shots):
        # E2 fix: measure BEFORE transpiling so the hardware branch never indexes
        # an empty cregs list (a bare ghz_state(n) has no measurements).
        circuit = circuit.copy()
        if not circuit.cregs:
            circuit.measure_all()

        if spec.backend is None:                           # ideal target
            counts = ideal_counts(circuit, shots)
            isa_depth, calib = circuit.depth(), {}
        else:                                              # real / Aer backend
            pm = generate_preset_pass_manager(
                backend=spec.backend,
                optimization_level=self.optimization_level,
                initial_layout=spec.layout,
            )
            isa = pm.run(circuit)
            isa_depth = isa.depth()
            sampler = RuntimeSampler(mode=spec.backend)
            sampler.options.default_shots = shots
            res = sampler.run([isa]).result()[0]
            counts = getattr(res.data, circuit.cregs[-1].name).get_counts()
            calib = self._calibration_snapshot(spec)

        fidelity = self.fidelity_fn(ref, counts)
        bad = sum(c for b, c in counts.items() if b not in ref)   # mass on impossible bitstrings
        meas_err = bad / max(sum(counts.values()), 1)
        return CharacterizationResult(
            circuit_name=circuit.name, target=spec.name(), shots=shots,
            logical_depth=circuit.depth(), isa_depth=isa_depth,
            fidelity=float(fidelity), measurement_error_rate=float(meas_err),
            timestamp=datetime.now(timezone.utc).isoformat(), calibration=calib,
        )
```

**✅ §7 solution — `characterize` (compute the reference once, loop the specs):**
```python
    def characterize(self, circuit, specs, shots=None):
        shots = shots or self.default_shots
        ref = ideal_counts(circuit, shots)                 # ground truth, ONCE per circuit
        for spec in specs:
            self.records.append(self._run_one(circuit, spec, ref, shots))
        return self.to_dataframe()
```

> `RunSpec`, `CharacterizationResult`, `to_dataframe`, `depth_vs_fidelity`, and
> `_calibration_snapshot` are **provided** in `foundations.py` — you don't write them. The full
> assembled module (all functions in one runnable file) is [`solution.py`](solution.py).

> Why route dynamic refs through `RuntimeSampler(mode=AerSimulator())` and not bare Aer:
> verified in the venv, it accepts the **abstract (un-transpiled)** dynamic circuit directly (no
> ISA needed), and returns per-register results — `res.data.out`, `res.data.crz`, `res.data.crx`
> separately — so `getattr(res.data, creg)` behaves identically to the static path. (A bare
> `AerSimulator().run()` would space-join the registers into one key and break that access.)

**Verified after the fix — the guide's §7 block re-run verbatim through `characterize()`:**
```
GHZ-3 (NO measure_all)  ideal -> fidelity 0.999985   |  aer-backend -> 0.999023   # was IndexError
teleportation (if_test) ideal -> fidelity 1.0        |  aer-backend -> 1.0        # was ControlFlowOp error
```

---

### §10 — Deliverable checklist (answer)

The deliverable is **`foundations.py`** (the importable module: circuit zoo + harness +
`run_on_hardware`) plus **`foundations.ipynb`** (the demo/verify notebook) — *not* a separate
`harness.py`; `foundations.py` already is that module. It produces: a backend comparison table; a
depth-vs-fidelity curve (Bell < GHZ-3 < GHZ-5); a fidelity-vs-qubit-quality scatter; (stretch) a
best-qubit ranking and a drift time series; and saved results via `run_on_hardware(..., save_csv=...)`
so nothing needs re-spending QPU time. The three reuse seams: `characterize(circuit, specs)` takes
any circuit, `fidelity_fn` is injected (swap in a phase-aware metric per §6), and every record is
self-describing.


### Expected final output (what "done" looks like)

When every task is implemented, `python solution.py` (or the §7 harness verify cell) produces this
table. Numbers vary by a few ×10⁻³ from shot noise; the **ordering** is the point — under noise,
fidelity falls **Bell > GHZ-3 > GHZ-5** (more entangling gates + depth = more error), and
teleportation verifies to ideal `1.0`:

```
        circuit    target  logical_depth  isa_depth  fidelity  meas_err
        bell_00     ideal              3          3    ~1.000     0.000
        bell_00 aer_noise              3          3    ~0.945     ~0.05
          ghz_3     ideal              4          4    ~1.000     0.000
          ghz_3 aer_noise              4          4    ~0.905     ~0.09
          ghz_5     ideal              6          6    ~1.000     0.000
          ghz_5 aer_noise              6          6    ~0.835     ~0.16
teleport_verify     ideal              9          9     1.000     0.000
teleport_verify aer_noise              9          9    ~0.940     ~0.06
```

---

## Errata — tested failure modes

### E0. `qiskit-experiments` must be installed for §4.1(b), §6.2, §9  ✅ now installed (0.14.1)
Anything touching `StateTomography`, `T1`, `T2Hahn`, `LocalReadoutError`, or `StandardRB`
(§4.1b tomography, §6.2 rigorous fidelity, §9 stretch goals) needs `qiskit-experiments`. It was
missing from the `.venv` originally (raising `ModuleNotFoundError: No module named
'qiskit_experiments'`); it is **now installed (0.14.1)** and the §4.1(b) demo runs to
`state_fidelity = 1.0`.

**Fix for a fresh clone:** `pip install qiskit-experiments` (it's in `requirements.txt`). Not a
code bug — a setup step — but it will stop the tomography/stretch sections cold if skipped.

---

### E1. The harness **cannot** run the teleportation circuit — but the guide says it can  ✅ FIXED in guide §7
§7 (line ~599) and §10 both claim *"the same `characterize` call handles GHZ-3, GHZ-5, **and
teleportation**."* It does not. `characterize` computes its reference via `ideal_counts`,
which uses `StatevectorSampler` — and that primitive refuses dynamic (`if_test`) circuits:

```
QiskitError: 'StatevectorSampler cannot handle ControlFlowOp'
```

The teleportation circuit in §4 uses `with qc.if_test(...)`, so `ideal_counts(teleport, …)`
throws before a single shot runs. **Verified.**

**Root cause:** `StatevectorSampler` (and `Statevector`) are state-propagation tools with no
classical-control execution model. Dynamic circuits need an actual simulator/backend.

**Fix (verified, now in the guide):** detect control flow **by type** (`ControlFlowOp` —
covers `if_test`'s `IfElseOp` *and* `while_loop`/`for_loop`/`switch`), and route the ideal
reference through the **runtime `SamplerV2` over an ideal `AerSimulator`** (no noise model).
Aer executes the control flow, and going through `SamplerV2` preserves the per-register result
shape `res.data.<creg>` — so the dynamic path returns the *same* structure as the static one
(important for multi-register circuits like teleportation; a bare `AerSimulator().run()` would
give space-joined keys and break `getattr(res.data, creg)`). See **§7**.

```python
# Verified against the .venv:
#   RuntimeSampler(mode=AerSimulator()) runs the ABSTRACT (un-transpiled) dynamic circuit — no ISA needed.
#   per-register access preserved: res.data.out -> {'0': 512}, res.data.crz/.crx return separately.
{'0': 512}      # P(out=0) = 512/512, ideal teleportation success
```

---

### E2. The hardware/noisy branch crashes on any **unmeasured** circuit (`cregs[-1]` → IndexError)  ✅ FIXED in guide §7
In `_run_one`, the `spec.backend is not None` branch ends with:

```python
creg = circuit.cregs[-1].name      # <-- IndexError if circuit has no measurements
counts = getattr(res.data, creg).get_counts()
```

`ideal_counts` guards this (`if not qc.cregs: qc.measure_all()`), but `_run_one`'s
hardware/noisy branch has **no such guard**. So a bare `ghz_state(3)` (which the circuit zoo
returns *without* measurements) behaves inconsistently:

- `RunSpec(backend=None)` → works (ideal path measures internally),
- `RunSpec(backend=<real or Aer>)` → `IndexError: list index out of range`. **Verified.**

You also get a warning that the result will be empty because the transpiled circuit carried
no classical registers. This directly contradicts "takes *any* circuit" (§0, §7, §10) — it
only takes circuits the caller remembered to `measure_all()` first. The §7 usage example
happens to call `bell.measure_all()`, which is why the example masks the bug.

**Fix (verified):** measure once, centrally, *before* transpiling, and derive both the
reference and the observed counts from the same measured circuit. See §7.

```python
# GHZ-3 with no measure_all(), pushed through the fixed hardware branch:
{'111': 124, '000': 132}      # verified — no IndexError
```

---

### E3. Wording bug in §5.5 — `job.run()` does not exist  ✅ FIXED in guide §5.5
> "**Don't block.** `job.run()` returns immediately."

It's `sampler.run(...)` that returns a `job` immediately; `job` has no `.run()`. The retrieve
snippet just below is correct (`service.job(id)` → `.result()`). Cosmetic, but it will
confuse anyone copy-pasting.

---

### Non-issues that were checked and are actually FINE
Tested so you don't "fix" working code:

- **§5.4 `RuntimeSampler(mode=AerSimulator(...))`** — the comment *"SamplerV2 works on Aer
  too"* is **correct** in runtime 0.47.0. The runtime `SamplerV2` accepts a local Aer backend
  as `mode` and runs it. Verified (`{'11': 61, '00': 67}`). Do not change this to
  `BackendSamplerV2` thinking it's broken — though `BackendSamplerV2`/`qiskit_aer.primitives`
  are also valid and avoid depending on runtime behavior.
- **`from qiskit.transpiler import generate_preset_pass_manager`** (§5.2, §7) — valid in 2.4.1.
  The longer `qiskit.transpiler.preset_passmanagers` path also works. Both fine.
- **§2.2 "must have NO measurements" for `Statevector(qc)`** — correct and important:
  `Statevector` on a measured circuit raises `QiskitError: Cannot apply instruction with
  classical bits: measure`. Verified. Keep the warning.
- All other imports in the guide (`hellinger_fidelity`, `Statevector`, `StatevectorSampler`,
  `BackendSamplerV2`) resolve. Verified.

---

## Appendix — Reproduction

Every "verified" claim above was produced against `.venv` (qiskit 2.4.1 / ibm-runtime 0.47.0 /
aer 0.17.2). The failing cases (E1 `ControlFlowOp`, E2 `IndexError`) and the post-fix passes
were run locally on the Aer simulator — no QPU time, no network — so they're reproducible
offline. Install `qiskit-experiments` to additionally exercise §6.2 and §9.

---

