const fallback = {
  mode: "public-demo",
  status: "HEALTHY",
  records: 102,
  tip: 101,
  transactions: 102,
  requiring_review: 0
};

const fallbackEvents = [
  { stage: "BITCOIN_CORE", status: "DEMO", message: "Static preview; run make lab for live regtest" },
  { stage: "VALIDATOR", status: "DEMO", message: "Deterministic verification contract ready" },
  { stage: "EVIDENCE", status: "DEMO", message: "Artifact viewer requires local API" }
];

const number = new Intl.NumberFormat("en-GB");

function render(data, source) {
  document.querySelector("#tip").textContent = data.tip === null ? "—" : number.format(data.tip);
  document.querySelector("#records").textContent = number.format(data.records);
  document.querySelector("#transactions").textContent = number.format(data.transactions);
  document.querySelector("#review").textContent = number.format(data.requiring_review);
  const status = document.querySelector("#status");
  status.textContent = data.status;
  status.className = `status ${data.status === "HEALTHY" ? "healthy" : "review"}`;
  document.querySelector("#mode").innerHTML = `<span class="pulse"></span>${source}`;
  document.querySelector("#timestamp").textContent = new Date().toISOString();
  const merkle = data.requiring_review === 0 ? "OK" : "REVIEW";
  document.querySelector("#console-line").textContent = `IBTCM0100I VERIFIED TIP=${String(data.tip ?? 0).padStart(7, "0")} RECORDS=${String(data.records).padStart(6, "0")} MERKLE=${merkle} SOURCE=${source.toUpperCase().replaceAll(" ", "_")}`;
}

fetch("api/v1/summary", { cache: "no-store" })
  .then((response) => {
    if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) throw new Error("static mode");
    return response.json();
  })
  .then((data) => render(data, "Live local API"))
  .catch(() => render(fallback, "Synthetic regtest snapshot"));

function renderEvents(items) {
  const target = document.querySelector("#events");
  target.innerHTML = "";
  [...items].reverse().forEach((item) => {
    const row = document.createElement("div");
    row.className = "event-row";
    row.innerHTML = `<time>${item.ts ? new Date(item.ts).toISOString().slice(11, 19) : "DEMO"}</time><strong>${item.stage}</strong><span>${item.message}</span><b>${item.status}</b>`;
    target.appendChild(row);
    const card = document.querySelector(`[data-stage="${item.stage}"]`);
    if (card) {
      card.classList.add("active");
      card.querySelector("b").textContent = item.status;
    }
  });
}

async function loadLab() {
  try {
    const [stateResponse, eventsResponse, artifactsResponse, transactionResponse] = await Promise.all([
      fetch("api/v1/lab", { cache: "no-store" }),
      fetch("api/v1/events", { cache: "no-store" }),
      fetch("api/v1/artifacts", { cache: "no-store" }),
      fetch("api/v1/transaction", { cache: "no-store" })
    ]);
    if (![stateResponse, eventsResponse, artifactsResponse, transactionResponse].every((response) => response.ok && response.headers.get("content-type")?.includes("application/json"))) throw new Error("static mode");
    const state = await stateResponse.json();
    const eventData = await eventsResponse.json();
    const artifactData = await artifactsResponse.json();
    const transactionData = await transactionResponse.json();
    document.querySelector("#run-mode").textContent = `${state.mode} · ${state.storage_bytes.toLocaleString()} BYTES`;
    renderEvents(eventData.items);
    renderArtifacts(artifactData.items);
    renderTransaction(transactionData);
  } catch {
    document.querySelector("#run-mode").textContent = "STATIC PREVIEW · LOCAL LAB OFFLINE";
    renderEvents(fallbackEvents);
  }
}

function renderTransaction(data) {
  if (!data.lifecycle?.length) return;
  const final = data.lifecycle[data.lifecycle.length - 1];
  document.querySelector("#txid").textContent = data.txid;
  document.querySelector("#tx-amount").textContent = `${number.format(final.amount_sats)} sats`;
  document.querySelector("#tx-confirmations").textContent = final.confirmations;
  document.querySelector("#tx-status").textContent = data.cobol_control?.status === "PASSED" ? "COBOL CONTROL PASSED" : final.state;
  data.lifecycle.forEach((record) => {
    const card = document.querySelector(`[data-tx-state="${record.state}"]`);
    if (card) {
      card.classList.add("complete");
      card.querySelector("b").textContent = record.state;
    }
  });
}

function renderArtifacts(items) {
  const list = document.querySelector("#artifact-list");
  list.innerHTML = "";
  items.forEach((item) => {
    const button = document.createElement("button");
    button.textContent = item.filename;
    button.addEventListener("click", async () => {
      const response = await fetch(item.url, { cache: "no-store" });
      document.querySelector("#artifact-name").textContent = item.filename;
      document.querySelector("#artifact-content").textContent = await response.text();
      list.querySelectorAll("button").forEach((candidate) => candidate.classList.remove("selected"));
      button.classList.add("selected");
    });
    list.appendChild(button);
  });
  if (items.length) list.querySelector("button").click();
}

loadLab();
