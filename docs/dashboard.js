const elements = (id) => document.getElementById(id);
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 5, minimumFractionDigits: 5 });
const buttons = [...document.querySelectorAll("[data-run]")];
const modelNames = {
  small: ["Llama 3.1 8B", "Simple"],
  medium: ["Gemma 3 27B", "Moderate"],
  premium: ["Qwen3 235B", "Complex"],
};

function render(run) {
  const total = run.generation + run.verification;
  const difference = ((total - run.premium) / run.premium) * 100;
  const delta = elements("cost-delta");
  delta.textContent = difference === 0 ? "Even" : `${Math.abs(difference).toFixed(1)}% ${difference < 0 ? "lower" : "higher"}`;
  delta.className = difference < 0 ? "positive" : "higher";
  elements("requests").textContent = `${run.successful} / ${run.attempted}`;
  elements("latency").textContent = `${run.p95Seconds.toFixed(2)} s p95 response time`;
  elements("quality").textContent = run.graded ? `${(run.passed / run.graded * 100).toFixed(1)}%` : "—";
  elements("quality-detail").textContent = `${run.passed} of ${run.graded} sampled answers`;
  elements("generation-cost").textContent = money.format(run.generation);
  elements("total-cost").textContent = money.format(total);
  elements("premium-cost").textContent = money.format(run.premium);
  const maxCost = Math.max(total, run.premium);
  for (const [id, value] of Object.entries({
    "generation-bar": run.generation,
    "total-generation-bar": run.generation,
    "verification-bar": run.verification,
    "premium-bar": run.premium,
  })) {
    elements(id).style.width = `${value / maxCost * 100}%`;
  }

  const items = Object.entries(modelNames).map(([key, [model, tier]]) => {
    const item = document.createElement("li");
    const label = document.createElement("div");
    label.textContent = model;
    const detail = document.createElement("small");
    detail.textContent = tier;
    label.append(detail);
    const count = document.createElement("strong");
    count.textContent = `${run.routes[key]} · ${(run.routes[key] / run.successful * 100).toFixed(1)}%`;
    item.append(label, count);
    return item;
  });
  elements("routes").replaceChildren(...items);
  elements("run-note").textContent = run.note;
  elements("report-link").href = `https://github.com/ektav118/llm-cost-autopilot/blob/project/hugging-face-autopilot/reports/${run.report}`;
  elements("run-panel").hidden = false;
}

async function start() {
  try {
    const result = await fetch("benchmarks.json", { cache: "no-cache" });
    if (!result.ok) throw new Error("Benchmark unavailable");
    const dataset = await result.json();
    for (const button of buttons) {
      button.hidden = !dataset[button.dataset.run];
      button.addEventListener("click", () => {
        for (const peer of buttons) peer.setAttribute("aria-pressed", String(peer === button));
        render(dataset[button.dataset.run]);
      });
    }
    const initial = dataset.tuned ? "tuned" : "initial";
    buttons.find((button) => button.dataset.run === initial).click();
  } catch {
    elements("load-error").hidden = false;
  }
}

start();
