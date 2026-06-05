# Quantum Circuit Foundations Suite — Technical Build Guide

A complete guide to building a hands-on quantum computing project: Bell states, GHZ states, and teleportation, run across simulator and real hardware, with a reusable noise-characterization harness as the deliverable.

This guide assumes the toolchain as it stands in mid-2026. Two things changed recently and break most older tutorials, so they are worth flagging up front:

1. **The IBM Quantum Platform migrated to IBM Cloud.** The legacy `ibm_quantum` channel was sunset (July 2025). Authentication is now an **API key + an instance CRN**, and the channel is `ibm_quantum_platform`. Anything telling you to use `channel="ibm_quantum"` or a `hub/group/project` string is dead.
2. **The V2 primitives are the only supported execution path.** `execute()` is gone. `Sampler.run()` takes V1-style lists of circuits only via the V2 interface, returns `PrimitiveResult` objects, and **requires ISA (transpiled-to-backend) circuits** for real hardware.

Everything below targets **Qiskit 1.x / 2.x** (the V2 primitive API is identical across both) and `qiskit-ibm-runtime >= 0.42`.

---

## How to use this guide (scaffold / learning mode)

This guide is a **learning scaffold**, not a copy-paste reference: you implement the core code
yourself. Each section explains the physics and then hands you a **▶ YOUR TASK** box telling you
exactly which function to write and where to check it. The full code is intentionally *not*
shown here — it lives in `solutions/solution.py` / the answer key, so you try first and peek only if stuck.

**Files (set up once, all in `circuitsuite/`):**

| File | What it is | Do you edit it? |
|---|---|---|
| **`foundations.py`** | **The scaffold you fill in.** Stubs marked `# ✍️ YOU WRITE THIS` with TODO hints. | ✅ **yes — write your code here** |
| **`foundations.ipynb`** | Verify notebook: one write→run→check cell per function (PASS/FAIL + answer-key pointer). | run it; no editing |
| `solutions/solution.py` | The complete reference answer — check against this when stuck. | ❌ don't edit |
| `solutions/FOUNDATIONS_ANSWER_KEY.md` | Per-section concept answers + exact task code, and errata (tested bugs). | reference |

**The loop:** read a section here → implement its function in `foundations.py` → run the matching
verify cell in `foundations.ipynb` → check against the answer key. Repeat. Run `python
foundations.py` any time; it tells you which stub to implement next.

**What you write vs. what's already provided for you:**

| You write (in `foundations.py`) | Provided (boilerplate / plumbing) |
|---|---|
| `bell_state`, `ghz_state`, `teleportation_circuit`, `teleportation_verify_circuit` | `RunSpec`, `CharacterizationResult` |
| `_has_control_flow`, `ideal_counts` | `to_dataframe`, `depth_vs_fidelity`, `_calibration_snapshot` |
| `NoiseCharacterizationHarness._run_one`, `.characterize` | `connect`, `run_on_hardware`, demo + noise model |

**Two kinds of code blocks in this guide — know the difference:**

- **▶ YOUR TASK** boxes → code you **implement in `foundations.py`**. These are the deliverables.
- **🔬 TRY IT** blocks (and any other plain code block) → **runnable examples you paste into the
  Scratch cell at the bottom of `foundations.ipynb`** (a blank cell kept there for exactly this) to
  *see* a result and build intuition. They are **not** saved to `foundations.py`, and the verify
  notebook already automates the important checks. If a block isn't in a ▶ YOUR TASK box, you don't
  have to "put it" anywhere — just paste it into the Scratch cell and run it, or skip it.

---

## 0. Why this project exists (read this before coding)

The core project is small physics; the *point* is the harness — a small, reusable tool. By the end you want a class you can hand any circuit and any list of `(backend, qubit_layout)` pairs and get back fidelity, error rates, depth, and a comparison table.

One design choice carries real weight: **the fidelity metric you pick.** A cheap metric blind to phase errors (spoiler: Hellinger in the Z basis) will *look* fine while missing real damage to a state — so any automated process driven off a fidelity number (e.g. an optimizer rearranging two-qubit gates) can be silently misled by a phase-blind metric. Section 6 is where this gets decided.

So: build for reuse, and be honest in the harness about *what each fidelity number can and cannot see*.

---

## 1. Environment setup

### 1.1 Install

```bash
python -m venv qc && source qc/bin/activate     # or conda, your call
pip install \
  qiskit \
  qiskit-ibm-runtime \
  qiskit-aer \
  qiskit-experiments \
  matplotlib pylatexenc
```

- `qiskit` — the SDK: circuits, `quantum_info`, the local statevector primitives, the transpiler.
- `qiskit-ibm-runtime` — the client that talks to real IBM hardware (`QiskitRuntimeService`, `SamplerV2`).
- `qiskit-aer` — high-performance local simulator, including *noisy* simulation built from a real backend's calibration data. This is your bridge between "ideal sim" and "real hardware."
- `qiskit-experiments` — gives you `StateTomography`, `T1`, `T2Hahn`, `LocalReadoutError`, `StandardRB`. You need it for rigorous fidelity (Section 6) and the stretch goals.
- `pylatexenc` — only so `circuit.draw("mpl")` renders nicely.

### 1.2 Account setup

Create an API key at the IBM Quantum Platform dashboard (quantum.cloud.ibm.com → API keys). Copy it immediately — it is shown once. Optionally copy your **instance CRN** from the Instances page; providing it avoids an extra API round-trip and pins you to a specific instance.

> **⚙️ Where does this code go? Nowhere permanent — it's run-once setup, not a `foundations.py` function.**
>
> - **Recommended (skip the snippet):** copy `.env.example` → `.env`, fill in your key + CRN, and
>   the provided `connect()` in `foundations.py` loads them for you. Nothing to write.
> - **Manual route:** paste the snippet below into a **scratch Jupyter cell** (e.g. a temporary
>   cell in `foundations.ipynb`) or a `python` shell and run it **once**. It writes your
>   credentials to `~/.qiskit/qiskit-ibm.json` on disk — after that you can delete the cell and a
>   bare `QiskitRuntimeService()` picks them up.
>
> Either way, you only need credentials for the *real-hardware* part — the whole simulator project
> runs with no account at all.

Save credentials to disk once (run-once scratch cell — see the box above):

