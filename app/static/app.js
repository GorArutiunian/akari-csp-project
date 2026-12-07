/* front-end */

const state = {
  board: null,
  tool: "white",
  puzzles: [],
  solvers: [],
  bulbs: new Set(),
  lit: null,
  focus: null,
  pruned: new Set(),
  conflicts: new Set(),
  steps: [],
  stepIndex: 0,
  autoTimer: null,
  assignment: new Map(),
};

const $ = (id) => document.getElementById(id);

function key(r, c) {
  return `${r},${c}`;
}

function parseKey(k) {
  const [r, c] = k.split(",").map(Number);
  return [r, c];
}

function emptyBoard(rows, cols) {
  const cells = [];
  for (let r = 0; r < rows; r++) {
    const row = [];
    for (let c = 0; c < cols; c++) row.push({ type: "white", clue: null });
    cells.push(row);
  }
  return { rows, cols, cells };
}

function cloneBoard(board) {
  return JSON.parse(JSON.stringify(board));
}

function setStatus(text) {
  $("mStatus").textContent = text;
}

function clearSolutionView() {
  state.bulbs = new Set();
  state.lit = null;
  state.focus = null;
  state.pruned = new Set();
  state.conflicts = new Set();
  state.steps = [];
  state.stepIndex = 0;
  state.assignment = new Map();
  state._final = null;
  stopAuto();
  $("btnStep").disabled = true;
  $("btnAuto").disabled = true;
  $("stepLog").textContent = "Step messages show up here while you play through a run.";
  hideBanner();
}

function hideBanner() {
  const b = $("resultBanner");
  if (!b) return;
  b.hidden = true;
  b.className = "result-banner";
  b.textContent = "";
}

function showBanner(ok, text) {
  const b = $("resultBanner");
  if (!b) return;
  b.hidden = false;
  b.className = `result-banner ${ok ? "ok" : "fail"}`;
  b.textContent = text;
}

function clearCompareTable() {
  const tbody = $("compareTable").querySelector("tbody");
  tbody.innerHTML = `<tr><td colspan="5" class="empty">Run "Compare all four on this board"</td></tr>`;
  $("compareNote").textContent = "";
}

function stopAuto() {
  if (state.autoTimer) {
    clearInterval(state.autoTimer);
    state.autoTimer = null;
    $("btnAuto").textContent = "Auto-play";
  }
}

