// dashboard.js: makes the Results dashboard interactive.
// results_page.py sends the saved results in "data". Nothing here calls Groq, Jev or the pipeline.

// ----- 1. Names and colours -----
const TYPES = { all: "All", direct: "Direct", informal: "Informal", country: "Country",
                multi: "Two-part", unanswerable: "Unanswerable" };
const MARKS = { correct: "Correct answer", refused: "Correctly refused",
                partly: "Partly right", wrong: "Wrong" };
const METHODS = { bm25: "BM25", semantic: "Semantic", hybrid: "Hybrid",
                  rerank: "Hybrid + reranker", "full pipeline": "Full pipeline" };
const SHOW_FIRST = 6;                 // questions shown before "Show more"
const LOW = -12, HIGH = 7;            // the ends of the refusal score line

// ----- 2. Small helpers -----

// Create an element: el("p", "soft", "Hello"). Text is always added as plain text.
function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

// Count from the old number to the new one, so the change is visible
function countTo(node, value, format) {
  cancelAnimationFrame(node.frame);
  if (value === null) { node.textContent = "–"; node.now = 0; return; }
  const from = node.now ?? 0, start = performance.now();
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const step = (time) => {
    const t = calm ? 1 : Math.min(1, Math.max(0, (time - start) / 900));
    node.now = from + (value - from) * (1 - (1 - t) ** 3);      // fast first, then slower
    node.textContent = format(node.now);
    if (t < 1) node.frame = requestAnimationFrame(step);
  };
  node.frame = requestAnimationFrame(step);
}

