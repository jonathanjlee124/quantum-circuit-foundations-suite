"""
Quantum Circuit Foundations Suite — SCAFFOLD (you implement the TODOs).

This is the file you write your code in. Functions marked  # ✍️ YOU WRITE THIS
are stubs that raise NotImplementedError — implement them, then check your work:

    - Full reference code : solutions/solution.py  (same function names) and
                            solutions/FOUNDATIONS_ANSWER_KEY.md  Part III (complete listing)
    - Concepts / expected outputs : solutions/FOUNDATIONS_ANSWER_KEY.md  Part II (per §)
    - The teaching walkthrough     : FOUNDATIONS.md  (the matching section)

Boilerplate (dataclasses, to_dataframe, plotting, hardware plumbing) is already
written for you — focus on the physics + harness logic.

How to work:
    python foundations.py        # runs the demo; tells you the next stub to implement
    # or import into foundations.ipynb and use the verify cells.

Verified target versions: qiskit 2.4.1, qiskit-ibm-runtime 0.47.0, qiskit-aer 0.17.2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

import pandas as pd

from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister
from qiskit.circuit import ControlFlowOp
from qiskit.quantum_info import hellinger_fidelity
from qiskit.primitives import StatevectorSampler
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2 as RuntimeSampler


# =========================================================================== #
# 1. Circuit zoo  —  guide §2, §3, §4   |   check: ANSWER_KEY Part II §2/§3/§4
# =========================================================================== #
def bell_state(a: int = 0, b: int = 0) -> QuantumCircuit:           # ✍️ YOU WRITE THIS
    """Prepare a Bell state from computational-basis input |a b>.

    Target map:  |00>->Phi+, |01>->Psi+, |10>->Phi-, |11>->Psi-.

    TODO:
      1. make a 2-qubit QuantumCircuit (name it f"bell_{a}{b}")
      2. if a: x(0)      # selects the relative-phase (minus) family
      3. if b: x(1)      # selects the |01>/|10> (Psi) family
      4. h(0)            # superposition source
      5. cx(0, 1)        # entangler
      6. return it
    Check: ANSWER_KEY Part II §2 (expected statevector/counts) and solutions/solution.py.
    """
    raise NotImplementedError("Implement bell_state — see TODO above.")


def ghz_state(n: int) -> QuantumCircuit:                            # ✍️ YOU WRITE THIS
    """n-qubit GHZ via a LINEAR CX chain (topology-friendly: no SWAP overhead).

    TODO:
      1. n-qubit QuantumCircuit (name f"ghz_{n}")
      2. h(0)
      3. for i in range(n - 1): cx(i, i + 1)     # the chain, NOT cx(0, i) star
      4. return it
    Why chain not star: ANSWER_KEY Part II §3. Expected probs: {'0..0':0.5,'1..1':0.5}.
    """
    raise NotImplementedError("Implement ghz_state — see TODO above.")


def teleportation_circuit(theta: float) -> QuantumCircuit:          # ✍️ YOU WRITE THIS
    """Teleport Ry(theta)|0> from q0 to q2 with real classical feedforward.

    Registers: QuantumRegister(3,"q"); ClassicalRegister(1,"crz"); ClassicalRegister(1,"crx").
    TODO (4 steps, see guide §4):
      1. ry(theta, 0)                         # payload on q0
      2. h(1); cx(1, 2)                       # Bell pair (q1,q2)   [barrier() optional]
      3. cx(0, 1); h(0); measure(0,crz); measure(1,crx)   # Alice's Bell-basis measure
      4. with qc.if_test((crx, 1)): qc.x(2)   # Bob's conditional X
         with qc.if_test((crz, 1)): qc.z(2)   # Bob's conditional Z
      return the circuit (do NOT measure q2 here — that's the verify variant below).
    Check: ANSWER_KEY Part II §4. NOTE: this is a DYNAMIC circuit (if_test).
    """
    raise NotImplementedError("Implement teleportation_circuit — see TODO above.")


def teleportation_verify_circuit(theta: float) -> QuantumCircuit:   # ✍️ YOU WRITE THIS
    """teleportation_circuit + inverse-preparation test (guide §4.1a).

    TODO:
      1. qc = teleportation_circuit(theta)
      2. add ClassicalRegister(1, "out"); qc.add_register(out)
      3. qc.ry(-theta, 2)        # undo the known prep on the receiver q2
      4. qc.measure(2, out); qc.name = "teleport_verify"; return qc
    Ideal result: P(out=0) ~ 1.0. Check: ANSWER_KEY Part II §4.
    """
    raise NotImplementedError("Implement teleportation_verify_circuit — see TODO above.")


# =========================================================================== #
# 2. Reference distribution  —  guide §7 (E1 fix)  |  check: ANSWER_KEY Part I E1
# =========================================================================== #
def _has_control_flow(qc: QuantumCircuit) -> bool:                  # ✍️ YOU WRITE THIS
    """True if the circuit has any dynamic construct (if/while/for/switch).

    TODO: return True if ANY instruction's .operation isinstance ControlFlowOp.
          (Detect by TYPE, not name — if_test compiles to IfElseOp.)
          one-liner: any(isinstance(instr.operation, ControlFlowOp) for instr in qc.data)
    Why this matters: ANSWER_KEY Part I E1.
    """
    raise NotImplementedError("Implement _has_control_flow — see TODO above.")


def ideal_counts(circuit: QuantumCircuit, shots: int) -> dict:      # ✍️ YOU WRITE THIS
    """Exact, NOISE-FREE reference distribution for the circuit.

    The subtlety (ANSWER_KEY Part I E1): StatevectorSampler is the clean exact
    reference for STATIC circuits but CANNOT run ControlFlowOp. For DYNAMIC
    circuits, route through RuntimeSampler over an ideal AerSimulator (no noise
    model) — and going through SamplerV2 keeps the per-register res.data.<creg> shape.

    TODO:
      1. qc = circuit.copy(); if not qc.cregs: qc.measure_all()
      2. creg = qc.cregs[-1].name
      3. if _has_control_flow(qc):
             sampler = RuntimeSampler(mode=AerSimulator())
             sampler.options.default_shots = shots
             res = sampler.run([qc]).result()[0]
         else:
             res = StatevectorSampler().run([qc], shots=shots).result()[0]
      4. return getattr(res.data, creg).get_counts()
    Check: solutions/solution.py / ANSWER_KEY Part III.
    """
    raise NotImplementedError("Implement ideal_counts — see TODO above.")


# =========================================================================== #
# 3. Harness  —  guide §7   |   check: ANSWER_KEY Part II §7 + Part I E2
# --------------------------------------------------------------------------- #
# RunSpec and CharacterizationResult are PROVIDED (boilerplate). You implement
# NoiseCharacterizationHarness._run_one and .characterize below.
# =========================================================================== #
@dataclass
class RunSpec:
    """PROVIDED. One execution target: a backend plus an optional fixed qubit layout."""
    backend: object                       # real backend, Aer, or None for ideal sim
    layout: Optional[list] = None         # physical qubits, logical-index order
    label: str = ""

    def name(self) -> str:
        bname = "ideal" if self.backend is None else self.backend.name
        lay = "" if self.layout is None else f"@{self.layout}"
        return self.label or f"{bname}{lay}"


@dataclass
class CharacterizationResult:
    """PROVIDED. One row of the comparison table."""
    circuit_name: str
    target: str
    shots: int
    logical_depth: int
    isa_depth: int
    fidelity: float
    measurement_error_rate: float
    timestamp: str
    calibration: dict = field(default_factory=dict)


class NoiseCharacterizationHarness:
    """Run any measured circuit across (backend, layout) specs and tabulate noise."""

    def __init__(self,
                 fidelity_fn: Callable[[dict, dict], float] = hellinger_fidelity,
                 default_shots: int = 4096,
                 optimization_level: int = 1):
        # PROVIDED.
        self.fidelity_fn = fidelity_fn        # PLUGGABLE: swap in a tomography-based fn later
        self.default_shots = default_shots
        self.optimization_level = optimization_level
        self.records: list[CharacterizationResult] = []

    def _run_one(self, circuit, spec: RunSpec, ref: dict, shots: int):   # ✍️ YOU WRITE THIS
        """Run `circuit` on one spec and return a CharacterizationResult.

        TODO (guide §7; the two fixes are ANSWER_KEY Part I E1 & E2):
          1. E2 FIX — measure BEFORE transpiling so the hardware branch never indexes
             an empty cregs list:
                 circuit = circuit.copy()
                 if not circuit.cregs: circuit.measure_all()
          2. if spec.backend is None:           # ideal target
                 counts = ideal_counts(circuit, shots); isa_depth = circuit.depth(); calib = {}
             else:                              # real/Aer backend
                 pm = generate_preset_pass_manager(backend=spec.backend,
                          optimization_level=self.optimization_level, initial_layout=spec.layout)
                 isa = pm.run(circuit); isa_depth = isa.depth()
                 sampler = RuntimeSampler(mode=spec.backend); sampler.options.default_shots = shots
                 res = sampler.run([isa]).result()[0]
                 counts = getattr(res.data, circuit.cregs[-1].name).get_counts()
                 calib = self._calibration_snapshot(spec)
          3. fidelity = self.fidelity_fn(ref, counts)
          4. meas_err proxy = (mass on bitstrings not in ref) / total shots
          5. return CharacterizationResult(... all fields ..., timestamp=datetime.now(timezone.utc).isoformat())
        Check: solutions/solution.py / ANSWER_KEY Part III.
        """
        raise NotImplementedError("Implement _run_one — see TODO above.")

    def _calibration_snapshot(self, spec: RunSpec) -> dict:
        """PROVIDED. Pair every fidelity number with the calibration it was taken under."""
        snap = {}
        try:
            qubits = spec.layout or list(range(spec.backend.num_qubits))[:4]
            for q in qubits:
                qp = spec.backend.qubit_properties(q)
                snap[q] = {"t1_s": qp.t1, "t2_s": qp.t2, "freq_hz": qp.frequency}
        except Exception as e:
            snap["error"] = str(e)
        return snap

    def characterize(self, circuit: QuantumCircuit, specs: list[RunSpec],
                     shots: Optional[int] = None) -> pd.DataFrame:        # ✍️ YOU WRITE THIS
        """Run `circuit` across all specs, store records, return the table.

        TODO:
          1. shots = shots or self.default_shots
          2. ref = ideal_counts(circuit, shots)     # ground truth, ONCE per circuit
          3. for spec in specs: self.records.append(self._run_one(circuit, spec, ref, shots))
          4. return self.to_dataframe()
        Check: solutions/solution.py / ANSWER_KEY Part III.
        """
        raise NotImplementedError("Implement characterize — see TODO above.")

    def to_dataframe(self) -> pd.DataFrame:
        """PROVIDED."""
        return pd.DataFrame([{
            "circuit": r.circuit_name, "target": r.target, "shots": r.shots,
            "logical_depth": r.logical_depth, "isa_depth": r.isa_depth,
            "fidelity": r.fidelity, "meas_err": r.measurement_error_rate,
            "timestamp": r.timestamp,
        } for r in self.records])

    def depth_vs_fidelity(self, ax=None):
        """PROVIDED."""
        import matplotlib.pyplot as plt
        df = self.to_dataframe()
        ax = ax or plt.subplots(figsize=(6, 4))[1]
        for target, g in df.groupby("target"):
            ax.scatter(g["isa_depth"], g["fidelity"], label=target)
        ax.set_xlabel("ISA circuit depth")
        ax.set_ylabel("fidelity")
        ax.set_title("Depth vs. fidelity")
        ax.legend(fontsize=8)
        return ax


# =========================================================================== #
# OPTIONAL phase-aware fidelity estimators (guide §6) — uncomment to use, or
# import the working versions from solutions/solution.py. They run their OWN
# extra circuits, so they do NOT fit the harness fidelity_fn(counts, counts);
# call them directly on a sampler/backend. (Hellinger stays the harness default.)
# =========================================================================== #
# def direct_ghz_fidelity(n, sampler, shots=8192):
#     """Phase-sensitive GHZ fidelity F = (P + C)/2 (guide §6.2). ~1.0 ideal, lower under noise."""
#     import numpy as np
#     zc = ghz_state(n); zc.measure_all()
#     counts = sampler.run([zc], shots=shots).result()[0].data.meas.get_counts()
#     tot = sum(counts.values())
#     P = (counts.get("0" * n, 0) + counts.get("1" * n, 0)) / tot
#     parity, K = [], 4 * n
#     for k in range(K):
#         phi = 2 * np.pi * k / K
#         pc = ghz_state(n)
#         for q in range(n):
#             pc.rz(phi, q); pc.h(q)            # rotate into the (cos phi X + sin phi Y) basis
#         pc.measure_all()
#         d = sampler.run([pc], shots=shots).result()[0].data.meas.get_counts()
#         t = sum(d.values())
#         parity.append(sum(((-1) ** b.count("1")) * v for b, v in d.items()) / t)
#     C = float(np.sqrt(2.0) * np.std(parity))  # amplitude of the cos(n*phi) oscillation
#     return 0.5 * (P + C)
#
# def tomography_fidelity(prep_circuit, backend, physical_qubits=None, shots=4096):
#     """Rigorous tomography fidelity (guide §6.2). Needs qiskit-experiments. ~1.0 ideal."""
#     from qiskit_experiments.library import StateTomography
#     kw = {} if physical_qubits is None else {"physical_qubits": physical_qubits}
#     data = StateTomography(prep_circuit, **kw).run(backend, shots=shots).block_for_results()
#     return float(data.analysis_results("state_fidelity").value)


# =========================================================================== #
# 4. Real-hardware run  —  PROVIDED (guide §5). Spends QPU time when called.
# =========================================================================== #
def connect(channel: str = "ibm_quantum_platform") -> QiskitRuntimeService:
    """PROVIDED. Authenticate, loading API_TOKEN + CRN from a .env if present."""
    import os
    from dotenv import load_dotenv, find_dotenv

    load_dotenv(find_dotenv())            # find_dotenv() returns a path; load_dotenv() populates env
    token, crn = os.getenv("API_TOKEN"), os.getenv("CRN")
    if token:
        QiskitRuntimeService.save_account(
            channel=channel, token=token, instance=crn,
            overwrite=True, set_as_default=True,
        )
    return QiskitRuntimeService(channel=channel)


def run_on_hardware(circuit: QuantumCircuit,
                    backend_names: Optional[list] = None,
                    layouts: Optional[list] = None,
                    shots: int = 4096,
                    save_csv: Optional[str] = None) -> pd.DataFrame:
    """PROVIDED. Characterize `circuit` on real IBM hardware (SPENDS QPU TIME).
    Same harness as offline — only the RunSpec backends differ."""
    service = connect()
    if backend_names:
        backends = [service.backend(n) for n in backend_names]
    else:
        backends = [service.least_busy(operational=True, simulator=False,
                                       min_num_qubits=max(5, circuit.num_qubits))]
    layouts = layouts or [None]
    specs = [RunSpec(backend=b, layout=lay,
                     label=f"{b.name}" + ("" if lay is None else f"@{lay}"))
             for b in backends for lay in layouts]
    harness = NoiseCharacterizationHarness(default_shots=shots)
    df = harness.characterize(circuit, specs)
    if save_csv:
        df.to_csv(save_csv, index=False)
        print(f"saved results -> {save_csv}")
    return df


# =========================================================================== #
# 5. Offline demo  —  PROVIDED. Run this to test your implementations.
# =========================================================================== #
def _demo_noise_model():
    """PROVIDED. Small synthetic noise model so the demo shows fidelity < 1."""
    from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(depolarizing_error(0.002, 1), ["x", "sx", "rz", "h", "ry"])
    nm.add_all_qubit_quantum_error(depolarizing_error(0.02, 2), ["cx", "cz", "ecr"])
    nm.add_all_qubit_readout_error(ReadoutError([[0.98, 0.02], [0.03, 0.97]]))
    return nm


def main():
    """PROVIDED. Runs the demo; if you hit a stub, it tells you what to implement next."""
    print("Quantum Foundations — SCAFFOLD demo\n" + "=" * 36)
    try:
        noisy = AerSimulator(noise_model=_demo_noise_model())
        specs = [RunSpec(backend=None, label="ideal"),
                 RunSpec(backend=noisy, label="aer_noise")]
        harness = NoiseCharacterizationHarness(default_shots=4096)
        for circ in (bell_state(0, 0), ghz_state(3), ghz_state(5),
                     teleportation_verify_circuit(theta=1.0)):
            harness.characterize(circ, specs)
        df = harness.to_dataframe()
        print(df[["circuit", "target", "logical_depth", "isa_depth",
                  "fidelity", "meas_err"]].to_string(index=False))
        print("\n✅ All implemented! Compare your table to ANSWER_KEY Part III Step 3.")
    except NotImplementedError as e:
        print(f"\n✍️  Next: {e}")
        print("    Implement it, check against solutions/solution.py / ANSWER_KEY, then run again.")


if __name__ == "__main__":
    main()