async function fetchJSON(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

async function init() {
  const [solvers, puzzles] = await Promise.all([
    fetchJSON("/api/solvers"),
    fetchJSON("/api/puzzles"),
  ]);
  state.solvers = solvers;
  state.puzzles = puzzles;

  const solverSelect = $("solverSelect");
  solverSelect.innerHTML = solvers
    .map((s) => `<option value="${s.id}">${s.label}</option>`)
    .join("");
  solverSelect.value = "mrv_fc";
  updateSolverHint();

  const puzzleSelect = $("puzzleSelect");
  // solvable first, unsolvable last
  const ordered = [
    ...puzzles.filter((p) => p.difficulty !== "unsolvable"),
    ...puzzles.filter((p) => p.difficulty === "unsolvable"),
  ];
  state.puzzles = ordered;
  puzzleSelect.innerHTML = ordered
    .map((p) => {
      const tag =
        p.difficulty === "unsolvable"
          ? `${p.name} - ${p.size} - UNSOLVABLE (demo)`
          : `${p.name} - ${p.size} - ${p.difficulty}`;
      return `<option value="${p.id}">${tag}</option>`;
    })
    .join("");

  const demo =
    puzzles.find((p) => p.id.includes("p10")) ||
    puzzles.find((p) => p.difficulty === "medium") ||
    puzzles[0];
  if (demo) {
    puzzleSelect.value = demo.id;
    loadPuzzle(demo.id);
  } else {
    state.board = emptyBoard(7, 7);
    renderBoard();
  }

  bindEvents();
  loadSavedResults();
}

async function loadSavedResults() {
  try {
    const data = await fetchJSON("/api/results");
    if (data.available) {
      renderBenchmark(data, { saved: true });
      $("stepLog").textContent =
        `Loaded saved catalog metrics (${data.n_puzzles} puzzles, ${data.n_runs} runs).`;
    } else {
      $("benchMeta").textContent =
        data.message ||
        'No saved results yet. Click "Benchmark all puzzles" to fill the tables.';
    }
  } catch (err) {
    $("benchMeta").textContent = `Could not load saved results: ${err}`;
  }
}

function fmtNum(v, digits = 1) {
  if (v == null || Number.isNaN(v)) return "-";
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(digits);
  return String(v);
}

function metricMean(s, key) {
  if (!s) return null;
  if (s[key] != null) return s[key];
  // saved experiment JSON uses avg_*
  const alt = {
    mean_runtime_ms: "avg_runtime_ms",
    mean_nodes: "avg_nodes",
    mean_backtracks: "avg_backtracks",
  }[key];
  return alt ? s[alt] : null;
}

function pickBest(methods, order, key) {
  let best = null;
  for (const m of order) {
    const s = methods[m];
    const v = metricMean(s, key);
    if (v == null) continue;
    if (best == null || v < metricMean(methods[best], key)) best = m;
  }
  return best;
}

function renderBenchmark(data, opts = {}) {
  const order = ["bt", "mrv", "fc", "mrv_fc"];
  const methods = data.solvable_methods || data.methods || {};
  const overallBody = $("benchOverall").querySelector("tbody");
  const meansBody = $("benchMeans").querySelector("tbody");

  const bestMedNodes = pickBest(methods, order, "median_nodes");
  const bestMedTime = pickBest(methods, order, "median_runtime_ms");
  const bestMeanNodes = pickBest(methods, order, "mean_nodes");
  const bestMeanTime = pickBest(methods, order, "mean_runtime_ms");

  overallBody.innerHTML = order
    .map((m) => {
      const s = methods[m] || data.methods[m];
      if (!s) return "";
      const cls = m === bestMedNodes || m === bestMedTime ? "best-row" : "";
      return `<tr class="${cls}">
        <td>${s.label || m}</td>
        <td>${fmtNum(s.success_rate, 1)}</td>
        <td>${fmtNum(s.median_runtime_ms, 2)}</td>
        <td>${fmtNum(s.median_nodes, 0)}</td>
        <td>${fmtNum(s.median_backtracks, 0)}</td>
      </tr>`;
    })
    .join("");

  meansBody.innerHTML = order
    .map((m) => {
      const s = methods[m] || data.methods[m];
      if (!s) return "";
      const cls = m === bestMeanNodes || m === bestMeanTime ? "best-row" : "";
      return `<tr class="${cls}">
        <td>${s.label || m}</td>
        <td>${fmtNum(s.success_rate, 1)}</td>
        <td>${fmtNum(metricMean(s, "mean_runtime_ms"), 2)}</td>
        <td>${fmtNum(metricMean(s, "mean_nodes"), 0)}</td>
        <td>${fmtNum(metricMean(s, "mean_backtracks"), 0)}</td>
      </tr>`;
    })
    .join("");

  // Difficulty: mean nodes
  const diffBody = $("benchDifficulty").querySelector("tbody");
  const diffs = Object.keys(data.by_difficulty || {});
  diffBody.innerHTML = diffs
    .map((d) => {
      const row = data.by_difficulty[d];
      const uns = d === "unsolvable" ? "uns-row" : "";
      return `<tr class="${uns}">
        <td>${d}</td>
        ${order
          .map((m) => {
            const cell = row[m] || {};
            if (d === "unsolvable") {
              return `<td>${fmtNum(cell.success_rate, 0)}%</td>`;
            }
            return `<td>${fmtNum(metricMean(cell, "mean_nodes"), 0)}</td>`;
          })
          .join("")}
      </tr>`;
    })
    .join("") || `<tr><td colspan="5" class="empty">No difficulty breakdown</td></tr>`;

  // Difficulty: mean runtime
  const diffRtBody = $("benchDiffRuntime").querySelector("tbody");
  diffRtBody.innerHTML = diffs
    .map((d) => {
      const row = data.by_difficulty[d];
      const uns = d === "unsolvable" ? "uns-row" : "";
      return `<tr class="${uns}">
        <td>${d}</td>
        ${order
          .map((m) => {
            const cell = row[m] || {};
            if (d === "unsolvable") {
              return `<td>${fmtNum(cell.success_rate, 0)}%</td>`;
            }
            return `<td>${fmtNum(metricMean(cell, "mean_runtime_ms"), 2)}</td>`;
          })
          .join("")}
      </tr>`;
    })
    .join("") || `<tr><td colspan="5" class="empty">No difficulty runtime breakdown</td></tr>`;

  // Difficulty: mean backtracks
  const diffBackBody = $("benchDiffBacktracks").querySelector("tbody");
  diffBackBody.innerHTML = diffs
    .map((d) => {
      const row = data.by_difficulty[d];
      const uns = d === "unsolvable" ? "uns-row" : "";
      return `<tr class="${uns}">
        <td>${d}</td>
        ${order
          .map((m) => {
            const cell = row[m] || {};
            if (d === "unsolvable") {
              return `<td>${fmtNum(cell.success_rate, 0)}%</td>`;
            }
            return `<td>${fmtNum(metricMean(cell, "mean_backtracks") ?? cell.avg_backtracks, 0)}</td>`;
          })
          .join("")}
      </tr>`;
    })
    .join("") || `<tr><td colspan="5" class="empty">No difficulty backtrack breakdown</td></tr>`;

  // Size: mean nodes
  const sizeBody = $("benchSize").querySelector("tbody");
  const sizes = Object.keys(data.by_size || {});
  sizeBody.innerHTML = sizes
    .map((sz) => {
      const row = data.by_size[sz];
      return `<tr>
        <td>${sz}</td>
        ${order
          .map((m) => {
            const cell = row[m] || {};
            return `<td>${fmtNum(metricMean(cell, "mean_nodes"), 0)}</td>`;
          })
          .join("")}
      </tr>`;
    })
    .join("") || `<tr><td colspan="5" class="empty">No size breakdown</td></tr>`;

  const conclusions = data.conclusions || [];
  if (!conclusions.length && data.methods) {
    const m = data.methods;
    const nodeWinner = order.reduce((a, b) =>
      (m[a].median_nodes ?? 1e18) <= (m[b].median_nodes ?? 1e18) ? a : b
    );
    const timeWinner = order.reduce((a, b) =>
      (m[a].median_runtime_ms ?? 1e18) <= (m[b].median_runtime_ms ?? 1e18) ? a : b
    );
    const meanNodeWinner = order.reduce((a, b) =>
      (metricMean(m[a], "mean_nodes") ?? 1e18) <= (metricMean(m[b], "mean_nodes") ?? 1e18) ? a : b
    );
    const meanTimeWinner = order.reduce((a, b) =>
      (metricMean(m[a], "mean_runtime_ms") ?? 1e18) <= (metricMean(m[b], "mean_runtime_ms") ?? 1e18)
        ? a
        : b
    );
    conclusions.push(
      `Saved study: ${data.n_puzzles} puzzles / ${data.n_runs} runs.`,
      `Fewest median nodes: ${m[nodeWinner].label} (${fmtNum(m[nodeWinner].median_nodes, 0)}).`,
      `Lowest median runtime: ${m[timeWinner].label} (${fmtNum(m[timeWinner].median_runtime_ms, 2)} ms).`,
      `Lowest mean nodes: ${m[meanNodeWinner].label} (${fmtNum(metricMean(m[meanNodeWinner], "mean_nodes"), 0)}).`,
      `Lowest mean runtime: ${m[meanTimeWinner].label} (${fmtNum(metricMean(m[meanTimeWinner], "mean_runtime_ms"), 2)} ms).`,
      "FC cuts search. MRV helps more once domains shrink, so MRV+FC is usually the best combo.",
      "Unsolvable demos should fail for every solver."
    );
  }
  $("benchConclusions").innerHTML = conclusions.map((c) => `<li>${c}</li>`).join("");

  const src = opts.saved || data.source === "saved" ? "saved experiment summary" : "live benchmark";
  $("benchMeta").textContent =
    `${data.n_puzzles || "?"} puzzles - ${data.n_runs || "?"} runs - source: ${src}. ` +
    `Green row: best median or mean. Red row: unsolvable demos (success %).`;

  if (!opts.saved) {
    $("benchPanel").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

async function runBenchmark() {
  setStatus("Benchmarking...");
  $("benchMeta").textContent = "Running all 4 solvers on every puzzle. This may take about 10-20 seconds...";
  $("btnBenchmark").disabled = true;
  try {
    const data = await fetchJSON("/api/benchmark", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ include_unsolvable: true }),
    });
    renderBenchmark(data);
    setStatus("Benchmark done");
    $("stepLog").textContent =
      `Full catalog benchmark complete: ${data.n_puzzles} puzzles, ${data.n_runs} runs. See tables below.`;
  } catch (err) {
    setStatus("Error");
    $("benchMeta").textContent = String(err);
  } finally {
    $("btnBenchmark").disabled = false;
  }
}

