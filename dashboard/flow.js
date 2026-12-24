// flow.js: the animated pipeline on the "How it works" page.
// how_page.py sends the example questions in "data". Their numbers come from real runs.

// ----- 1. The colours: one per kind of step -----
const C = { you: "#4C82F7", llm: "#9A7DFF", jev: "#EE5FA0", search: "#1E9BF0", check: "#CC8A10",
            yes: "#0FB5A6", ask: "#CC8A10", no: "#8A9BC0" };

// ----- 2. The steps: place on the map, name, tool, small picture, explanation -----
const NODES = {
  question: ["middle", 1, "Your question", "In your own words", C.you, "M4 5h16v11H9l-5 4z",
    "You can ask in everyday language, even with typos."],
  reword: ["middle", 2, "Reword it", "gpt-oss-20b", C.llm, "M4 20l1-5L16 4l4 4L9 19z M14 6l4 4",
    "People say \"pay bump\" and the handbook says \"salary increase\". A small LLM rewrites the question in HR terms, so the search has a better chance."],
  jev: ["middle", 3, "Same meaning?", "Jev: at least 80%", C.jev, "M4 9h16 M4 15h16 M15 4L9 20",
    "Rewording can change what you asked. A second model, Jev, scores how well the two questions match. Below 80%, the rewording isn't trusted."],
  both: ["left", 4, "Use both", "Both questions", C.search, "M4 7h11 M4 12h16 M4 17h11",
    "The rewording is safe, so both questions are searched. The one with the better match is kept."],
  own: ["right", 4, "Use yours only", "Not the rewording", C.search, "M12 12a4 4 0 100-8 4 4 0 000 8z M4 21c1-5 15-5 16 0",
    "The rewording might be wrong, so only your own words are searched."],
  search: ["middle", 5, "Search, rerank", "601 pieces to 5", C.search, "M10.5 17a6.5 6.5 0 100-13 6.5 6.5 0 000 13z M15.5 15.5L21 21",
    "BM25 matches exact words and embeddings match meaning. Both lists are combined, then a reranker reads the question with each piece and keeps the 5 best."],
  limit: ["middle", 6, "Good enough?", "Score at least -7.5", C.check, "M4 17a8 8 0 1116 0 M12 17l4-6",
    "The reranker's best score must reach -7.5. I chose this limit on practice questions. My first guess, 0, blocked 10 of 16 good ones."],
  write: ["left", 7, "Read and write", "gpt-oss-120b", C.llm, "M6 3h8l4 4v14H6z M9 12h6 M9 16h6",
    "A bigger LLM answers using only those 5 pieces and cites them. If they don't contain the answer, it must say so. That's the second safety check."],
  retry: ["right", 7, "Try rewording", "Finds more?", C.search, "M20 12a8 8 0 11-3-6 M20 3v5h-5",
    "Your own words found nothing good, so the untrusted rewording gets one try. It is never answered directly, because it may not be what you meant."],
  answer: ["left", 8, "Answer", "With its sources", C.yes, "M4 12l5 5L20 6",
    "A short answer, with links to the exact handbook sections it came from."],
  unknown: ["middle", 8, "I don't know", "No guessing", C.no, "M12 21a9 9 0 100-18 9 9 0 000 18z M6 6l12 12",
    "When the evidence is weak, the chatbot refuses. In my final test it refused all 6 questions the handbook can't answer."],
  mean: ["right", 8, "Did you mean?", "You decide", C.ask, "M9 9a3 3 0 116 0c0 2-3 2-3 5 M12 18v.5",
    "The rewording found something, but it may not be what you asked. So the chatbot checks with you first."],
};

// ----- 3. The arrows: from, to, label -----
const EDGES = [["question", "reword"], ["reword", "jev"], ["jev", "both", "yes"], ["jev", "own", "no"],
  ["both", "search"], ["own", "search"], ["search", "limit"], ["limit", "write", "yes"],
  ["limit", "retry", "no, own words"], ["limit", "unknown", "no"], ["write", "answer"], ["write", "unknown"],
  ["retry", "mean"], ["retry", "unknown"]];

const SVG = "http://www.w3.org/2000/svg";
const PAUSE = 1500, TRAVEL = 700;        // milliseconds at each step, and between two steps

function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  node.className = className; node.textContent = text;
  return node;
}
function draw(tag, className, parent) {
  const node = parent.appendChild(document.createElementNS(SVG, tag));
  node.setAttribute("class", className);
  return node;
}

