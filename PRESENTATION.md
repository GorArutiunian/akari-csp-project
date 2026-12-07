# Demo outline (about 8-10 minutes)

## Before class

```bash
cd akari-csp-project
./run_app.sh
```

Open http://127.0.0.1:5050 (or the Vercel link).

## Flow

1. **Problem (1 min)**  
   Show the board. White cells are variables. Constraints: light everything, numbered walls, bulbs cannot see each other.

2. **Solve (2 min)**  
   Load `p10_med_5x5`. Run basic backtracking, then MRV+FC. Mention nodes and backtracks.

3. **Steps (2-3 min)**  
   Prepare steps on MRV+FC and click through a few assignments. Optionally short auto-play.

4. **Compare (2 min)**  
   Compare all four on the same board. Point out that one method can be slower in time even if it explores fewer nodes.

5. **No solution (1 min)**  
   Open an UNSOLVABLE puzzle, prepare steps, show rejects / dead ends / final no solution.

6. **Who answers what**  
   Gor: app / demo  
   Mari: CSP model, MRV/FC  
   Tigran: experiments and graphs  

## If the live site is down

Run locally with `./run_app.sh`, or use screenshots from `report/figures/`.