function updateSolverHint() {
  const id = $("solverSelect").value;
  const s = state.solvers.find((x) => x.id === id);
  $("solverHint").textContent = s ? s.description : "";
}

function loadPuzzle(id) {
  const p = state.puzzles.find((x) => x.id === id);
  if (!p) return;
  state.board = cloneBoard(p.board);
  $("rowsInput").value = p.board.rows;
  $("colsInput").value = p.board.cols;
  clearSolutionView();
  clearCompareTable();
  $("boardMeta").textContent = `${p.name} - ${p.size} - ${p.difficulty}`;
  setStatus("Loaded");
  $("mRuntime").textContent = "-";
  $("mNodes").textContent = "-";
  $("mBacktracks").textContent = "-";
  renderBoard();
}

function bindEvents() {
  $("solverSelect").addEventListener("change", updateSolverHint);
  $("btnLoad").addEventListener("click", () => loadPuzzle($("puzzleSelect").value));
  $("puzzleSelect").addEventListener("change", () => loadPuzzle($("puzzleSelect").value));

  $("btnNew").addEventListener("click", () => {
    const rows = clamp(+$("rowsInput").value || 7, 3, 12);
    const cols = clamp(+$("colsInput").value || 7, 3, 12);
    state.board = emptyBoard(rows, cols);
    clearSolutionView();
    clearCompareTable();
    $("boardMeta").textContent = `Blank ${rows}x${cols} - click cells to edit`;
    setStatus("Editing");
    renderBoard();
  });

  document.querySelectorAll(".tool").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tool").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.tool = btn.dataset.tool;
    });
  });

  $("btnSolve").addEventListener("click", () => runSolve(false));
  $("btnStepBuild").addEventListener("click", () => runSolve(true));
  $("btnStep").addEventListener("click", () => stepOnce());
  $("btnAuto").addEventListener("click", toggleAuto);
  $("btnResetView").addEventListener("click", () => {
    clearSolutionView();
    renderBoard();
    setStatus("Reset");
  });
  $("btnCompare").addEventListener("click", runCompare);
  $("btnValidate").addEventListener("click", runValidate);
  $("btnBenchmark").addEventListener("click", runBenchmark);
}