```python
from qiskit_ibm_runtime import QiskitRuntimeService

QiskitRuntimeService.save_account(
    channel="ibm_quantum_platform",   # NOT "ibm_quantum" — that channel is dead
    token="<YOUR_API_KEY>",
    instance="<YOUR_INSTANCE_CRN>",   # optional but recommended
    set_as_default=True,
    overwrite=True,
)
```

Then in every session just do:

```python
from qiskit_ibm_runtime import QiskitRuntimeService
service = QiskitRuntimeService()      # loads the saved default account
```

What's physically happening: nothing yet. `service` is just an authenticated handle to IBM's job queue and backend metadata. No qubits are touched until you call a primitive's `run()`.

### 1.3 A note on "sessions"

The runtime has three **execution modes**:

- **Job mode** — `Sampler(mode=backend)`. One job, goes into the shared queue, you wait. Use this for the core project. It's the cheapest in terms of reserved QPU time.
- **Batch mode** — `Batch(backend=backend)`. Submit many independent jobs that get scheduled together. Ideal for "run this circuit on 8 qubit layouts" — Section 9.
- **Session mode** — `Session(backend=backend)`. Reserves the QPU so your jobs run back-to-back without re-queuing. Great for tomography (many dependent circuits) but it *consumes your time budget while idle between jobs*, so don't open one and then go think.

> **Budget reality:** the free Open plan gives a limited monthly QPU-time allowance. Real-hardware shots are the scarce resource here, not your laptop. Default to the Aer simulator for development and spend hardware time deliberately. Every `print(job.job_id())` you can retrieve later instead of blocking is time saved.

---

## 2. Bell states

### 2.1 The four states and how to build them

The four Bell states are the maximally-entangled two-qubit basis:

```
|Φ+⟩ = (|00⟩ + |11⟩)/√2
|Φ−⟩ = (|00⟩ − |11⟩)/√2
|Ψ+⟩ = (|01⟩ + |10⟩)/√2
|Ψ−⟩ = (|01⟩ − |10⟩)/√2
```

There's one circuit template for all four. Take a computational-basis input `|a b⟩`, apply **H to q0**, then **CNOT(0→1)**. The map is:

| input `|a b⟩` | output |
|---|---|
| `|00⟩` | Φ+ |
| `|01⟩` | Ψ+ |
| `|10⟩` | Φ− |
| `|11⟩` | Ψ− |

