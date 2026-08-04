const number = new Intl.NumberFormat("en-GB");
const byId = (id) => document.getElementById(id);
const scriptedTxid = "9f64a747e1b97f131fabb6b447296c9b6f0201e79fb3c5356e6c77e89b6a806a";

let localApi = false;
let polling = null;
let seenEvents = 0;
let visibleEvents = [];
let animationQueue = [];
let animating = false;

const showcaseEvents = [
  ["JOB", "SUBMITTED", "IBTCM01 scripted showcase submitted"],
  ["BITCOIN_CORE", "RUNNING", "Private regtest node and wallets ready"],
  ["TX_LIFECYCLE", "CREATED", "Treasury transaction funded and signed"],
  ["TX_LIFECYCLE", "BROADCAST", "Transaction accepted by Bitcoin Core"],
  ["TX_LIFECYCLE", "MEMPOOL", "Transaction observed in the mempool"],
  ["TX_LIFECYCLE", "MINED", "Transaction included in a regtest block"],
  ["TX_LIFECYCLE", "CONFIRMED", "Second confirmation observed"],
  ["VALIDATOR", "RUNNING", "Recomputing Merkle roots and chain links"],
  ["VALIDATOR", "COMPLETE", "All observed blocks passed deterministic checks"],
  ["EVIDENCE", "WRITTEN", "Evidence records materialized"],
  ["MQ_ADAPTER", "SIMULATED", "MQ-contract lifecycle events written"],
  ["JES_SDSF", "SIMULATED", "Operator spool output generated"],
  ["COBOL_CONTROL", "PASSED", "GnuCOBOL reconciliation returned RC=0"],
  ["REPORT", "COMPLETE", "Treasury and integrity reports generated"],
  ["JOB", "COMPLETE", "IBTCM01 scripted showcase complete"]
].map(([stage, status, message], index) => ({ stage, status, message, ts: new Date(Date.now() + index * 1000).toISOString() }));

function renderSummary(data, source) {
  byId("tip").textContent = data.tip == null ? "—" : number.format(data.tip);
  byId("records").textContent = number.format(data.records || 0);
  byId("transactions").textContent = number.format(data.transactions || 0);
  byId("review").textContent = number.format(data.requiring_review || 0);
  const status = byId("status");
  status.textContent = data.status;
  status.className = `status ${data.status === "HEALTHY" ? "healthy" : "review"}`;
  byId("mode").innerHTML = `<span class="pulse"></span>${source}`;
  byId("timestamp").textContent = new Date().toISOString();
  const merkle = data.requiring_review === 0 ? "OK" : "REVIEW";
  byId("console-line").textContent = data.records
    ? `IBTCM0100I VERIFIED TIP=${String(data.tip).padStart(7, "0")} RECORDS=${String(data.records).padStart(6, "0")} MERKLE=${merkle}`
    : "IBTCM0001I NODE READY — PRESS RUN IBTCM01";
}

function resetRun() {
  seenEvents = 0;
  visibleEvents = [];
  animationQueue = [];
  byId("events").innerHTML = "";
  byId("operator-output").textContent = "READY\n===> SUBMIT 'IBTCM.JCL(IBTCM01)'";
  document.querySelectorAll(".system-card").forEach((card) => {
    card.classList.remove("active", "complete");
    card.querySelector("b").textContent = "WAITING";
  });
  document.querySelectorAll("[data-tx-state]").forEach((card) => {
    card.classList.remove("active", "complete");
    card.querySelector("b").textContent = "WAITING";
  });
  byId("txid").textContent = "Awaiting transaction creation";
  byId("tx-amount").textContent = "—";
  byId("tx-confirmations").textContent = "—";
  byId("tx-status").textContent = "RUNNING";
}

function appendOperatorLine(item) {
  const clock = item.ts ? new Date(item.ts).toISOString().slice(11, 19) : "00:00:00";
  const line = `${clock} IBTCM ${item.stage.padEnd(18)} ${item.status.padEnd(10)} ${item.message}`;
  byId("operator-output").textContent += `\n${line}`;
  byId("operator-output").scrollTop = byId("operator-output").scrollHeight;
}