function clamp(n, a, b) {
  return Math.max(a, Math.min(b, n));
}

function renderBoard() {
  const boardEl = $("board");
  const { rows, cols, cells } = state.board;
  const cellSize = Math.max(28, Math.min(52, Math.floor(520 / Math.max(rows, cols))));
  boardEl.style.gridTemplateColumns = `repeat(${cols}, ${cellSize}px)`;
  boardEl.style.setProperty("--cell", `${cellSize}px`);
  boardEl.innerHTML = "";

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const cell = cells[r][c];
      const div = document.createElement("div");
      div.className = "cell";
      div.dataset.r = r;
      div.dataset.c = c;
      div.setAttribute("role", "gridcell");

      if (cell.type === "white") {
        div.classList.add("white");
        const k = key(r, c);
        if (state.lit && state.lit[r] && state.lit[r][c]) div.classList.add("lit");
        if (state.bulbs.has(k)) div.classList.add("bulb");
        if (state.assignment.get(k) === 0) div.classList.add("no-bulb");
        if (state.pruned.has(k)) div.classList.add("pruned");
      } else if (cell.type === "black") {
        div.classList.add("black");
      } else {
        div.classList.add("clue");
        div.textContent = cell.clue;
      }
      if (state.conflicts.has(key(r, c))) div.classList.add("conflict");
      if (state.focus && state.focus[0] === r && state.focus[1] === c) {
        div.classList.add("focus");
      }

      div.addEventListener("click", () => onCellClick(r, c));
      boardEl.appendChild(div);
    }
  }
}