// The middle value of a list
function median(list) {
  if (!list.length) return null;
  const s = [...list].sort((a, b) => a - b), m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

const percent = (x) => `${Math.round(x * 100)}%`;

// ----- 3. The dashboard -----
export default function ({ data, parentElement }) {
  const root = parentElement.querySelector(".dash");
  if (root.dataset.ready) return;     // Streamlit may call this again: build it only once
  root.dataset.ready = "yes";

  // What the visitor has chosen
  const state = { type: "all", mark: "all", a: "full pipeline", b: "semantic", limit: data.limit, all: false,
    list: false };                       // is the list of questions open?

  // The hover box
  const tip = root.appendChild(el("div", "tip"));
  function hover(node, text) {
    const show = () => {
      tip.textContent = typeof text === "function" ? text() : text;
      const box = node.getBoundingClientRect();
      tip.style.left = Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8,
        box.left + box.width / 2 - tip.offsetWidth / 2)) + "px";
      const above = box.top - tip.offsetHeight - 8;
      tip.style.top = (above > 8 ? above : box.bottom + 8) + "px";
      tip.classList.add("on");
    };
    const hide = () => tip.classList.remove("on");
    node.addEventListener("mouseenter", show); node.addEventListener("mouseleave", hide);
    node.addEventListener("focus", show); node.addEventListener("blur", hide);
  }

  // ----- 4. The filters -----
  // The title row, with the button that opens and closes the filters
  const head = root.appendChild(el("div", "head"));
  head.append(el("h2", "", "How well does it work?"), el("span", "soft", `${data.questions.length} test questions, marked by hand`));
  const toggle = head.appendChild(el("button", "chip toggle"));
  const filters = root.appendChild(el("div", "filters"));
  filters.hidden = true;                 // closed at first, so the page starts calm
  toggle.onclick = () => { filters.hidden = !filters.hidden; update(); };
  const clear = head.appendChild(el("button", "chip clear", "Clear"));
  clear.onclick = () => { state.type = state.mark = "all"; state.all = false; update(); };
  function chips(label, options, key) {
    const row = filters.appendChild(el("div", "chips"));
    row.append(el("span", "soft", label));
    for (const [value, name] of Object.entries(options)) {
      const button = row.appendChild(el("button", "chip"));
      if (MARKS[value]) {
        const dot = button.appendChild(el("span", "dot"));
        dot.style.setProperty("--c", `var(--${value})`);
      }
      button.append(name);
      button.dataset[key] = value;
      button.onclick = () => { state[key] = value; state.all = false; update(); };
    }
  }
  chips("Question type", TYPES, "type");
  chips("Result", { all: "All", ...MARKS }, "mark");

  // Click the same slice again to remove the filter
  const toggleMark = (mark) => {
    state.mark = state.mark === mark ? "all" : mark; state.all = false;
    state.list = state.mark !== "all";   // a click on the donut also opens the matching questions
    update();
  };

  const cards = root.appendChild(el("div", "cards"));      // the row of number cards
  const grid = root.appendChild(el("div", "grid"));
  function card(className, title) {
    const box = grid.appendChild(el("section", `card ${className}`));
    if (title) box.append(el("h3", "", title));
    return box;
  }

  // ----- 5. The number cards -----
  function numberCard(label, colour) {
    const box = cards.appendChild(el("section", "card kpi"));
    box.style.setProperty("--c", `var(--${colour})`);
    box.append(el("p", "", label));
    const number = box.appendChild(el("div", "number", "0")), note = box.appendChild(el("p", "soft"));
    return { number, note };
  }
  const kpi = {
    correct: numberCard("Correct answers", "correct"),
    refused: numberCard("Correct refusals", "refused"),
    found: numberCard("Right section found", "a"),
    time: numberCard("Response time", "partly"),
  };

  // ----- 6. The search bars -----
  const barCard = card("span8 wide searches", "Which search finds the right section?");
  barCard.append(el("p", "soft", "How often it was in the top 5 results. Click a bar to compare it below."));
  const barBox = barCard.appendChild(el("div", "bars")), bars = {};
  for (const [key, name] of Object.entries(METHODS)) {
    const button = barBox.appendChild(el("button", "bar"));
    button.append(el("span", "", name));
    const fill = button.appendChild(el("div", "track")).appendChild(el("div", "fill"));
    const value = button.appendChild(el("span", "value"));
    bars[key] = { button, fill, share: value.appendChild(el("b")), count: value.appendChild(el("span", "soft")), mrr: 0 };
    button.onclick = () => { if (key !== state.a) { state.b = key; update(); } };
    hover(button, () => `${name}: ${bars[key].count.textContent} found, MRR ${bars[key].mrr.toFixed(2)}`);
  }

  // ----- 7. The donut -----
  const SVG = "http://www.w3.org/2000/svg", R = 70, ROUND = 2 * Math.PI * R;
  const donutCard = card("span4", "All test questions");
  const donut = donutCard.appendChild(document.createElementNS(SVG, "svg"));
  donut.setAttribute("viewBox", "0 0 180 180"); donut.setAttribute("class", "donut");
  donut.setAttribute("role", "img"); donut.setAttribute("aria-label", "Results by mark, listed below");
  const slices = {}, legend = {}, legendBox = el("div", "legend");
  for (const [mark, name] of Object.entries(MARKS)) {
    const c = donut.appendChild(document.createElementNS(SVG, "circle"));
    c.setAttribute("class", "slice"); c.setAttribute("cx", 90); c.setAttribute("cy", 90); c.setAttribute("r", R);
    c.setAttribute("transform", "rotate(-90 90 90)");
    c.style.stroke = `var(--${mark})`; c.style.strokeDasharray = `0 ${ROUND}`;
    c.onclick = () => toggleMark(mark);
    slices[mark] = c;
    const button = legendBox.appendChild(el("button"));
    const dot = button.appendChild(el("span", "dot")); dot.style.setProperty("--c", `var(--${mark})`);
    legend[mark] = { button, count: button.appendChild(el("b")) };
    button.append(name);
    button.onclick = () => toggleMark(mark);
    hover(c, () => `${name}: ${legend[mark].count.textContent}. Click to filter`);
  }
  const middle = donut.appendChild(document.createElementNS(SVG, "text"));
  middle.setAttribute("x", 90); middle.setAttribute("y", 97);
  const middleNote = donut.appendChild(document.createElementNS(SVG, "text"));
  middleNote.setAttribute("x", 90); middleNote.setAttribute("y", 116); middleNote.setAttribute("class", "small");
  middleNote.textContent = "questions";
  donutCard.append(legendBox);

  // ----- 8. Comparing two methods -----
  const compare = card("span6 wide", "Compare two search methods");
  const pick = compare.appendChild(el("div", "pick")), selects = {};
  for (const side of ["a", "b"]) {
    if (side === "b") pick.append(el("span", "soft", "and"));
    const select = selects[side] = pick.appendChild(el("select"));
    select.style.setProperty("--c", `var(--${side})`);
    select.setAttribute("aria-label", side === "a" ? "First method" : "Second method");
    for (const [key, name] of Object.entries(METHODS)) select.append(new Option(name, key));
    select.onchange = () => {
      const other = side === "a" ? "b" : "a";
      if (select.value === state[other]) state[other] = state[side];     // same twice: swap them
      state[side] = select.value; update();
    };
  }
  compare.append(el("p", "soft", "Each square is one answerable question. Click it to read the answer."));
  const tiles = compare.appendChild(el("div", "tiles")), keys = compare.appendChild(el("div", "keys"));

  // ----- 9. The refusal limit -----
  const limitCard = card("span6 wide", "When should it say \"I don't know\"?");
  limitCard.append(el("p", "soft", "Each dot is a practice question. Drag the limit: everything left of it is refused."));
  const plot = limitCard.appendChild(el("div", "plot"));
  const place = (score) => `${100 * (score - LOW) / (HIGH - LOW)}%`;
  [["Answerable", 0], ["Unanswerable", 66]].forEach(([name, top]) => {
    const lane = plot.appendChild(el("div", "lane")); lane.style.top = `${top + (top ? 2 : 0)}px`;
    lane.append(el("span", "", name));
  });
  const refusing = plot.appendChild(el("div", "refusing"));
  const points = data.dev.map((q, i) => {
    const point = plot.appendChild(el("span", "point"));
    point.style.left = place(q.score);
    // Move neighbours up and down a little, so the dots don't cover each other
    point.style.top = `${(q.good ? 22 : 90) + (i % 3 - 1) * 7}px`;
    point.style.setProperty("--c", q.good ? "var(--correct)" : "var(--refused)");
    hover(point, `${q.question} Score: ${q.score.toFixed(1)}`);
    return { point, ...q };
  });
  const line = plot.appendChild(el("div", "line"));
  const slider = limitCard.appendChild(el("input"));
  Object.assign(slider, { type: "range", min: LOW, max: HIGH, step: 0.5, value: state.limit });
  slider.setAttribute("aria-label", "Refusal limit");
  const verdict = limitCard.appendChild(el("div", "verdict"));
  const limitText = verdict.appendChild(el("b")), passText = verdict.appendChild(el("span")), refuseText = verdict.appendChild(el("span"));
  const presets = limitCard.appendChild(el("div", "verdict"));
  for (const [name, value] of [[`My limit (${data.limit})`, data.limit], [`My first guess (${data.old_limit})`, data.old_limit]]) {
    const button = presets.appendChild(el("button", "link", name));
    button.onclick = () => { slider.value = value; moveLimit(); };
  }
  function moveLimit() {
    const limit = Number(slider.value);
    line.style.left = place(limit);
    refusing.style.width = `calc(${place(limit)} + 10px)`;
    points.forEach((p) => p.point.classList.toggle("blocked", p.score < limit));
    const good = points.filter((p) => p.good), bad = points.filter((p) => !p.good);
    limitText.textContent = `Limit ${limit}`;
    passText.textContent = `${good.filter((p) => p.score >= limit).length} of ${good.length} good questions get through`;
    refuseText.textContent = `${bad.filter((p) => p.score < limit).length} of ${bad.length} unanswerable ones refused`;
  }
  slider.oninput = moveLimit;
  moveLimit();

  // ----- 10. The questions -----
  const listCard = card("span12", "");
  const listTitle = listCard.appendChild(el("button", "fold")), list = listCard.appendChild(el("div", "list"));
  listTitle.onclick = () => { state.list = !state.list; update(); };
  const foot = listCard.appendChild(el("div", "verdict foot"));
  const more = foot.appendChild(el("button", "chip"));
  const all = foot.appendChild(el("a", "link", "All questions available on GitHub"));
  Object.assign(all, { href: data.all_answers, target: "_blank", rel: "noopener" });
  more.onclick = () => { state.all = true; update(); };

  function questionRow(q) {
    const row = el("details");
    row.dataset.id = q.id; row.style.setProperty("--c", `var(--${q.mark})`);
    const summary = row.appendChild(el("summary"));
    summary.append(el("span", "", q.question), el("span", "mark", MARKS[q.mark]));
    const detail = row.appendChild(el("div", "detail"));
    const part = (title, text, className = "") => {
      const box = detail.appendChild(el("div", className));
      box.append(el("h4", "", title));
      if (text) box.append(el("p", "", text));
      return box;
    };
    if (q.reason) part("What went wrong", q.reason, "full");
    part("Expected answer", q.expected);
    part("Chatbot's answer", q.answer);
    if (q.ranks) {
      const places = part("Where each search put the right section", "", "full").appendChild(el("div", "places"));
      for (const [key, name] of Object.entries(METHODS))
        places.append(el("span", "", `${name}: ${q.ranks[key] ? "#" + q.ranks[key] : "not in top 5"}`));
    }
    return row;
  }

  // Open one question and scroll to it
  function openQuestion(id) {
    state.all = state.list = true; state.extra = id; update();
    const row = list.querySelector(`[data-id="${id}"]`);
    row.open = true;
    row.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // ----- 11. Redraw everything after a change -----
  function update() {
    root.querySelectorAll("[data-type]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.type === state.type));
    root.querySelectorAll("[data-mark]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.mark === state.mark));

    // The filter button names the active filters, so nobody wonders why the numbers changed
    const active = [state.type !== "all" && TYPES[state.type], state.mark !== "all" && MARKS[state.mark]].filter(Boolean);
    toggle.textContent = `Filters${active.length ? ": " + active.join(", ") : ""} ${filters.hidden ? "+" : "−"}`;
    toggle.setAttribute("aria-expanded", !filters.hidden);
    toggle.classList.toggle("active", active.length > 0);
    clear.hidden = !active.length;

    const ofType = data.questions.filter((q) => state.type === "all" || q.type === state.type);
    const shown = ofType.filter((q) => state.mark === "all" || q.mark === state.mark);
    const good = shown.filter((q) => q.ranks), bad = shown.filter((q) => !q.ranks);

    // Number cards. A dash means there are no such questions in the selection
    const fill = (box, count, total, note, format = percent) => {
      countTo(box.number, total ? count / total : null, format);
      box.note.textContent = total ? note(count, total) : "None in this selection";
    };
    fill(kpi.correct, good.filter((q) => q.mark === "correct").length, good.length, (c, t) => `${c} of ${t} questions`);
    fill(kpi.refused, bad.filter((q) => q.mark === "refused").length, bad.length, () => "Unanswerable questions",
      (x) => `${Math.round(x * bad.length)} of ${bad.length}`);      // only a few, so a count is fairer than a %
    fill(kpi.found, good.filter((q) => q.ranks["full pipeline"]).length, good.length, (c, t) => `In the top 5 for ${c} of ${t}`);
    const seconds = median(good.filter((q) => q.answered).map((q) => q.seconds));
    countTo(kpi.time.number, seconds, (x) => `${x.toFixed(1)} s`);
    kpi.time.note.textContent = seconds === null ? "None in this selection" : "Median per answer";

    // Donut: always shows every mark of the chosen type, and fades the ones not selected
    let before = 0;
    for (const mark of Object.keys(MARKS)) {
      const count = ofType.filter((q) => q.mark === mark).length, length = ofType.length ? ROUND * count / ofType.length : 0;
      const gap = count && count < ofType.length ? 3 : 0;
      slices[mark].style.strokeDasharray = `${Math.max(0, length - gap)} ${ROUND}`;
      slices[mark].style.strokeDashoffset = -before;
      const faded = state.mark !== "all" && state.mark !== mark;
      slices[mark].style.opacity = faded ? 0.25 : 1;
      legend[mark].button.style.opacity = faded ? 0.5 : 1;
      legend[mark].count.textContent = count;
      before += length;
    }
    middle.textContent = shown.length;

    // Search bars
    for (const key of Object.keys(METHODS)) {
      const ranks = good.map((q) => q.ranks[key]).filter(Boolean), bar = bars[key];
      const share = good.length ? ranks.length / good.length : 0;
      bar.fill.style.width = percent(share);
      bar.share.textContent = good.length ? percent(share) : "–";
      bar.count.textContent = `${ranks.length} of ${good.length}`;
      bar.mrr = good.length ? ranks.reduce((sum, r) => sum + 1 / r, 0) / good.length : 0;
      bar.button.className = `bar ${key === state.a ? "a" : key === state.b ? "b" : ""}`;
    }

    // Comparison: which method found which question
    selects.a.value = state.a; selects.b.value = state.b;
    const groups = { both: [], a: [], b: [], none: [] };
    good.forEach((q) => {
      const a = q.ranks[state.a], b = q.ranks[state.b];
      groups[a && b ? "both" : a ? "a" : b ? "b" : "none"].push(q);
    });
    const label = { both: "Both found it", a: `Only ${METHODS[state.a]}`, b: `Only ${METHODS[state.b]}`, none: "Neither" };
    tiles.replaceChildren(); keys.replaceChildren();
    for (const [group, list] of Object.entries(groups)) {
      for (const q of list) {
        const tile = tiles.appendChild(el("button", `tile ${group}`));
        tile.style.setProperty("--c", `var(--${group})`);
        tile.setAttribute("aria-label", `${label[group]}: ${q.question}`);
        hover(tile, `${label[group]}: ${q.question}`);
        tile.onclick = () => { tip.classList.remove("on"); openQuestion(q.id); };
      }
      const key = keys.appendChild(el("span", "key"));
      const box = key.appendChild(el("i", group)); box.style.setProperty("--c", `var(--${group})`);
      key.append(`${label[group]}: ${list.length}`);
    }
    if (!good.length) tiles.append(el("span", "soft", "No answerable questions in this selection."));

    // Questions: the listed ones, plus one that the visitor opened from a square
    const listed = shown.filter((q) => q.listed || q.id === state.extra);
    const filtered = state.type !== "all" || state.mark !== "all";
    listTitle.textContent = `Some test questions${filtered ? ` (${listed.length})` : ""} ${state.list ? "−" : "+"}`;
    listTitle.setAttribute("aria-expanded", state.list);
    list.hidden = foot.hidden = !state.list;
    const visible = state.all ? listed : listed.slice(0, SHOW_FIRST);
    list.replaceChildren(...visible.map(questionRow));
    if (!listed.length) list.append(el("p", "soft", "No questions match these filters. Choose \"All\" to see them again."));
    more.hidden = visible.length === listed.length;
    more.textContent = "Show more";
  }

  // Draw the empty charts first, then fill them, so they visibly grow
  requestAnimationFrame(() => requestAnimationFrame(update));
}
