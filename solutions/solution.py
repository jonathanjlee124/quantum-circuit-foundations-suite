"""
Quantum Circuit Foundations Suite — complete reference solution.

A single, self-contained, importable module consolidating the code from
../FOUNDATIONS.md (with the E1/E2 fixes already applied):

    - Circuit zoo:   bell_state, ghz_state, teleportation_circuit (+ verifiable variant)
    - Harness:       RunSpec, CharacterizationResult, NoiseCharacterizationHarness
    - Helpers:       ideal_counts, _has_control_flow

Run directly for an offline simulator demo (no IBM credentials needed):

    python solution.py

Import it from a notebook or your own code:

    from solution import bell_state, ghz_state, teleportation_verify_circuit
    from solution import RunSpec, NoiseCharacterizationHarness

Verified against: qiskit 2.4.1, qiskit-ibm-runtime 0.47.0, qiskit-aer 0.17.2.
See FOUNDATIONS_ANSWER_KEY.md for the rationale behind the dynamic-circuit and
unmeasured-circuit fixes (errata E1 and E2).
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


# --------------------------------------------------------------------------- #
# 1. Circuit zoo
# --------------------------------------------------------------------------- #
def bell_state(a: int = 0, b: int = 0) -> QuantumCircuit:
    """Prepare a Bell state from computational-basis input |a b>.

    |00>->Phi+, |01>->Psi+, |10>->Phi-, |11>->Psi-.
    """
    qc = QuantumCircuit(2, name=f"bell_{a}{b}")
    if a:
        qc.x(0)        # selects the relative-phase (minus) family
    if b:
        qc.x(1)        # selects the |01>/|10> (Psi) family
    qc.h(0)            # superposition source
    qc.cx(0, 1)        # entangler
    return qc


def ghz_state(n: int) -> QuantumCircuit:
    """n-qubit GHZ via a linear CX chain (topology-friendly: no SWAP overhead)."""
    qc = QuantumCircuit(n, name=f"ghz_{n}")
    qc.h(0)
    for i in range(n - 1):
        qc.cx(i, i + 1)
    return qc


def teleportation_circuit(theta: float) -> QuantumCircuit:
    """Teleport Ry(theta)|0> from q0 to q2 with real classical feedforward (dynamic circuit).

    NOTE: this returns the protocol itself; Bob's q2 is NOT yet measured. To get a
    verifiable distribution, use teleportation_verify_circuit() which appends the
    inverse preparation + a measurement of q2.
    """
    q = QuantumRegister(3, "q")          # q0: payload, q1: Alice, q2: Bob
    crz = ClassicalRegister(1, "crz")    # Z-correction bit
    crx = ClassicalRegister(1, "crx")    # X-correction bit
    qc = QuantumCircuit(q, crz, crx, name="teleport")

    qc.ry(theta, 0)                      # 1. unknown-but-known payload
    qc.h(1); qc.cx(1, 2); qc.barrier()   # 2. shared Bell pair (q1,q2)
    qc.cx(0, 1); qc.h(0)                 # 3. Alice's Bell-basis measurement
    qc.measure(0, crz); qc.measure(1, crx); qc.barrier()
    with qc.if_test((crx, 1)):           # 4. Bob's conditional corrections (feedforward)
        qc.x(2)
    with qc.if_test((crz, 1)):
        qc.z(2)
    return qc


def teleportation_verify_circuit(theta: float) -> QuantumCircuit:
    """teleportation_circuit + inverse-preparation test (../FOUNDATIONS.md s4.1a).

    If q2 truly holds Ry(theta)|0>, applying Ry(-theta) returns it to |0>, so the
    ideal distribution over the 'out' register is {'0': 1.0}.
    """
    qc = teleportation_circuit(theta)
    out = ClassicalRegister(1, "out")
    qc.add_register(out)
    qc.ry(-theta, 2)                     # undo the known preparation on the receiver
    qc.measure(2, out)
    qc.name = "teleport_verify"
    return qc


# --------------------------------------------------------------------------- #
# 2. Reference distribution (E1 fix: dynamic-aware)
# --------------------------------------------------------------------------- #
def _has_control_flow(qc: QuantumCircuit) -> bool:
    """True if the circuit contains any dynamic construct (if/while/for/switch).

    Detect by TYPE, not name: if_test compiles to IfElseOp, but while_loop/for_loop/
    switch are all ControlFlowOp subclasses, so type-checking covers them all.
    """
    return any(isinstance(instr.operation, ControlFlowOp) for instr in qc.data)


def ideal_counts(circuit: QuantumCircuit, shots: int) -> dict:
    """Exact, noise-free reference distribution for the circuit.

    StatevectorSampler is the clean exact reference for static circuits but cannot
    execute ControlFlowOp; for dynamic circuits run through the runtime SamplerV2
    over an ideal AerSimulator (no noise model). Routing the dynamic path through
    SamplerV2 (not bare AerSimulator().run()) preserves the per-register
    res.data.<creg> result shape, so it matches the static path.
    """
    qc = circuit.copy()
    if not qc.cregs:                      # ensure there are measurements
        qc.measure_all()
    creg = qc.cregs[-1].name
    if _has_control_flow(qc):
        sampler = RuntimeSampler(mode=AerSimulator())     # ideal: no noise model
        sampler.options.default_shots = shots
        res = sampler.run([qc]).result()[0]
    else:
        res = StatevectorSampler().run([qc], shots=shots).result()[0]
    return getattr(res.data, creg).get_counts()


# --------------------------------------------------------------------------- #
# 3. Harness
# --------------------------------------------------------------------------- #
@dataclass
class RunSpec:
    """One execution target: a backend plus an optional fixed qubit layout."""
    backend: object                       # real backend, Aer, or None for ideal sim
    layout: Optional[list] = None         # physical qubits, logical-index order
    label: str = ""

    def name(self) -> str:
        bname = "ideal" if self.backend is None else self.backend.name
        lay = "" if self.layout is None else f"@{self.layout}"
        return self.label or f"{bname}{lay}"


@dataclass
class CharacterizationResult:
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
        self.fidelity_fn = fidelity_fn        # PLUGGABLE: swap in a tomography-based fn later
        self.default_shots = default_shots
        self.optimization_level = optimization_level
        self.records: list[CharacterizationResult] = []

    def _run_one(self, circuit, spec: RunSpec, ref: dict, shots: int):
        # E2 fix: guarantee measurements BEFORE transpiling so the hardware branch
        # never indexes an empty cregs list (a bare ghz_state(n) has no measurements).
        circuit = circuit.copy()
        if not circuit.cregs:
            circuit.measure_all()

        if spec.backend is None:
            counts = ideal_counts(circuit, shots)
            isa_depth, calib = circuit.depth(), {}
        else:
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
            creg = circuit.cregs[-1].name
            counts = getattr(res.data, creg).get_counts()
            calib = self._calibration_snapshot(spec)

        fidelity = self.fidelity_fn(ref, counts)
        # crude measurement-error proxy: prob mass on bitstrings the ideal never produces
        bad = sum(c for b, c in counts.items() if b not in ref)
        meas_err = bad / max(sum(counts.values()), 1)

        return CharacterizationResult(
            circuit_name=circuit.name,
            target=spec.name(),
            shots=shots,
            logical_depth=circuit.depth(),
            isa_depth=isa_depth,
            fidelity=float(fidelity),
            measurement_error_rate=float(meas_err),
            timestamp=datetime.now(timezone.utc).isoformat(),
            calibration=calib,
        )

    def _calibration_snapshot(self, spec: RunSpec) -> dict:
        """Pair every fidelity number with the calibration it was taken under."""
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
                     shots: Optional[int] = None) -> pd.DataFrame:
        shots = shots or self.default_shots
        ref = ideal_counts(circuit, shots)        # ground truth, once per circuit
        for spec in specs:
            self.records.append(self._run_one(circuit, spec, ref, shots))
        return self.to_dataframe()

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame([{
            "circuit": r.circuit_name, "target": r.target, "shots": r.shots,
            "logical_depth": r.logical_depth, "isa_depth": r.isa_depth,
            "fidelity": r.fidelity, "meas_err": r.measurement_error_rate,
            "timestamp": r.timestamp,
        } for r in self.records])

    def depth_vs_fidelity(self, ax=None):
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


# --------------------------------------------------------------------------- #
# 3b. OPTIONAL phase-aware fidelity estimators (guide §6) — verified, but NOT
#     wired into the harness by default. They run their OWN extra circuits, so
#     they do NOT fit the fidelity_fn(ideal_counts, observed_counts) signature
#     (which only sees Z-basis counts). Call them directly on a sampler/backend.
# --------------------------------------------------------------------------- #
def direct_ghz_fidelity(n: int, sampler, shots: int = 8192) -> float:
    """Phase-sensitive GHZ fidelity F = (P + C)/2 from O(n) settings (guide §6.2).

    P = Z-basis population of |0..0> + |1..1>. C = amplitude of the n-fold parity
    oscillation: apply Rz(phi)+H to every qubit, measure the parity, and sweep phi
    over a full turn; the oscillation amplitude is the coherence. `sampler` is any
    V2 sampler (e.g. AerSampler(), or one over a noise model). ~1.0 for an ideal
    GHZ, lower under noise. Unlike Hellinger, this SEES phase (§6 trap).
    """
    import numpy as np
    zc = ghz_state(n); zc.measure_all()
    counts = sampler.run([zc], shots=shots).result()[0].data.meas.get_counts()
    tot = sum(counts.values())
    P = (counts.get("0" * n, 0) + counts.get("1" * n, 0)) / tot

    K = 4 * n                                    # phi samples (need > 2n)
    parity = []
    for k in range(K):
        phi = 2 * np.pi * k / K
        pc = ghz_state(n)
        for q in range(n):
            pc.rz(phi, q); pc.h(q)               # rotate q into the (cos phi X + sin phi Y) basis
        pc.measure_all()
        d = sampler.run([pc], shots=shots).result()[0].data.meas.get_counts()
        t = sum(d.values())
        parity.append(sum(((-1) ** b.count("1")) * v for b, v in d.items()) / t)
    C = float(np.sqrt(2.0) * np.std(parity))     # amplitude of the cos(n*phi) oscillation
    return 0.5 * (P + C)


def tomography_fidelity(prep_circuit, backend, physical_qubits=None,
                        shots: int = 4096) -> float:
    """Rigorous, state-agnostic fidelity via state tomography (guide §6.2).

    Needs `qiskit-experiments`. `prep_circuit` prepares the target state with NO
    measurements; tomography runs the 3^n basis-rotated circuits and reconstructs
    the density matrix, then returns the fidelity to the ideal. ~1.0 ideal.
    """
    from qiskit_experiments.library import StateTomography
    kw = {} if physical_qubits is None else {"physical_qubits": physical_qubits}
    data = StateTomography(prep_circuit, **kw).run(backend, shots=shots).block_for_results()
    return float(data.analysis_results("state_fidelity").value)


# --------------------------------------------------------------------------- #
# 4. Real-hardware run (requires IBM credentials; spends QPU time)
# --------------------------------------------------------------------------- #
def connect(channel: str = "ibm_quantum_platform") -> QiskitRuntimeService:
    """Authenticate to IBM Quantum, loading API_TOKEN + CRN from a .env if present.

    find_dotenv() walks UP from the cwd to the repo-root .env, and load_dotenv() is
    what actually populates os.environ (find_dotenv alone loads nothing). If you have
    already run QiskitRuntimeService.save_account(...) once, a bare
    QiskitRuntimeService() works and the .env is not needed.
    """
    import os
    from dotenv import load_dotenv, find_dotenv

    load_dotenv(find_dotenv())
    token, crn = os.getenv("API_TOKEN"), os.getenv("CRN")
    if token:  # save/refresh the on-disk account from .env credentials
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
    """Characterize `circuit` on real IBM hardware. SPENDS QPU TIME.

    backend_names: explicit device names (reproducible comparison); None -> least-busy.
    layouts:       optional list of physical-qubit layouts to sweep on each backend.
    save_csv:      if given, persist the results table for reproducibility (guide s10).

    This is the same NoiseCharacterizationHarness used offline — only the RunSpec
    backends differ. Job submission, ISA transpilation, and calibration snapshots are
    all handled by the harness (see _run_one's spec.backend-is-not-None branch).
    """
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


# --------------------------------------------------------------------------- #
# 5. Offline demo (no IBM credentials required)
# --------------------------------------------------------------------------- #
def _demo_noise_model():
    """A small synthetic noise model so the demo shows fidelity < 1 without hardware."""
    from qiskit_aer.noise import (NoiseModel, depolarizing_error,
                                   ReadoutError)
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(depolarizing_error(0.002, 1), ["x", "sx", "rz", "h", "ry"])
    nm.add_all_qubit_quantum_error(depolarizing_error(0.02, 2), ["cx", "cz", "ecr"])
    nm.add_all_qubit_readout_error(ReadoutError([[0.98, 0.02], [0.03, 0.97]]))
    return nm


def main():
    print("Quantum Foundations — offline simulator demo\n" + "=" * 44)
    noisy = AerSimulator(noise_model=_demo_noise_model())

    specs = [
        RunSpec(backend=None, label="ideal"),
        RunSpec(backend=noisy, label="aer_noise"),
    ]

    harness = NoiseCharacterizationHarness(default_shots=4096)
    for circ in (bell_state(0, 0),
                 ghz_state(3),
                 ghz_state(5),
                 teleportation_verify_circuit(theta=1.0)):
        harness.characterize(circ, specs)

    df = harness.to_dataframe()
    print(df[["circuit", "target", "logical_depth", "isa_depth",
              "fidelity", "meas_err"]].to_string(index=False))
    print("\nExpect: ideal ~1.0 everywhere; under noise fidelity falls Bell > GHZ-3 > GHZ-5")
    print("(more entangling gates + depth = more error). Teleportation verifies to ~1.0 ideal.")


if __name__ == "__main__":
    main()