function onCellClick(r, c) {
  clearSolutionView();
  clearCompareTable();
  const tool = state.tool;
  if (tool === "white") {
    state.board.cells[r][c] = { type: "white", clue: null };
  } else if (tool === "black") {
    state.board.cells[r][c] = { type: "black", clue: null };
  } else {
    state.board.cells[r][c] = { type: "clue", clue: Number(tool) };
  }
  $("boardMeta").textContent = "Custom board (edited)";
  setStatus("Editing");
  renderBoard();
}

async function runValidate() {
  stopAuto();
  setStatus("Validating...");
  try {
    const body = { board: state.board };
    if (state.bulbs.size) {
      body.bulbs = [...state.bulbs].map(parseKey);
    }
    const data = await fetchJSON("/api/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    state.conflicts = new Set((data.highlights || []).map(([r, c]) => key(r, c)));
    if (data.illuminated) state.lit = data.illuminated;

    const msgs = data.messages || [];
    if (data.structurally_valid && (!state.bulbs.size || data.valid_solution)) {
      setStatus(state.bulbs.size ? "Valid solution" : "Board OK");
      $("stepLog").textContent = msgs.join(" ") || "Board structure is valid.";
    } else {
      setStatus("Conflict");
      $("stepLog").textContent = msgs.join(" ") || "Validation failed.";
    }
    renderBoard();
  } catch (err) {
    setStatus("Error");
    $("stepLog").textContent = String(err);
  }
}

function beginStepPlayback(data, intro) {
  state.steps = data.steps || [];
  state.stepIndex = 0;
  state.bulbs = new Set();
  state.assignment = new Map();
  state.lit = null;
  state.focus = null;
  state.pruned = new Set();
  state.conflicts = new Set();
  state._final = data;
  $("btnStep").disabled = state.steps.length === 0;
  $("btnAuto").disabled = state.steps.length === 0;
  $("stepLog").textContent = intro;
  renderBoard();
}

async function runSolve(withSteps) {
  stopAuto();
  hideBanner();
  setStatus(withSteps ? "Tracing..." : "Solving...");
  try {
    const data = await fetchJSON("/api/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        board: state.board,
        method: $("solverSelect").value,
        record_steps: true, // always capture explanations; playback only if requested
        step_limit: withSteps ? 800 : 120,
        time_limit_s: 8,
        node_limit: 250000,
      }),
    });

    $("mRuntime").textContent = `${data.runtime_ms.toFixed(2)} ms`;
    $("mNodes").textContent = String(data.nodes);
    $("mBacktracks").textContent = String(data.backtracks);

    // Structural impossibility (e.g. clue 4 with only 2 neighbors)
    if (data.structural_issues && data.structural_issues.length) {
      setStatus("Impossible board");
      showBanner(false, `No solution: invalid structure. ${data.structural_issues[0]}`);
      state.conflicts = new Set((data.highlights || []).map(([r, c]) => key(r, c)));
      if (withSteps && data.steps && data.steps.length) {
        beginStepPlayback(
          data,
          `Bad board structure. Press Step / Auto-play to see why (${data.steps.length} explanation steps).`
        );
      } else {
        $("stepLog").textContent = data.structural_issues.join(" | ");
        state.bulbs = new Set();
        state.lit = null;
        renderBoard();
      }
      return;
    }

    if (!data.success) {
      setStatus("No solution");
      showBanner(
        false,
        `No solution: ${data.message}. Nodes=${data.nodes}, backtracks=${data.backtracks}.`
      );
      if (withSteps && data.steps && data.steps.length) {
        beginStepPlayback(
          data,
          `No solution. Press Step / Auto-play to watch contradictions (${data.steps.length} events).`
        );
      } else {
        $("stepLog").textContent =
          "Click Prepare steps to walk through rejects, backtracks, and the final no-solution result.";
        state.bulbs = new Set();
        state.lit = null;
        state.assignment = new Map();
        state.steps = [];
        $("btnStep").disabled = true;
        $("btnAuto").disabled = true;
        renderBoard();
      }
      return;
    }

    setStatus("Solved");
    showBanner(true, `SOLVED with ${data.method_label} in ${data.runtime_ms.toFixed(2)} ms.`);

    if (withSteps && data.steps && data.steps.length) {
      beginStepPlayback(
        data,
        `Recorded ${data.steps.length} events. Press Step or Auto-play to watch the search.`
      );
    } else {
      applySolution(data);
      $("stepLog").textContent = "Solution shown on the board.";
    }
  } catch (err) {
    setStatus("Error");
    showBanner(false, String(err));
    $("stepLog").textContent = String(err);
  }
}

