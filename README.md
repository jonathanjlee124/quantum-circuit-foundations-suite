# Quantum Circuit Foundations Suite

Build a small but real quantum-computing project from a guided scaffold: **Bell states, GHZ
states, and teleportation**, run across an ideal simulator, a noisy simulator, and (optionally)
real IBM hardware — wrapped in a **reusable noise-characterization harness** that tabulates
fidelity vs. circuit depth and qubit quality.

You implement the core code yourself; the guide explains the physics and tells you exactly what
to write and how to check it. Full reference solutions are included so you can self-check.

## What you'll build

- A circuit zoo: `bell_state`, `ghz_state`, `teleportation_circuit` (with classical feedforward).
- A noise-characterization harness: run *any* circuit across `(backend, qubit-layout)` targets and
  get a comparison table of fidelity, measurement-error rate, and circuit depth.
- The headline result: under noise, fidelity falls **Bell > GHZ-3 > GHZ-5** as entangling depth grows.

## Files

| File | What it is |
|---|---|
| `FOUNDATIONS.md` | The build guide. Read it section by section — each ends with a **▶ YOUR TASK**. |
| `foundations.py` | **The scaffold you implement.** Stubs marked `# ✍️ YOU WRITE THIS`. |
| `foundations.ipynb` | Verify notebook — a write→run→check (PASS/FAIL) cell per function. |
| `solutions/solution.py` | Complete reference implementation (runnable). Peek if stuck. |
| `solutions/FOUNDATIONS_ANSWER_KEY.md` | Concepts, expected outputs, errata, and a full code listing. |

## Setup

```bash
python -m venv qc && source qc/bin/activate     # or conda
pip install -r requirements.txt
```

Real hardware is **optional** — everything except the final hardware run works fully offline on
the simulator, with no account needed. To run on a real IBM QPU later:

```bash
cp .env.example .env        # then fill in your IBM Quantum API key + instance CRN
```

Get credentials at <https://quantum.cloud.ibm.com> (the API key is shown once; the CRN is on the
Instances page). The code loads them with `python-dotenv`; `.env` is gitignored, so your secrets
never get committed.

## How to follow it

1. Read a section of `FOUNDATIONS.md`.
2. Implement that section's function in `foundations.py` (look for `# ✍️ YOU WRITE THIS`).
3. Run the matching verify cell in `foundations.ipynb` — it prints **PASS ✅** or points you to
   the answer-key section.
4. Repeat. Run `python foundations.py` any time; it tells you which stub to implement next.

What you implement: `bell_state`, `ghz_state`, `teleportation_circuit`,
`teleportation_verify_circuit`, `_has_control_flow`, `ideal_counts`, and the harness methods
`_run_one` + `characterize`. Everything else (dataclasses, plotting, hardware plumbing) is
provided.

When all stubs are done, `python foundations.py` prints the full comparison table — compare it to
`solutions/solution.py` (which you can also just run directly: `python solutions/solution.py`).

## Requirements

Verified against **qiskit 2.4**, **qiskit-ibm-runtime 0.47**, **qiskit-aer 0.17** (Python 3.11+).
`qiskit-experiments` is needed only for the rigorous-fidelity (state tomography) and stretch-goal
sections.