function renderVisibleEvents() {
  const target = byId("events");
  target.innerHTML = "";
  [...visibleEvents].reverse().forEach((item) => {
    const row = document.createElement("div");
    row.className = "event-row";
    row.innerHTML = `<time>${item.ts ? new Date(item.ts).toISOString().slice(11, 19) : "DEMO"}</time><strong>${item.stage}</strong><span>${item.message}</span><b>${item.status}</b>`;
    target.appendChild(row);
  });
}

function applyProgress(item) {
  visibleEvents.push(item);
  renderVisibleEvents();
  appendOperatorLine(item);
  document.querySelectorAll(".system-card.active").forEach((card) => card.classList.remove("active"));

  let stage = item.stage;
  if (stage === "COBOL_TX_CONTROL") stage = "COBOL_CONTROL";
  if (stage === "TREASURY_REPORT") stage = "REPORT";
  const card = document.querySelector(`[data-stage="${stage}"]`);
  if (card) {
    card.classList.add("active");
    if (["COMPLETE", "WRITTEN", "PASSED", "SIMULATED"].includes(item.status)) card.classList.add("complete");
    card.querySelector("b").textContent = item.status;
  }

  if (item.stage === "TX_LIFECYCLE") {
    document.querySelectorAll("[data-tx-state]").forEach((txCard) => txCard.classList.remove("active"));
    const txCard = document.querySelector(`[data-tx-state="${item.status}"]`);
    if (txCard) {
      txCard.classList.add("active", "complete");
      txCard.querySelector("b").textContent = item.status;
    }
  }
  byId("console-line").textContent = `IBTCM01 ${item.stage} ${item.status} — ${item.message}`;
}

async function drainQueue() {
  if (animating) return;
  animating = true;
  while (animationQueue.length) {
    applyProgress(animationQueue.shift());
    await new Promise((resolve) => setTimeout(resolve, 380));
  }
  animating = false;
}

function queueEvents(items) {
  if (items.length <= seenEvents) return;
  animationQueue.push(...items.slice(seenEvents));
  seenEvents = items.length;
  drainQueue();
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, { cache: "no-store", ...options });
  if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function refreshArtifacts() {
  const [summary, state, artifacts, transaction] = await Promise.all([
    fetchJson("api/v1/summary"), fetchJson("api/v1/lab"), fetchJson("api/v1/artifacts"), fetchJson("api/v1/transaction")
  ]);
  renderSummary(summary, "Live local API");
  byId("run-mode").textContent = `${state.mode} · ${number.format(state.storage_bytes)} BYTES`;
  renderArtifacts(artifacts.items);
  renderTransaction(transaction);
}

async function pollJob() {
  try {
    const job = await fetchJson("api/v1/job");
    queueEvents(job.events || []);
    byId("job-state").textContent = `JOB ${job.status} · RUN ${job.run_number}`;
    if (["COMPLETE", "FAILED"].includes(job.status)) {
      clearInterval(polling);
      polling = null;
      while (animating || animationQueue.length) await new Promise((resolve) => setTimeout(resolve, 100));
      setRunButtons(false);
      if (job.status === "COMPLETE") await refreshArtifacts();
      else byId("tx-status").textContent = "FAILED";
    }
  } catch (error) {
    clearInterval(polling);
    polling = null;
    setRunButtons(false);
    byId("console-line").textContent = `IBTCM9001E JOB POLL FAILED — ${error.message}`;
  }
}

function setRunButtons(disabled) {
  [byId("run-job"), byId("panel-submit")].forEach((button) => { button.disabled = disabled; });
}

async function startLocalJob() {
  resetRun();
  setRunButtons(true);
  try {
    await fetchJson("api/v1/jobs", { method: "POST" });
    await pollJob();
    polling = setInterval(pollJob, 450);
  } catch (error) {
    setRunButtons(false);
    byId("console-line").textContent = `IBTCM9000E SUBMIT FAILED — ${error.message}`;
  }
}