function applySolution(data) {
  state.bulbs = new Set((data.bulbs || []).map(([r, c]) => key(r, c)));
  state.lit = data.illuminated || null;
  state.focus = null;
  state.pruned = new Set();
  state.assignment = new Map();
  renderBoard();
}

function stepOnce() {
  if (!state.steps.length || state.stepIndex >= state.steps.length) {
    if (state._final?.success) applySolution(state._final);
    const failed = state._final && !state._final.success;
    $("stepLog").textContent = failed
      ? "End of trace. Every branch failed: no solution."
      : "End of trace. Showing final result.";
    if (failed) {
      showBanner(
        false,
        `No solution after walking the search. ${state._final.message || ""}`
      );
      setStatus("No solution");
    }
    stopAuto();
    return;
  }
  const ev = state.steps[state.stepIndex++];
  handleStepEvent(ev);
  renderBoard();
}

function handleStepEvent(ev) {
  state.pruned = new Set();
  const cell = ev.cell ? key(ev.cell[0], ev.cell[1]) : null;
  if (ev.cell) state.focus = ev.cell;

  if (ev.event === "structural") {
    state.conflicts = new Set((ev.highlights || []).map(([r, c]) => key(r, c)));
    $("stepLog").textContent = `Structure issue #${ev.index || "?"}: ${ev.reason}`;
  } else if (ev.event === "select") {
    $("stepLog").textContent =
      `Select ${fmtCell(ev.cell)} - domain={${(ev.domain || []).join(", ")}}` +
      (ev.why ? ` - ${ev.why}` : "");
  } else if (ev.event === "assign") {
    state.assignment.set(cell, ev.value);
    if (ev.value === 1) state.bulbs.add(cell);
    else state.bulbs.delete(cell);
    $("stepLog").textContent =
      `Try ${fmtCell(ev.cell)} <- ${ev.label || (ev.value === 1 ? "BULB" : "empty")}`;
    refreshLitFromAssignment();
  } else if (ev.event === "reject") {
    state.conflicts = cell ? new Set([cell]) : new Set();
    $("stepLog").textContent =
      `REJECT ${fmtCell(ev.cell)}=${ev.value === 1 ? "BULB" : "empty"} - ${ev.reason}`;
  } else if (ev.event === "fc") {
    const pruned = ev.pruned || {};
    Object.keys(pruned).forEach((k) => state.pruned.add(k));
    $("stepLog").textContent =
      `Forward check from ${fmtCell(ev.cell)} pruned ${Object.keys(pruned).length} domain(s)`;
  } else if (ev.event === "fc_wipeout") {
    state.conflicts = cell ? new Set([cell]) : new Set();
    $("stepLog").textContent =
      `FC contradiction at ${fmtCell(ev.cell)}=${ev.value}: ${ev.reason || "domain wipeout"}`;
  } else if (ev.event === "empty_domain") {
    state.conflicts = cell ? new Set([cell]) : new Set();
    $("stepLog").textContent = `Dead end: ${ev.reason || "empty domain"}`;
  } else if (ev.event === "backtrack") {
    state.assignment.delete(cell);
    state.bulbs.delete(cell);
    state.conflicts = new Set();
    $("stepLog").textContent =
      `Backtrack from ${fmtCell(ev.cell)} - ${ev.reason || "undo and try another value"}`;
    refreshLitFromAssignment();
  } else if (ev.event === "fail_illumination") {
    state.conflicts = new Set((ev.dark_cells || []).map(([r, c]) => key(r, c)));
    $("stepLog").textContent =
      `Illumination failed: ${ev.reason}` +
      (ev.dark_cells?.length ? ` Dark e.g. ${ev.dark_cells.map(fmtCell).join(", ")}` : "");
  } else if (ev.event === "exhausted") {
    state.focus = null;
    $("stepLog").textContent = `${ev.reason}`;
    showBanner(false, `No solution: ${ev.message || "search exhausted"}`);
  } else if (ev.event === "done") {
    $("stepLog").textContent = `Done: ${ev.reason || "solution found"}`;
  } else {
    $("stepLog").textContent = JSON.stringify(ev);
  }
}