> **▶ YOUR TASK — implement `bell_state(a, b)` in `foundations.py`.**
> Build a 2-qubit circuit: apply `x(0)`/`x(1)` per the input bits `a`,`b`, then `h(0)`, then
> `cx(0, 1)`. (Full hints are in the stub's TODO.)
> **Check:** run the §2 verify cell in `foundations.ipynb` → expected statevector & counts in
> **ANSWER_KEY §2**; full solution in `solutions/solution.py`.

Physically, line by line: the `x` gates choose *which* Bell state by setting the input bits. `h(0)` puts q0 into an equal superposition — this is the source of the "either both or neither" correlation. `cx(0,1)` is the entangler: it ties q1's value to q0's, so the two-qubit state can no longer be written as a product of single-qubit states. That non-factorizability *is* the entanglement.

### 2.2 Verify the state vector on the simulator

> **🔬 TRY IT — paste into a scratch cell in `foundations.ipynb`** (after the setup cell, so
> `f.bell_state` exists). This is exploration to *see* your circuit's amplitudes — it does **not**
> go in `foundations.py`, and the §2 verify cell already runs the probability check for you.

Before measuring anything, confirm the circuit produces the amplitudes you expect. `Statevector` computes the exact output of a measurement-free circuit:

```python
from qiskit.quantum_info import Statevector
import foundations as f

sv = Statevector(f.bell_state(0, 0))   # must have NO measurements for this
# round + cast to plain Python types so the output isn't cluttered with np.* wrappers:
print('amplitudes:', [complex(round(z.real, 3), round(z.imag, 3)) for z in sv.data])
print('probs:', {str(k): round(float(v), 3) for k, v in sv.probabilities_dict().items()})
# amplitudes: [(0.707+0j), 0j, 0j, (0.707+0j)]
# probs: {'00': 0.5, '11': 0.5}
```

This is your ground truth. `sv.data` is the full complex amplitude vector — note that Φ+ and Φ− differ only in the *sign* of the `|11⟩` amplitude. Hold onto that fact; it's the whole reason Section 6 is subtle.

### 2.3 Measure in the computational basis, theory vs. observed

> **🔬 TRY IT — another scratch-cell experiment** (not for `foundations.py`). Run it to *see* the
> measurement statistics of your Bell state. The same `StatevectorSampler` machinery is what your
> `ideal_counts` will wrap later in §7 — so this is also a preview of that.

Add measurements and run the *ideal* sampler (`StatevectorSampler`, the V2 reference primitive — it samples shots from the exact distribution, so it shows you sampling noise but zero hardware noise):

```python
from qiskit.primitives import StatevectorSampler
import foundations as f

qc_meas = f.bell_state(0, 0)
qc_meas.measure_all()               # adds a classical register named "meas"

sampler = StatevectorSampler()
result = sampler.run([qc_meas], shots=4096).result()[0]
counts = result.data.meas.get_counts()   # "meas" = the register name from measure_all()
print({str(k): int(v) for k, v in counts.items()})   # ~{'00': 2050, '11': 2046}
```

Two API points that trip people up on the V2 interface:
- `run()` takes a **list** of circuits (a list of "pubs") and returns a `PrimitiveResult`. Index `[0]` for the first circuit.
- Counts live under the **classical register's name**: `result.data.meas` because `measure_all()` names its register `meas`. If you use an explicit `ClassicalRegister(2, "c")`, it's `result.data.c`.

Theory vs. observed: ideal probabilities are `{00: 0.5, 11: 0.5}`. With 4096 shots, each count should land near 2048 with a spread of about `√(0.5·0.5·4096) ≈ 32`. Seeing `00` and `11` only (no `01`/`10`) confirms the correlation; the ~50/50 split confirms the superposition. **But notice what this measurement cannot tell you:** Φ+ and Φ− give *identical* `{00, 11}` Z-basis counts. The minus sign is invisible here. Flag this mentally — it returns with a vengeance in Section 6.

---

## 3. GHZ states

GHZ is the n-qubit generalization of Φ+: `(|00…0⟩ + |11…1⟩)/√2`. It's the natural stress test because it requires a *chain* of entangling gates, and on hardware each CNOT adds error and depth.

> **▶ YOUR TASK — implement `ghz_state(n)` in `foundations.py`.**
> `h(0)`, then a **linear chain** `cx(i, i+1)` for `i` in `range(n-1)` — *not* a star `cx(0, i)`
> (the chain reason is the design note just below).
> **Check:** §3 verify cell in `foundations.ipynb` → expected `{'0..0':0.5, '1..1':0.5}`;
> rationale in **ANSWER_KEY §3**; solution in `solutions/solution.py`.

**Design choice — chain vs. star.** You could entangle every qubit directly from q0 (`cx(0, i)` for all `i`), giving circuit depth ~constant. But real IBM devices have a *linear/heavy-hex* coupling map; non-adjacent CNOTs get compiled into SWAP cascades that *increase* depth and error. The linear chain `cx(i, i+1)` maps onto a path of physical qubits with no routing overhead. This is your first taste of "logical circuit ≠ executed circuit" — the gap between the circuit you write and the one the device actually runs.

> **🔬 TRY IT — scratch cell in `foundations.ipynb`** (not for `foundations.py`). Same idea as
> §2.2, for your GHZ. The §3 verify cell already automates this check.

Verify on the simulator the same way:

```python
from qiskit.quantum_info import Statevector
import foundations as f

probs = Statevector(f.ghz_state(3)).probabilities_dict()
print({str(k): round(float(v), 3) for k, v in probs.items()})   # {'000': 0.5, '111': 0.5}
```

**Where do you actually "run it on ideal / noisy / hardware"? Not here — that's the harness (§7).**
"Run GHZ-3 and GHZ-5 across ideal, a noisy Aer model, and two real backends" is *the core experiment*, and once you've built the harness it's **one call** — you do **not** wire up the runs
by hand in §3. Here in §3 you only **build the circuits** (`ghz_state(3)`, `ghz_state(5)`). The
running happens later like this (§7):

```python
# (this is a §7 preview — you'll have the harness by then; nothing to do in §3)
specs = [
    RunSpec(backend=None,      label="ideal"),       # StatevectorSampler under the hood
    RunSpec(backend=noisy_sim, label="aer_noise"),   # noisy Aer model — built in §5.4
    RunSpec(backend=backend_a, label="dev_a"),       # real backend
    RunSpec(backend=backend_b, label="dev_b"),       # real backend
]
harness.characterize(ghz_state(3), specs)
harness.characterize(ghz_state(5), specs)
```

The §7 verify cell already runs the ideal + noisy-Aer version for you. **What you'll see:** fidelity
falls off a cliff between n=3 and n=5 on hardware — more two-qubit gates (each a discrete error
event) and a longer time exposed to decoherence. That gap is the headline result of the core project
(expected numbers in **ANSWER_KEY §10 — Expected final output**).

---

## 4. Quantum teleportation

Teleportation moves an unknown one-qubit state from q0 to q2 using a shared Bell pair (q1, q2) and **two classical bits**. The protocol genuinely needs mid-circuit measurement and classical feedforward, so this is where you meet **dynamic circuits**.

> **▶ YOUR TASK — implement `teleportation_circuit(theta)` and `teleportation_verify_circuit(theta)` in `foundations.py`.**
> Registers: `QuantumRegister(3,"q")`, `ClassicalRegister(1,"crz")`, `ClassicalRegister(1,"crx")`.
> Four steps (mirroring the physics below): **(1)** `ry(theta, 0)`; **(2)** `h(1); cx(1, 2)`;
> **(3)** `cx(0, 1); h(0); measure(0,crz); measure(1,crx)`; **(4)** `with qc.if_test((crx,1)): x(2)`
> and `with qc.if_test((crz,1)): z(2)`. The `verify` variant appends `ry(-theta, 2)` + measure of q2.
> This is a **dynamic circuit** (`if_test`) — remember that for §7.
> **Check:** §4 verify cell in `foundations.ipynb` → ideal `P(out=0) ≈ 1.0`;
> step-by-step in **ANSWER_KEY §4**; solution in `solutions/solution.py`.

The physics, step by step:

- **Step 1** creates a known-but-arbitrary state `cos(θ/2)|0⟩ + sin(θ/2)|1⟩` on q0. We use a known `θ` so we can *verify* the result; the protocol itself never "knows" the state.
- **Step 2** builds the entangled resource. Without this shared Bell pair there is no teleportation — the classical bits alone carry no quantum information.
- **Step 3** is a Bell-basis measurement on q0+q1 (CNOT then H rotates the Bell basis into the computational basis, then we measure). This *destroys* the payload on q0 and projects Bob's q2 into one of four states related to the original by a Pauli.
- **Step 4** is the classical-communication step made literal. `with qc.if_test((crx, 1)):` means "if the measured bit `crx` is 1, apply X." This is true feedforward on hardware that supports dynamic circuits — the device reads a classical bit mid-execution and conditionally fires a gate.

> **Modern API note:** `c_if` is removed. Use `with qc.if_test((classical_register, value)):`. The condition compares a whole classical register to an integer.

> **Deferred-measurement alternative:** if a backend doesn't support dynamic circuits, you can replace Step 4 with `cx(1, 2)` and `cz(0, 2)` *before* measuring (principle of deferred measurement). It produces the same final statistics and runs anywhere, but it isn't "real" classical communication — note the distinction — this project does the protocol *with* real classical communication.

### 4.1 Did it actually work? (checking the teleported state)

You teleported the state `Ry(θ)|0⟩` from q0 to q2. How do you *confirm* q2 really ended up holding
it? Your first instinct might be "just measure q2" — but measuring in the normal (Z) basis only
tells you the **probabilities** of getting `0` vs `1`. It's blind to the state's *phase*, so it
can't fully prove the state is correct (the same blind spot the Bell states had in §2). You need a
cleverer check. There are two; **you've already built the first.**

#### (a) The "undo it" trick — simple, and it's your `teleportation_verify_circuit`

You *know* how the state was made: by rotating `|0⟩` with `Ry(θ)`. So if q2 truly holds `Ry(θ)|0⟩`,
applying the **opposite** rotation `Ry(−θ)` to q2 should rotate it straight back to `|0⟩`. Then you
measure q2: if teleportation worked, you get `0` almost every time; any `1`s are errors.

> Picture a dial: you turned it by θ, so turning it back by −θ returns it to the start. Landing on
> "0" every time means the state really was where it should be.

This is **exactly** the `qc.ry(-theta, 2)` + `qc.measure(2, out)` you added in `teleportation_verify_circuit`. Spelled out:

```python
qc = teleportation_circuit(theta=1.0)   # teleport Ry(1.0)|0> from q0 to q2
out = ClassicalRegister(1, "out")
qc.add_register(out)
qc.ry(-1.0, 2)          # undo the rotation on the receiver q2
qc.measure(2, out)      # if it worked, this reads 0 almost every time
```

**How to check it — run this** (it's exactly what the §4 verify cell does; paste into a notebook cell):

```python
from qiskit_aer.primitives import SamplerV2 as AerSampler
import foundations as f

qc = f.teleportation_verify_circuit(1.0)
counts = AerSampler().run([qc], shots=1024).result()[0].data.out.get_counts()
p0 = counts.get('0', 0) / sum(counts.values())
print("P(out=0) =", round(p0, 3))      # ≈ 1.0 on the simulator → teleportation succeeded
```

On a **real device** you'll get a bit less than 1.0 — that shortfall *is* the teleportation error.
**This `P(0)` is your headline teleportation result.** The one limitation: this trick only works
because you *know* θ (so you can undo it); it confirms *this* state, not an arbitrary unknown one.

#### (b) Full state tomography — rigorous, but optional (you can skip it)

To check *any* state — even an unknown one — you reconstruct the qubit's complete quantum state
instead of using the "undo" shortcut. You measure it many times in three directions (the X, Y, and Z
bases); from those statistics the `qiskit-experiments` library rebuilds its density matrix `ρ` and
computes the fidelity (overlap) with the ideal. Here it is on a **directly-prepared** `Ry(θ)|0⟩`, so
you can actually run it and see what it does:

```python
# pip install qiskit-experiments       (needed only for this optional part)
from qiskit import QuantumCircuit
from qiskit_experiments.library import StateTomography
from qiskit_aer import AerSimulator

prep = QuantumCircuit(1)
prep.ry(1.0, 0)                          # the state we want to reconstruct
result = StateTomography(prep).run(AerSimulator(), shots=2000).block_for_results()
fidelity = result.analysis_results("state_fidelity").value
print("state_fidelity =", round(float(fidelity), 3))    # ≈ 1.0
```

Aiming tomography at the *teleported* q2 specifically (a 3-qubit dynamic circuit) takes extra
layout setup and is **beyond the core project** — for the teleportation check, use (a). **This whole
(b) is optional**; skip it unless you want to see the rigorous, state-agnostic measure in action.

**Bottom line:** run (a) and look at `P(out=0)` — ≈1.0 on the simulator means teleportation worked.
That's the whole check. (b) is a nice-to-have you can add later.

---

## 5. Running on real hardware

> **Nothing in §5 is a ▶ YOUR TASK — you don't write any of this code.** Every mechanic here is
> *already implemented*; the blocks below just show what it does under the hood. **Where each piece
> lives:**
> - **§5.1 backend selection** (`least_busy` / `service.backend(...)`) → inside `connect()` +
>   `run_on_hardware()` (**provided** in `foundations.py`).
> - **§5.2 ISA transpile**, **§5.3 layout**, **§5.4 job submission** → inside the harness's `_run_one`
>   (the §7 method you write: `generate_preset_pass_manager(...)`, `initial_layout=spec.layout`,
>   `RuntimeSampler(mode=backend)`).
> - **§5.5 calibration snapshot** → `_calibration_snapshot` (**provided**).
>
> So to actually run on hardware you just call `run_on_hardware(your_circuit, ...)` — no new code.
>
> **⚠️ Three things below are explained but are NOT in the provided code** (optional extensions, not
> required): the `AerSimulator.from_backend(backend)` noisy rehearsal (§5.4 — the demo uses a simpler
> synthetic noise model; you *can* pass `RunSpec(backend=AerSimulator.from_backend(real))` yourself),
> and `Batch` submission + async `service.job(id)` retrieval (§5.5 — `run_on_hardware` simply waits
> for the result instead). Want any of those wired in? Say so and we'll add them.

### 5.1 Selecting a backend

```python
# Least-busy real device with at least 5 qubits:
backend = service.least_busy(operational=True, simulator=False, min_num_qubits=5)
print(backend.name, backend.num_qubits)

# Or list and inspect:
for b in service.backends(operational=True, simulator=False, min_num_qubits=5):
    print(b.name, b.num_qubits, "pending jobs:", b.status().pending_jobs)
```

For a *noise study* you usually want **two specific named backends** rather than always-least-busy, so your comparison table is reproducible:

```python
backend_a = service.backend("ibm_...")   # pick two real device names from your dashboard
backend_b = service.backend("ibm_...")
```

> 📍 **Already done for you — provided code.** Backend selection lives in `connect()` +
> `run_on_hardware()`. You don't pick backends by hand: call
> `run_on_hardware(circuit, backend_names=["ibm_...", "ibm_..."])`, or omit `backend_names` to use
> the least-busy device. The block above just shows what those functions do internally.

### 5.2 Transpiling to ISA circuits (mandatory for hardware)

Real backends only execute their native gate set (modern IBM Eagle/Heron devices use `rz, sx, x` plus a native two-qubit gate — `ecr` on Eagle, `cz` on Heron) on their physical coupling map. Your abstract `h`/`cx` circuit must be compiled to that. This is the **ISA (instruction-set-architecture) circuit**, and the V2 primitives reject anything else on hardware.

```python
from qiskit.transpiler import generate_preset_pass_manager

pm = generate_preset_pass_manager(backend=backend, optimization_level=1)
isa_circuit = pm.run(qc)            # qc must include its measurements
print("logical depth:", qc.depth(), " -> ISA depth:", isa_circuit.depth())
```

> 📍 **You write this in §7** — these two lines (`generate_preset_pass_manager(...)` then
> `pm.run(circuit)`) are the transpile step inside the harness's `_run_one` (the §7 ▶ YOUR TASK).
> §5.2 shows it in isolation so you understand it; in §7 you put it into `_run_one`.

`optimization_level` trades compile time for circuit quality: `0` = layout/route only (good for *controlled* experiments where you don't want the compiler rewriting your circuit), `1` = light optimization (default, sensible), `2`/`3` = aggressive (fewer gates, slower compile, and it may relocate your qubits). For the noise harness, **level 1** is the right default; use **level 0** when you're deliberately pinning exact qubits and gates and don't want surprises.

### 5.3 Manual vs. automatic qubit layout

This is the lever your whole stretch goal turns on.

- **Automatic:** omit `initial_layout`. The transpiler (`SabreLayout`/`VF2`) picks physical qubits, usually choosing low-error ones. Convenient, but the choice changes between runs and between recalibrations, so it's bad for controlled comparison.
- **Manual:** pin virtual→physical mapping with `initial_layout`. `initial_layout=[3, 4, 5]` means "put my logical q0,q1,q2 on physical qubits 3,4,5." This is what you want for "run the *same* circuit on *different* qubit subsets and see which physical qubits are best."

```python
# Pin logical qubits to specific physical qubits:
pm = generate_preset_pass_manager(
    backend=backend,
    optimization_level=1,
    initial_layout=[3, 4, 5],     # physical qubits to use, in logical-index order
)
isa_circuit = pm.run(qc)
```

> 📍 **You write this in §7 too** — `_run_one` passes `initial_layout=spec.layout` to the pass
> manager, so you set the layout per run via `RunSpec(layout=[3, 4, 5])`. §5.3 shows the transpiler
> argument by itself; the harness threads it through for you.

Pick adjacent physical qubits (use `backend.coupling_map`) so a GHZ chain or teleportation maps without SWAPs — otherwise the compiler inserts SWAPs and your "qubit choice" experiment is confounded by routing overhead.

### 5.4 Submitting jobs (and a noisy local rehearsal first)

Before spending hardware time, rehearse on a **noise model built from the real backend** using Aer. This catches bugs and gives you a free preview of the fidelity hit:

```python
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import SamplerV2 as Sampler

noisy_sim = AerSimulator.from_backend(backend)   # copies T1/T2, gate & readout errors
pm_sim = generate_preset_pass_manager(backend=noisy_sim, optimization_level=1)
isa_sim = pm_sim.run(qc)

sampler = Sampler(mode=noisy_sim)                # SamplerV2 works on Aer too
sampler.options.default_shots = 4096
counts = sampler.run([isa_sim]).result()[0].data.meas.get_counts()
```

> 📍 **Optional — NOT in the provided code.** The offline demo uses a simpler *synthetic* noise
> model (`_demo_noise_model`). To rehearse on a *real* backend's measured noise instead, build it
> once and hand it to the harness as a spec — no other change needed:
> `RunSpec(backend=AerSimulator.from_backend(real_backend), label="rehearsal")`.

Then the real thing:

```python
from qiskit_ibm_runtime import SamplerV2 as Sampler

sampler = Sampler(mode=backend)
sampler.options.default_shots = 4096
job = sampler.run([isa_circuit])
print("job id:", job.job_id())                  # SAVE THIS
```

> 📍 **You write this in §7** — `RuntimeSampler(mode=spec.backend).run([isa])` is the submission
> step inside `_run_one`. §5.4 shows it bare; the harness adds the result handling and fidelity.

### 5.5 Handling queue times and calibration drift

- **Don't block.** `sampler.run(...)` returns a job immediately. Persist `job.job_id()` to a file. Retrieve later from anywhere:
  ```python
  job = service.job("<job_id>")
  if job.status() == "DONE":
      counts = job.result()[0].data.meas.get_counts()
  ```
  > 📍 **Optional — NOT in the provided code.** `run_on_hardware` waits for the result and returns
  > it, so you don't manage job IDs yourself. Add this if you want fire-and-forget submission.
- **Submit in batches** when you have many circuits (Section 9) so they queue once:
  ```python
  from qiskit_ibm_runtime import Batch
  with Batch(backend=backend) as batch:
      sampler = Sampler(mode=batch)
      jobs = [sampler.run([c]) for c in isa_circuits]
  ```
  > 📍 **Optional — NOT in the provided code** (the harness submits one job per spec and waits).
- **Calibration drift** is a feature you're trying to *measure*, not just a nuisance. Record `backend.properties().last_update_date` (or per-qubit `qubit_properties`) and a UTC timestamp with every run, so a fidelity number is always paired with the calibration snapshot it was taken under. Two runs of the same circuit hours apart on the same qubits, with different fidelities, *is* your drift data (Section 9.2).
  > 📍 **This one IS done for you** — `_calibration_snapshot` (provided) records exactly this (per-qubit T1/T2/frequency + UTC timestamp) on every hardware run.

### 5.6 Actually running on hardware (the one call)

Everything above is the *mechanism*. To actually run on a real device, you don't touch any of it —
with your `.env` set up (§1.2), it's a single provided call (this **spends QPU time**):

```python
import foundations as f

# Least-busy device; saves the results table so you never re-spend QPU time on the same run:
df = f.run_on_hardware(f.ghz_state(3), save_csv="ghz3_hw.csv")
print(df)

# Or pin specific devices and sweep qubit layouts:
df = f.run_on_hardware(f.ghz_state(3), backend_names=["ibm_brisbane"], layouts=[[0, 1, 2], [3, 4, 5]])
```

> This is exactly the **last cell of `foundations.ipynb`** (left commented-out so it never spends QPU
> time by accident — uncomment when you're ready). `run_on_hardware` builds the `RunSpec` targets,
> transpiles, submits, snapshots calibration, and returns the same table as the simulator runs.

---

## 6. Fidelity measurement

### 6.1 What state fidelity actually means

> **Quick primer if "density matrix" is new.** An ideal circuit produces a *pure* state you can write
> as a vector `|ψ⟩`. A *noisy* state is a probabilistic mixture of vectors — you can't write it as one
> vector, so you use a **density matrix `ρ`**: a matrix whose **diagonal** holds the measurement
> probabilities (the populations, what counts measure) and whose **off-diagonal** entries encode the
> *phase relationships* (the "coherences") between basis states. A clean superposition has large
> off-diagonals; noise shrinks them toward zero (turning a superposition into a classical mixture).
> Fidelity `⟨ψ|ρ|ψ⟩` asks "how much of `ρ` is the state I wanted" — 1.0 = perfect, 0 = orthogonal.

State fidelity between an ideal pure target `|ψ⟩` and an actual (possibly mixed) hardware state `ρ` is

```
F(|ψ⟩, ρ) = ⟨ψ| ρ |ψ⟩
```

It's the probability that the noisy state passes a test for being `|ψ⟩`: 1.0 = perfect, 0 = orthogonal. The subtlety is that `ρ` is a full density matrix — it has off-diagonal (coherence) terms that encode *phase*. Any fidelity estimator that only looks at the diagonal (i.e., only Z-basis populations) is throwing away exactly the information that distinguishes a coherent superposition from a classical mixture.

### 6.2 Two estimators, and the trap between them

> **Nothing to implement in §6 — it's the *concept* behind the harness's fidelity number.** Hellinger
> is the default and the only estimator the harness uses by default (`fidelity_fn=hellinger_fidelity`,
> **provided**; your `_run_one` just calls `self.fidelity_fn(...)`). §6's real payload is the **trap**
> below — *why* that cheap default is phase-blind — so you know when a phase-aware metric
> is needed.
>
> **Want the phase-aware metrics? They're provided as OPTIONAL extras (verified).**
> `direct_ghz_fidelity()` (ideal GHZ → 1.0) and `tomography_fidelity()` (Bell → ~1.0) live as working
> functions in `solutions/solution.py`, and **commented-out in `foundations.py`** — uncomment to use.
> **Caveat:** they run their *own* extra circuits (parity sweeps / 3ⁿ basis rotations), so they are
> **not** drop-in `fidelity_fn`s (those only see Z-basis counts) — call them directly on a
> sampler/backend, not via `NoiseCharacterizationHarness(fidelity_fn=...)`. Neither is required for
> the core project.

**Hellinger fidelity — cheap, classical, phase-blind.**
`hellinger_fidelity(ideal_counts, observed_counts)` compares two *classical probability distributions* (count histograms). One circuit, one measurement setting.

```python
from qiskit.quantum_info import hellinger_fidelity
f_h = hellinger_fidelity(ideal_counts, observed_counts)
```

Here's the trap, and it's the single most important conceptual point in this project. For Φ+, the ideal Z-basis distribution is `{00: 0.5, 11: 0.5}`. But the *classically correlated mixture* `(|00⟩⟨00| + |11⟩⟨11|)/2` — which has **zero entanglement** — produces the *identical* distribution. Hellinger fidelity in the Z basis cannot tell them apart. It also can't see the Φ+ vs. Φ− sign. So a circuit that has totally lost its phase coherence can still score Hellinger ≈ 1.0. **Hellinger fidelity in a single basis is a populations check, not a state fidelity.** It's a fine fast sanity/diagonal metric; it is *not* evidence of a correct quantum state.

**State tomography — rigorous, expensive, phase-aware.**
Measure in all `3ⁿ` Pauli-basis combinations, reconstruct `ρ`, compute `⟨ψ|ρ|ψ⟩`. This is the real thing.

```python
from qiskit_experiments.library import StateTomography

# prep_circuit prepares the target state WITHOUT measurements
tomo = StateTomography(prep_circuit, physical_qubits=[3, 4])
tomo_data = tomo.run(backend, shots=4096).block_for_results()
F = tomo_data.analysis_results("state_fidelity").value
```

`StateTomography` generates the `3ⁿ` basis-rotated circuits for you, runs them, and does the (constrained least-squares / MLE) reconstruction. The cost is the `3ⁿ` scaling: fine for Bell (9 circuits) and GHZ-3 (27), painful by GHZ-5 (243), and the reconstruction itself gets expensive in memory.

**A middle path for GHZ (direct fidelity).** For GHZ specifically, `F = (P + C)/2`, where `P` is the summed Z-basis population of `|0…0⟩` and `|1…1⟩` (one setting) and `C` is the coherence amplitude extracted from a parity oscillation (a small sweep of `Rz(φ)` followed by an all-X basis measurement). This gives a true, phase-sensitive fidelity from `O(n)` settings instead of `3ⁿ`. **It's provided for you** as `direct_ghz_fidelity()` (working in `solutions/solution.py`, commented-out in `foundations.py`; verified ideal GHZ → 1.0) — see the box at the top of §6.2.

### 6.3 Which to use, and how many shots

| | Hellinger (Z only) | Direct (GHZ `P+C`) | Full tomography |
|---|---|---|---|
| Settings | 1 | ~O(n) | 3ⁿ |
| Sees phase? | No | Yes | Yes |
| Distinguishes entanglement from mixture? | No | Yes | Yes |
| Good for | fast diagonal sanity, screening | GHZ/Bell on hardware | rigorous fidelity, small n |

For the **harness default**, Hellinger is the injected `fidelity_fn` — fast, fine for screening. The phase-aware estimators (`direct_ghz_fidelity`, `tomography_fidelity`) are provided as *standalone* calls rather than `fidelity_fn`s, because they run their own extra circuits (a counts→float `fidelity_fn` can't). If you ever optimize two-qubit gate structure against a fidelity number, you'll *want* a phase-aware one — otherwise the process can "improve" the score while destroying coherence — so you'd call those directly (or give the harness a richer hook than `fidelity_fn`).

**Shots.** Statistical error on an estimated probability `p` is `≈ √(p(1−p)/N)`. So error shrinks as `1/√N`: going 1024 → 4096 halves the noise. Defaults:
- `1024` — quick screening / development.
- `4096` — solid default for fidelity comparison (≈1.5% error on a 0.5 probability).
- `8192–20000` — tomography or when you need tight error bars to resolve small backend differences.

Don't over-spend shots to fight *hardware* noise — beyond a few thousand, shot noise stops being the limiting factor; T1/T2 decoherence and gate error dominate, and those don't shrink with more shots.

---

## 7. The noise-characterization harness

This is the deliverable's engine. Design goals: (1) take *any* circuit, (2) run it across a list of `(backend, layout)` specs, (3) pluggable fidelity estimator, (4) log everything with calibration context, (5) emit a comparison table and a depth-vs-fidelity curve.

> **▶ YOUR TASK — write four functions in `foundations.py`, in this order.** Each has a stub
> (`# ✍️ YOU WRITE THIS`) with hints and a verify cell in `foundations.ipynb`. The dataclasses
> (`RunSpec`, `CharacterizationResult`) and the helpers (`to_dataframe`, `depth_vs_fidelity`,
> `_calibration_snapshot`) are **already provided** — you don't touch those.
>
> | # | Write this | What it does, in plain terms | Verify cell |
> |---|---|---|---|
> | 1 | `_has_control_flow(qc)` | `True` if the circuit has an `if_test` (i.e. it's a dynamic circuit, like teleportation). **One line.** | §7 control-flow |
> | 2 | `ideal_counts(circuit, shots)` | The noise-free "correct answer" you compare hardware against. Uses #1 to pick the right sampler — a dynamic circuit can't use `StatevectorSampler` (**ANSWER_KEY E1**). | §7 control-flow |
> | 3 | `_run_one(circuit, spec, ref, shots)` | Run the circuit on **one** target and return **one** result row. Its `spec.backend is not None` branch is where the §5 mechanics live: transpile (§5.2), `initial_layout=spec.layout` (§5.3), `RuntimeSampler(mode=spec.backend)` submit (§5.4). Measure *before* transpiling (**ANSWER_KEY E2**). | §7 harness |
> | 4 | `characterize(circuit, specs)` | Compute `ideal_counts` once, then loop `_run_one` over **every** target; return the table. | §7 harness |
>
> Stuck on any one? The exact code is in **ANSWER_KEY §7** and `solutions/solution.py`.

Why it's shaped this way (worth reading before you code):

- **`RunSpec` decouples "what to run" from "where."** A backend of `None` means the ideal sampler, so the same loop produces your reference and your noisy points — the ideal is just another row in the table.
- **`fidelity_fn` is injected, not hardcoded.** Default Hellinger for speed; later you can pass a tomography-based callable, or whatever metric a downstream analysis needs. This is the one design decision that makes the harness genuinely reusable.
- **Every hardware record carries a calibration snapshot + UTC timestamp.** This is what turns "I got 0.82 fidelity" into "I got 0.82 on qubits [3,4,5] when T1 was 180 µs at 14:32 UTC" — the difference between a number and data.
- **`measurement_error_rate` here is a cheap proxy** (mass on impossible bitstrings). For the rigorous version, replace it with a `LocalReadoutError` experiment (Section 9) — but keep the proxy as a zero-cost default.

> **🔬 TRY IT — after all four functions pass.** Using the harness is one call:
> `characterize(circuit, targets)`, where `targets` is a list of `RunSpec`s and `backend=None` is the
> ideal reference. It returns a results table. Paste this into the **Scratch cell** at the bottom of
> `foundations.ipynb`:

```python
import foundations as f

harness = f.NoiseCharacterizationHarness()
df = harness.characterize(f.bell_state(0, 0), [f.RunSpec(backend=None, label="ideal")])
print(df)        # one row → circuit: bell_00, target: ideal, fidelity ≈ 1.0
```

To compare *across* circuits and add a noisy target, you pass more `RunSpec`s and loop over circuits
— and **the §7 harness verify cell already does exactly that** (Bell, GHZ-3, GHZ-5, teleportation ×
ideal + noisy Aer). Just run that cell to see the full comparison table and the depth-vs-fidelity plot.

> **To add real hardware**, put a real-backend `RunSpec` in the list — *same call, no new code*:
> `f.RunSpec(backend=service.backend("ibm_..."), layout=[0, 1], label="dev")`. Or call
> `f.run_on_hardware(circuit, backend_names=[...])`, which builds the targets for you.

Because `characterize` takes any `QuantumCircuit`, the *same* call handles Bell, GHZ-3, GHZ-5, and teleportation — that's the modularity the project is built around.

---

## 8. Interpreting results

### 8.1 What T1 and T2 mean

- **T1 (relaxation / amplitude damping):** the timescale over which an excited qubit `|1⟩` decays to `|0⟩` by leaking energy. It sets how long *populations* survive.
- **T2 (dephasing / coherence):** the timescale over which a *superposition* keeps its relative phase. It governs the off-diagonal density-matrix terms — the part Hellinger-in-Z can't see. Physically `T2 ≤ 2·T1`: dephasing is always at least as fast as relaxation, because relaxation itself destroys phase.

The link to fidelity: a circuit that finishes well inside T1 and T2 keeps its state; one whose execution time approaches them decoheres. GHZ-5 has both more two-qubit gates (each a discrete error event) *and* a longer wall-clock duration (more decoherence) than GHZ-3 — which is why its fidelity drops. T2, not T1, is usually the binding constraint for entangled states, because entanglement lives in the phases.

### 8.2 Reading T1/T2 and errors via the BackendV2 properties API

> **🔬 Analysis snippets (paste into the Scratch cell of `foundations.ipynb`, not `foundations.py`).**
> §8.2 reads a backend's calibration; §8.3 plots harness `records`. **Both run offline** here because
> they use a *fake* backend — a stand-in that ships with real device calibration data. On real
> hardware, swap `FakeManilaV2()` for `connect().backend("ibm_...")`.

```python
# A fake backend ships with realistic calibration, so this runs offline (no account needed).
from qiskit_ibm_runtime.fake_provider import FakeManilaV2
backend = FakeManilaV2()                   # on hardware: connect().backend("ibm_...")

# Per-qubit coherence and frequency (BackendV2 — the modern path):
qp = backend.qubit_properties(0)
print("T1 (s):", qp.t1, " T2 (s):", qp.t2, " freq (Hz):", qp.frequency)

# Readout error & duration from the Target:
target = backend.target
meas = target["measure"][(0,)]            # InstructionProperties for measuring qubit 0
print("readout error:", meas.error, " readout duration (s):", meas.duration)

# Two-qubit gate error — the native gate name varies (ecr on Eagle, cz on Heron):
twoq = next(g for g in ("ecr", "cz", "cx") if g in target.operation_names)
print(f"{twoq}(0,1) error:", target[twoq][(0, 1)].error)
```

`backend.properties()` (the BackendV1 object with `.t1(q)`, `.t2(q)`, `.readout_error(q)`, `.gate_error(...)`) still works on IBM runtime backends and is convenient, but it's the deprecated path — prefer `qubit_properties` and `target` for code you want to keep.

Note units: T1/T2 are in **seconds** (so ~`1.8e-4` is 180 µs); frequencies in Hz; errors are probabilities in `[0, 1]`.

### 8.3 Correlating qubit quality with observed fidelity

This is the analysis payoff. For each `RunSpec` you ran, pull the layout's worst (max) two-qubit gate error, worst readout error, and min T2, then scatter them against the observed fidelity:

```python
import matplotlib.pyplot as plt
import pandas as pd
import foundations as f
from qiskit_ibm_runtime.fake_provider import FakeManilaV2

# Run GHZ-3 on several qubit layouts so each record carries that layout's calibration.
# (A fake backend has calibration, so this runs offline; on hardware use a real backend.)
fake = FakeManilaV2()
harness = f.NoiseCharacterizationHarness(default_shots=2000)
for layout in ([0, 1, 2], [1, 2, 3], [2, 3, 4]):
    harness.characterize(f.ghz_state(3), [f.RunSpec(backend=fake, layout=layout, label=f"q{layout}")])

# Correlate min-T2 of the used qubits against observed fidelity:
rows = []
for r in harness.records:
    if not r.calibration or "error" in r.calibration:
        continue
    t2s = [q["t2_s"] for q in r.calibration.values()]
    rows.append({"target": r.target, "fidelity": r.fidelity, "min_t2_s": min(t2s)})

corr = pd.DataFrame(rows)
plt.scatter(corr["min_t2_s"], corr["fidelity"])
plt.xlabel("min T2 across used qubits (s)"); plt.ylabel("observed fidelity")
```

(On a *fake* backend the qubits are similar, so the spread is small; on **real** hardware, where
qubits genuinely differ, you'll see the trend.) Expect a positive trend: lower min-T2 and higher
two-qubit error → lower fidelity. The trend won't be perfect (SPAM, crosstalk, drift all add scatter), and *that imperfection is itself a finding* — it's exactly why picking qubits from live calibration data can beat a static heuristic. Report the rank correlation, not a fitted line; you have few points and a monotone relationship is the honest claim.

> What this proves and doesn't: this demonstrates you can run real hardware and *observe* noise across backends and qubits. It does **not** validate any noise *model's* accuracy, and it says nothing about error-mitigation effectiveness — don't claim either.

---

## 9. Stretch goals

> **Optional — not required for the core project.** Everything in §9 builds on your *finished* harness
> and just calls it in new ways (**no new functions to write**). **Paste these into the Scratch cell
> of `foundations.ipynb`.** They run **offline** here using a *fake* backend (a stand-in that ships
> with real calibration data); on real hardware, swap `FakeManilaV2()` for `connect().backend("ibm_...")`.

### 9.1 Best-qubit search on one backend

Run the *same* circuit across different physical qubit pairs and see which is best. (On real
hardware you'd wrap submission in `Batch` so all layouts queue at once — not needed offline.)

```python
import foundations as f
from qiskit_ibm_runtime.fake_provider import FakeManilaV2

backend = FakeManilaV2()                       # on hardware: connect().backend("ibm_...")
candidate_layouts = [[0, 1], [1, 2], [2, 3], [3, 4]]   # adjacent pairs (see backend.coupling_map)
specs = [f.RunSpec(backend=backend, layout=lay, label=f"q{lay}") for lay in candidate_layouts]

harness = f.NoiseCharacterizationHarness(default_shots=2000)
df = harness.characterize(f.bell_state(0, 0), specs)
best = df.sort_values("fidelity", ascending=False).iloc[0]
print("best layout:", best["target"], "fidelity:", round(best["fidelity"], 3))
```

Cross-check the empirical winner against the calibration-predicted winner (lowest two-qubit +
readout error from §8.2). When they disagree, you've found a case where static calibration data
misranks qubits — the motivating example for a learned policy.

For *measured* per-qubit characterization (instead of reading reported calibration), run the
dedicated experiments — `LocalReadoutError` also runs offline on a fake backend:

```python
from qiskit_experiments.library import LocalReadoutError   # also: T1, T2Hahn, StandardRB
from qiskit_ibm_runtime.fake_provider import FakeManilaV2

data = LocalReadoutError(physical_qubits=[0, 1]).run(FakeManilaV2(), shots=1000).block_for_results()
print(data.analysis_results(0).value.assignment_matrix())   # the measured readout-error matrix
```

These give measured T1, T2, readout-assignment matrices, and randomized-benchmarking gate error
directly, instead of the (possibly stale) reported calibration.

### 9.2 Tracking calibration drift over time

Run the *same* circuit on the *same* layout repeatedly and watch fidelity move over time.
**In a real study you'd space the runs hours apart** (`time.sleep(60*60*3)`); the demo below just
runs a few back-to-back to show the mechanism — the harness timestamps every record.

```python
import foundations as f
from qiskit_ibm_runtime.fake_provider import FakeManilaV2

backend = FakeManilaV2()
harness = f.NoiseCharacterizationHarness(default_shots=2000)
for _ in range(3):              # real study: add time.sleep(60*60*3) between runs, over many hours
    harness.characterize(f.ghz_state(3), [f.RunSpec(backend=backend, layout=[0, 1, 2], label="drift")])

drift = harness.to_dataframe()
drift = drift[drift["target"] == "drift"]
print(drift[["target", "fidelity", "timestamp"]].to_string(index=False))
# on real hardware, plot drift["timestamp"] vs drift["fidelity"] and overlay snapshot T2 for the dips
```

(A fake backend's calibration is static, so fidelity won't truly drift here — but the mechanism,
timestamped records you can plot over time, is exactly what you'd use on real hardware.) The harness
already timestamps and snapshots every record, so this needs no new machinery.

---

## 10. What you've built (the deliverable)

By the end this isn't a one-off script — it's a small, reusable noise-characterization toolkit, in
two files you already have:

- **`foundations.py`** — the importable module: your circuit zoo (`bell_state`, `ghz_state`,
  `teleportation_circuit`) plus the harness (`RunSpec`, `NoiseCharacterizationHarness`,
  `ideal_counts`, `run_on_hardware`). This is the part you reuse and `import` elsewhere — it *is* the
  reusable module (there's no separate `harness.py` to make).
- **`foundations.ipynb`** — the human-readable demonstration: implement each piece, verify it (the
  PASS/FAIL cells), and run the comparison across ideal / noisy / (optionally) real backends.

### What it produces
- **A backend comparison table** — rows `(circuit, target, layout)`, columns: fidelity,
  measurement-error rate, logical depth, ISA depth, timestamp — from `harness.to_dataframe()`.
- **A depth-vs-fidelity plot** — fidelity falling as ISA depth grows (Bell < GHZ-3 < GHZ-5) —
  `harness.depth_vs_fidelity()`.
- **A fidelity-vs-qubit-quality scatter** (§8.3).
- **(Stretch)** a best-qubit ranking and a drift time series (§9).
- **Saved results** — `run_on_hardware(..., save_csv=...)` writes the table to disk so you never
  re-spend QPU time re-analyzing the same run.

### Why it's reusable — three deliberate choices
- **`characterize(circuit, specs)` takes *any* circuit.** New circuits are just new arguments — no
  harness changes.
- **`fidelity_fn` is injected** (not hardcoded). Swap Hellinger for any metric in one line, without
  touching the harness (§6).
- **Every record is self-describing** — circuit, target, shots, depths, fidelity, error, timestamp,
  calibration — so the same table and plots work unchanged on new experiments.