export default function ({ data, parentElement }) {
  const root = parentElement.querySelector(".flow");
  if (root.dataset.ready) return;        // Streamlit may call this again: build it only once
  root.dataset.ready = "yes";
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ----- 4. The example buttons -----
  const examples = root.appendChild(el("div", "examples"));
  examples.append(el("span", "soft", "Follow a question:"));
  const buttons = data.examples.map((example, i) => {
    const button = examples.appendChild(el("button", "example", example.short));
    button.onclick = () => { showMap(); play(i); };
    return button;
  });

  // ----- 5. The map -----
  const halves = root.appendChild(el("div", "halves"));
  const map = halves.appendChild(el("div", "map"));
  const edgeLayer = draw("svg", "edges", map);
  const boxes = {};
  for (const [id, [column, row, name, tool, colour, icon]] of Object.entries(NODES)) {
    const box = boxes[id] = map.appendChild(el("button", `node ${column} ${row === 8 ? "last" : ""}`));
    box.style.gridRow = row; box.style.setProperty("--c", colour);
    const picture = draw("svg", "", box);
    picture.setAttribute("viewBox", "0 0 24 24");
    draw("path", "", picture).setAttribute("d", icon);
    const words = box.appendChild(el("span"));
    words.append(el("b", "", name), el("small", "", tool));
    box.badge = box.appendChild(el("span", "value"));
    box.append(el("span", "info", "i"));
    box.onclick = () => explain(id);
  }
  const edges = {};
  for (const [from, to, label] of EDGES) {
    const path = draw("path", "edge", edgeLayer);
    edges[`${from}-${to}`] = { path, from, to, text: label ? draw("text", "edge-label", edgeLayer) : null, label };
  }
  const ball = draw("circle", "ball", edgeLayer);
  ball.setAttribute("r", 7);

  // Measure the boxes and draw each arrow between them. Runs again when the size changes
  function layout() {
    const spot = (box) => ({ x: box.offsetLeft + box.offsetWidth / 2, top: box.offsetTop,
      bottom: box.offsetTop + box.offsetHeight, left: box.offsetLeft, right: box.offsetLeft + box.offsetWidth });
    for (const { path, from, to, text, label } of Object.values(edges)) {
      const a = spot(boxes[from]), b = spot(boxes[to]);
      if (a.top === b.top) {             // side by side: a straight arrow to the right
        const y = (a.top + a.bottom) / 2;
        path.setAttribute("d", `M${a.right} ${y} L${b.left} ${y}`);
        continue;
      }
      // Arrows to the middle column's "I don't know" arrive a little apart
      const endX = to === "unknown" ? b.x + { write: -26, limit: 0, retry: 26 }[from]
        : to === "search" ? b.x + (from === "both" ? -30 : 30) : b.x;
      const startX = a.x === b.x ? a.x : a.x + Math.sign(b.x - a.x) * (from === "limit" || from === "jev" ? 34 : 18);
      const half = (a.bottom + b.top) / 2;
      path.setAttribute("d", `M${startX} ${a.bottom} C${startX} ${half + 6} ${endX} ${half - 6} ${endX} ${b.top}`);
      if (text) {
        const middle = path.getPointAtLength(path.getTotalLength() * (from === "limit" && to === "unknown" ? .25 : .55));
        const side = endX < startX ? -1 : 1;
        text.textContent = label;
        text.setAttribute("text-anchor", endX === startX ? "start" : side < 0 ? "end" : "start");
        text.setAttribute("x", middle.x + side * 8); text.setAttribute("y", middle.y - 3);
      }
    }
  }
  new ResizeObserver(() => {
    layout();
    closePopup();
  }).observe(map);

  // Does the whole map fit on the screen? (48 = the bar at the top of the page)
  const fits = () => map.offsetHeight <= innerHeight - 48;

  // One smooth scroll that brings the map into view. Only after a click, never by itself
  function showMap() {
    closePopup();
    halves.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
    followBall = !fits();                // a small screen follows the ball instead
  }
  let followBall = false;

  // ----- 6. The story, and the pop-up that explains a step -----
  const story = halves.appendChild(el("div", "story"));
  const title = story.appendChild(el("h3")), now = story.appendChild(el("div", "now-step"));
  const dots = story.appendChild(el("div", "dots"));
  const again = story.appendChild(el("button", "tool", "Play again"));
  again.onclick = () => { showMap(); play(current); };

  // Show one step at a time. The dots below it lead back to the earlier steps
  function showStep(index) {
    const all = data.examples[current].steps.filter((step) => step[1]);
    const [id, text, value] = all[index], colour = NODES[id][4];
    const box = el("div", "step"); box.style.setProperty("--c", colour);
    box.append(el("p", "soft", `Step ${index + 1} of ${all.length}`), el("b", "", NODES[id][2]));
    if (value) box.append(el("div", "big", value));
    box.append(el("p", "", text));
    now.replaceChildren(box);
    while (dots.children.length <= index) {
      const place = dots.children.length, dot = el("button", "dot");
      dot.style.setProperty("--c", NODES[all[place][0]][4]);
      dot.setAttribute("aria-label", `Show step ${place + 1}`);
      dot.onclick = () => showStep(place);
      dots.append(dot);
    }
    [...dots.children].forEach((dot, i) => dot.classList.toggle("chosen", i === index));
  }

  let popup = null;
  function closePopup() { popup?.remove(); popup = null; }
  function explain(id) {
    closePopup();
    const [column, , name, , colour, , text] = NODES[id], box = boxes[id];
    popup = halves.appendChild(el("div", "popup"));
    popup.setAttribute("role", "dialog"); popup.setAttribute("aria-label", name);
    popup.style.setProperty("--c", colour);
    const close = el("button", "", "×"); close.setAttribute("aria-label", "Close"); close.onclick = closePopup;
    popup.append(el("b", "", name), el("p", "", text), close);

    // Place it beside the step: on the right, or on the left if there's no room. On a phone: below
    const left = map.offsetLeft + box.offsetLeft, top = map.offsetTop + box.offsetTop, room = halves.offsetWidth;
    let x = column === "right" ? left - popup.offsetWidth - 12 : left + box.offsetWidth + 12, y = top - 8;
    if (room < 640) { x = left + box.offsetWidth / 2 - popup.offsetWidth / 2; y = top + box.offsetHeight + 10; }
    popup.style.left = `${Math.max(4, Math.min(room - popup.offsetWidth - 4, x))}px`;
    popup.style.top = `${Math.max(0, Math.min(halves.offsetHeight - popup.offsetHeight, y))}px`;
  }
  // Close it with a click anywhere else, or with the Escape key
  const outside = (event) => {
    if (!root.isConnected) { document.removeEventListener("click", outside); return; }
    if (popup && !event.composedPath().some((n) => n === popup || n.classList?.contains("node"))) closePopup();
  };
  document.addEventListener("click", outside);
  root.addEventListener("keydown", (event) => { if (event.key === "Escape") closePopup(); });

  // ----- 7. Playing an example -----
  let current = 0, run = 0;              // run changes with every play, so an old one stops
  const wait = (ms) => new Promise((done) => setTimeout(done, calm ? 0 : ms));

  // Move the ball along one arrow
  function travel(path, id) {
    if (calm) return Promise.resolve();
    return new Promise((done) => {
      const start = performance.now(), length = path.getTotalLength();
      const frame = (now) => {
        const t = Math.min(1, Math.max(0, (now - start) / TRAVEL));
        const eased = t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2;
        const point = path.getPointAtLength(length * eased);
        ball.setAttribute("cx", point.x); ball.setAttribute("cy", point.y);
        ball.style.opacity = t < 1 && id === run ? 1 : 0;
        t < 1 && id === run && root.isConnected ? requestAnimationFrame(frame) : done();
      };
      requestAnimationFrame(frame);
    });
  }

  async function play(index) {
    const id = ++run;
    current = index;
    const example = data.examples[index];
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", i === index));

    // Clear the last run
    for (const box of Object.values(boxes)) { box.classList.remove("on", "now", "busy"); box.badge.className = "value"; }
    for (const { path } of Object.values(edges)) path.setAttribute("class", "edge");
    title.textContent = example.question; now.replaceChildren(); dots.replaceChildren();
    let shown = 0;

    let before = null;
    for (const [step, text, value] of example.steps) {
      const box = boxes[step], colour = NODES[step][4];
      if (before) {
        const { path } = edges[`${before}-${step}`];
        path.style.setProperty("--c", colour); path.setAttribute("class", "edge on");
        await travel(path, id);
        if (id !== run) return;          // another example was started
        boxes[before].classList.remove("now");
      }
      box.classList.add("on", "now");
      if (value) { box.badge.textContent = value; box.badge.className = "value has"; }
      if (text) showStep(shown++);
      if (followBall) box.scrollIntoView({ behavior: "smooth", block: "center" });
      before = step;
      box.classList.add("busy");         // the block pulses while the ball waits
      await wait(text ? PAUSE : 500);
      if (id !== run) return;
      box.classList.remove("busy");
    }
  }

  layout();
  setTimeout(() => play(0), 400);
}