function refreshLitFromAssignment() {
  // rough lighting preview from current bulbs
  const bulbs = [...state.bulbs].map(parseKey);
  const { rows, cols, cells } = state.board;
  const lit = Array.from({ length: rows }, () => Array(cols).fill(false));
  const isWall = (r, c) => cells[r][c].type !== "white";
  for (const [br, bc] of bulbs) {
    lit[br][bc] = true;
    for (const [dr, dc] of [
      [-1, 0],
      [1, 0],
      [0, -1],
      [0, 1],
    ]) {
      let r = br + dr,
        c = bc + dc;
      while (r >= 0 && r < rows && c >= 0 && c < cols && !isWall(r, c)) {
        lit[r][c] = true;
        r += dr;
        c += dc;
      }
    }
  }
  state.lit = lit;
}

function fmtCell(cell) {
  if (!cell) return "?";
  return `(${cell[0]},${cell[1]})`;
}

function toggleAuto() {
  if (state.autoTimer) {
    stopAuto();
    return;
  }
  $("btnAuto").textContent = "Pause";
  state.autoTimer = setInterval(() => {
    if (state.stepIndex >= state.steps.length) {
      stepOnce();
      return;
    }
    stepOnce();
  }, 280);
}

async function runCompare() {
  setStatus("Comparing...");
  $("compareNote").textContent = "Running all four configurations on this board...";
  try {
    const data = await fetchJSON("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ board: state.board }),
    });

    const order = ["bt", "mrv", "fc", "mrv_fc"];
    const tbody = $("compareTable").querySelector("tbody");
    tbody.innerHTML = order
      .map((id) => {
        const r = data[id];
        if (!r) return "";
        return `<tr>
          <td>${r.label}</td>
          <td class="${r.success ? "ok-yes" : "ok-no"}">${r.success ? "yes" : "no"}</td>
          <td>${r.runtime_ms.toFixed(2)}</td>
          <td>${r.nodes}</td>
          <td>${r.backtracks}</td>
        </tr>`;
      })
      .join("");

    const preferred = data.mrv_fc?.success
      ? data.mrv_fc
      : order.map((id) => data[id]).find((x) => x?.success);
    if (preferred) {
      state.bulbs = new Set((preferred.bulbs || []).map(([r, c]) => key(r, c)));
      const sol = await fetchJSON("/api/solve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ board: state.board, method: "mrv_fc", record_steps: false }),
      });
      if (sol.success) applySolution(sol);
      else renderBoard();
    }

    const times = order.map((id) => data[id].runtime_ms);
    const nodes = order.map((id) => data[id].nodes);
    const fastest = order[times.indexOf(Math.min(...times))];
    const fewest = order[nodes.indexOf(Math.min(...nodes))];
    $("compareNote").textContent =
      `Fastest runtime: ${data[fastest].label}. Fewest nodes: ${data[fewest].label}. ` +
      `Look at both runtime and nodes. Extra work per decision can slow things down even if the search tree is smaller.`;
    setStatus("Compared");
    $("mRuntime").textContent = `${data.mrv_fc.runtime_ms.toFixed(2)} ms`;
    $("mNodes").textContent = String(data.mrv_fc.nodes);
    $("mBacktracks").textContent = String(data.mrv_fc.backtracks);
  } catch (err) {
    setStatus("Error");
    $("compareNote").textContent = String(err);
  }
}

init().catch((err) => {
  setStatus("Init error");
  $("stepLog").textContent = String(err);
});