async function startShowcase() {
  resetRun();
  setRunButtons(true);
  byId("run-mode").textContent = "SCRIPTED SHOWCASE · NO LOCAL BACKEND";
  byId("job-state").textContent = "JOB RUNNING · SCRIPTED";
  for (const item of showcaseEvents) {
    animationQueue.push(item);
    await drainQueue();
  }
  renderSummary({ status: "HEALTHY", records: 102, tip: 101, transactions: 103, requiring_review: 0 }, "Scripted Pages showcase");
  renderTransaction({
    scripted: true,
    txid: scriptedTxid,
    lifecycle: ["CREATED", "BROADCAST", "MEMPOOL", "MINED", "CONFIRMED"].map((state, index) => ({ state, amount_sats: 1000000, confirmations: index === 4 ? 2 : index === 3 ? 1 : 0 })),
    cobol_control: { status: "PASSED" }
  });
  byId("job-state").textContent = "JOB COMPLETE · SCRIPTED";
  byId("artifact-content").textContent = "Static showcase complete. Run `make lab` locally for real Bitcoin Core regtest and GnuCOBOL artifacts.";
  setRunButtons(false);
}

function startJob() {
  if (localApi) startLocalJob();
  else startShowcase();
}

function renderTransaction(data) {
  if (!data.lifecycle?.length) return;
  const final = data.lifecycle[data.lifecycle.length - 1];
  byId("txid").textContent = data.txid;
  byId("tx-amount").textContent = `${number.format(final.amount_sats)} sats`;
  byId("tx-confirmations").textContent = final.confirmations;
  byId("tx-status").textContent = data.scripted
    ? "SCRIPTED COBOL RC=0"
    : data.cobol_control?.status === "PASSED" ? "COBOL CONTROL PASSED" : final.state;
  data.lifecycle.forEach((record) => {
    const card = document.querySelector(`[data-tx-state="${record.state}"]`);
    if (card) {
      card.classList.add("complete");
      card.querySelector("b").textContent = record.state;
    }
  });
}

function renderArtifacts(items) {
  const list = byId("artifact-list");
  list.innerHTML = "";
  items.forEach((item) => {
    const button = document.createElement("button");
    button.textContent = item.filename;
    button.addEventListener("click", async () => {
      const response = await fetch(item.url, { cache: "no-store" });
      byId("artifact-name").textContent = item.filename;
      byId("artifact-content").textContent = await response.text();
      list.querySelectorAll("button").forEach((candidate) => candidate.classList.remove("selected"));
      button.classList.add("selected");
    });
    list.appendChild(button);
  });
  if (!items.length) list.innerHTML = "<button disabled>Artifacts appear after the job</button>";
}

async function initialize() {
  byId("run-job").addEventListener("click", startJob);
  byId("panel-submit").addEventListener("click", startJob);
  byId("view-toggle").addEventListener("click", () => {
    document.body.classList.toggle("green-screen");
    byId("view-toggle").textContent = document.body.classList.contains("green-screen") ? "RETURN TO MODERN VIEW" : "OPEN z/OS-STYLE VIEW";
  });
  try {
    const [summary, job] = await Promise.all([fetchJson("api/v1/summary"), fetchJson("api/v1/job")]);
    localApi = true;
    renderSummary(summary, "Live local API · operator controlled");
    byId("run-mode").textContent = "LOCAL REGTEST READY · PRESS RUN";
    byId("run-job").textContent = "RUN IBTCM01 LOCALLY";
    queueEvents(job.events || []);
  } catch {
    localApi = false;
    renderSummary({ status: "NO_DATA", records: 0, tip: null, transactions: 0, requiring_review: 0 }, "GitHub Pages · scripted showcase");
    byId("run-mode").textContent = "STATIC PAGES MODE · SCRIPTED DEMONSTRATION";
    byId("run-job").textContent = "RUN SCRIPTED SHOWCASE";
    queueEvents([{ stage: "JOB", status: "READY", message: "Static showcase ready; no Bitcoin Core or COBOL process is running", ts: new Date().toISOString() }]);
  }
}

initialize();
