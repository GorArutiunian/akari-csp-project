# Light Up (Akari) CSP Lab

CS246 Artificial Intelligence group project

Team: Mari Tadevosyan, Gor Arutiunian, Tigran Karapetyan

We model Light Up (Akari) as a CSP and compare four backtracking setups. The repo has the solvers, a web demo, puzzles (including unsolvable ones), experiments, and the final report.

- Repo: https://github.com/GorArutiunian/akari-csp-project
- Live demo: https://akari-csp-project.vercel.app

## Solvers

| ID | What it does |
|----|----------------|
| `bt` | plain backtracking |
| `mrv` | backtracking + MRV |
| `fc` | backtracking + forward checking |
| `mrv_fc` | MRV and forward checking together |

Each run records runtime, search nodes, backtracks, and success.

## Run locally

```bash
git clone https://github.com/GorArutiunian/akari-csp-project.git
cd akari-csp-project
./setup.sh
./run_app.sh
```

Open http://127.0.0.1:5050

Already cloned:

```bash
git pull
./setup.sh
./run_app.sh
```

You can load puzzles, edit the board, solve, step through search, compare all four solvers on one board, or benchmark the full catalog. The benchmark panel shows medians and means for runtime, nodes, and backtracks.

Good demos: `p10_med_5x5` for a normal solve, or any UNSOLVABLE board with Prepare steps.

## Experiments and report

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
python experiments/run_experiments.py
python report/generate_report.py
```

Outputs land in `results/`, `report/figures/`, and `report/Light_Up_Akari_Final_Report.pdf` (Word copy: `.docx`).

Quick check:

```bash
source .venv/bin/activate
python scripts/verify.py
```

## Layout

```
akari/         board + solvers
app/           Flask UI
puzzles/       sample boards
experiments/   batch runs
report/        PDF / docs / figures
results/       saved metrics
public/        assets for Vercel
```

## Demo flow

1. Load `p10_med_5x5`. Solve with BT, then `mrv_fc`.
2. Compare all four on the same board.
3. Open an unsolvable board and use Prepare steps.
4. Open the report graphs if you need the larger study.
