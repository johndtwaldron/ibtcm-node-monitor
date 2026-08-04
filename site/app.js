const number = new Intl.NumberFormat("en-GB");
const byId = (id) => document.getElementById(id);
const scriptedTxid = "9f64a747e1b97f131fabb6b447296c9b6f0201e79fb3c5356e6c77e89b6a806a";
const apiBase = String(window.IBTCM_API_BASE || "").replace(/\/$/, "");
const apiUrl = (path) => `${apiBase}/${path.replace(/^\//, "")}`;

let localApi = false;
let polling = null;
let seenEvents = 0;
let visibleEvents = [];
let animationQueue = [];
let animating = false;
let controlToken = null;
let activeScenario = "standard-payment";
let terminalPanel = "MENU";
let lastTransaction = null;
let lastJob = { status: "READY", run_number: 0, scenario_id: null };

const fallbackScenarios = [
  { id: "standard-payment", title: "Standard treasury payment", expected: "PASS" },
  { id: "fee-policy-warning", title: "Fee policy warning", expected: "WARNING" },
  { id: "lifecycle-negative-control", title: "Lifecycle negative control", expected: "EXPECTED_REJECTION" }
];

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
  lastTransaction = null;
  renderTerminal();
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
  renderTerminal();
}

function fit(value, width) {
  return String(value ?? "").slice(0, width).padEnd(width, " ");
}

function screen(lines) {
  const normalized = lines.slice(0, 24).map((line) => fit(line, 80));
  while (normalized.length < 24) normalized.push(" ".repeat(80));
  byId("operator-output").textContent = normalized.join("\n");
}

function renderTerminal() {
  const scenario = fallbackScenarios.find((item) => item.id === (lastJob.scenario_id || activeScenario));
  const heading = `IBTCM ${terminalPanel}  JOB=IBTCM01  STATUS=${lastJob.status || "READY"}`;
  if (terminalPanel === "SDSF") {
    const rows = visibleEvents.slice(-15).map((item, index) =>
      `${String(index + 1).padStart(2, "0")} ${fit(item.stage, 18)} ${fit(item.status, 18)} ${fit(item.message, 36)}`
    );
    screen([heading, "SDSF STATUS DISPLAY  ALL CLASSES", "NP JOBNAME  STEP/AREA           STATUS             MESSAGE", "-- -------- ------------------ ------------------ --------------------", ...rows, "", "PF3=MENU PF5=JCL PF6=COBOL PF7=TX"]);
    return;
  }
  if (terminalPanel === "JCL") {
    screen([heading, "EDIT       IBTCM.JCL(IBTCM01) - 01.00", "//IBTCM01 JOB (POC),'BTC MONITOR',CLASS=A,MSGCLASS=H,NOTIFY=&SYSUID", "//NODEOBS  EXEC PGM=BPXBATCH", "//STDPARM  DD *", "SH /usr/lpp/ibtcm/bin/observe --scenario=&SCENARIO", "/*", "//TXCTL    EXEC PGM=IBTCMTXL,COND=(0,NE)", "//TXFILE   DD DISP=SHR,DSN=IBTCM.EVIDENCE.TXLIFE", "//TXRPT    DD SYSOUT=*", "//POLICY   EXEC PGM=IBTCMPOL,COND=(0,NE)", "//POLRPT   DD SYSOUT=*", "//* DESIGN TARGET ONLY: THIS DEMO RUNS PYTHON + GNUCOBOL, NOT z/OS", "", "PF3=MENU PF4=SDSF PF6=COBOL PF7=TX"]);
    return;
  }
  if (terminalPanel === "COBOL") {
    const scenarioLine = scenario?.id === "fee-policy-warning" ? "IBTCMPOL EXPECTED RC=0004 POLICY WARNING" : scenario?.id === "lifecycle-negative-control" ? "IBTCMTXL NEGATIVE COPY EXPECTED RC=0008" : "IBTCMTXL EXPECTED RC=0000";
    screen([heading, "VIEW       IBTCM.COBOL(CONTROLS)", "000100 IDENTIFICATION DIVISION.", "000200 PROGRAM-ID. IBTCMTXL.", "000300* FIXED-WIDTH TRANSACTION LIFECYCLE CONTROL", "000400 EVALUATE TX-SEQUENCE", "000500   WHEN 1 EXPECT CREATED", "000600   WHEN 2 EXPECT BROADCAST", "000700   WHEN 3 EXPECT MEMPOOL", "000800   WHEN 4 EXPECT MINED", "000900   WHEN 5 EXPECT CONFIRMED", "001000 END-EVALUATE", "", scenarioLine, "CONSENSUS VALIDATION REMAINS IN DETERMINISTIC PYTHON", "COBOL PERFORMS ENTERPRISE RECONCILIATION / POLICY CONTROL", "", "PF3=MENU PF4=SDSF PF5=JCL PF7=TX"]);
    return;
  }
  if (terminalPanel === "TX") {
    const final = lastTransaction?.lifecycle?.at(-1);
    screen([heading, "IBTCM TRANSACTION FACTS", `SCENARIO . . : ${scenario?.title || activeScenario}`, `TXID . . . . : ${lastTransaction?.txid || "NOT YET CREATED"}`, `AMOUNT SATS  : ${final?.amount_sats ?? "-"}`, `FEE SATS . . : ${final?.fee_sats ?? "-"}`, `BLOCK HEIGHT : ${final?.block_height ?? "-"}`, `CONFIRMATIONS: ${final?.confirmations ?? "-"}`, `LIFECYCLE . .: ${lastTransaction?.lifecycle?.map((item) => item.state).join(" > ") || "WAITING"}`, `COBOL RC  . .: ${lastTransaction?.cobol_control?.return_code ?? "-"}`, `SCENARIO RC .: ${lastTransaction?.scenario_control?.return_code ?? "-"}`, "", "SOURCE: BITCOIN CORE REGTEST RPC", "FACTS SHARED WITH MODERN WEB VIEW AND GENERATED REPORT", "", "PF3=MENU PF4=SDSF PF5=JCL PF6=COBOL"]);
    return;
  }
  screen([heading, "", "                 IBTCM BITCOIN NODE CONTROL SUBSYSTEM", "", " OPTION  DESCRIPTION", " ------  ------------------------------------------------------------", "   1     NODE AND JOB STATUS", "   2     SDSF-LIKE LIVE JOB OUTPUT", "   3     JCL DESIGN-TARGET MEMBER", "   4     COBOL CONTROL SOURCE / RETURN CODES", "   5     TRANSACTION FACTS", "", ` SCENARIO: ${scenario?.title || activeScenario}`, ` EXPECTED: ${scenario?.expected || "PASS"}`, "", " ENTER OPTION 1-5 OR SUBMIT", "", " This is an honest 3270-style display, not a terminal emulator session.", " The same live API facts drive this panel and the modern interface.", "", "PF3=MENU PF4=SDSF PF5=JCL PF6=COBOL PF7=TX"]);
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
  if (stage === "COBOL_POLICY" || stage === "COBOL_NEGATIVE") stage = "COBOL_CONTROL";
  if (stage === "TREASURY_REPORT") stage = "REPORT";
  const card = document.querySelector(`[data-stage="${stage}"]`);
  if (card) {
    card.classList.add("active");
    if (["COMPLETE", "WRITTEN", "PASSED", "SIMULATED", "EXPECTED_WARNING", "EXPECTED_REJECTION"].includes(item.status)) card.classList.add("complete");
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
    fetchJson(apiUrl("api/v1/summary")), fetchJson(apiUrl("api/v1/lab")), fetchJson(apiUrl("api/v1/artifacts")), fetchJson(apiUrl("api/v1/transaction"))
  ]);
  renderSummary(summary, apiBase ? "Live hosted runner" : "Live local API");
  byId("run-mode").textContent = `${state.mode} · ${number.format(state.storage_bytes)} BYTES`;
  renderArtifacts(artifacts.items);
  renderTransaction(transaction);
}

async function pollJob() {
  try {
    const job = await fetchJson(apiUrl("api/v1/job"));
    lastJob = job;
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
    activeScenario = byId("scenario-select").value;
    await fetchJson(apiUrl("api/v1/jobs"), {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-IBTCM-Control": controlToken },
      body: JSON.stringify({ scenario_id: activeScenario })
    });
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
  activeScenario = byId("scenario-select").value;
  for (const item of showcaseEvents) {
    animationQueue.push(item);
    await drainQueue();
  }
  renderSummary({ status: "HEALTHY", records: 102, tip: 101, transactions: 103, requiring_review: 0 }, "Scripted Pages showcase");
  renderTransaction({
    scripted: true,
    txid: scriptedTxid,
    lifecycle: ["CREATED", "BROADCAST", "MEMPOOL", "MINED", "CONFIRMED"].map((state, index) => ({ state, amount_sats: 1000000, confirmations: index === 4 ? 2 : index === 3 ? 1 : 0 })),
    cobol_control: { status: "PASSED", return_code: 0 },
    scenario: fallbackScenarios.find((item) => item.id === activeScenario),
    scenario_control: activeScenario === "fee-policy-warning" ? { status: "EXPECTED_WARNING", return_code: 4 } : activeScenario === "lifecycle-negative-control" ? { status: "EXPECTED_REJECTION", return_code: 8 } : { status: "NOT_APPLICABLE", return_code: null }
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
  lastTransaction = data;
  byId("txid").textContent = data.txid;
  byId("tx-amount").textContent = `${number.format(final.amount_sats)} sats`;
  byId("tx-confirmations").textContent = final.confirmations;
  byId("tx-status").textContent = data.scripted
    ? "SCRIPTED COBOL RC=0"
    : data.cobol_control?.status === "PASSED" ? "COBOL CONTROL PASSED" : final.state;
  const scenario = data.scenario || fallbackScenarios.find((item) => item.id === activeScenario);
  byId("scenario-result").textContent = `${scenario?.title || "Standard payment"}: consensus lifecycle ${data.cobol_control?.status || "observed"}; additional scenario control ${data.scenario_control?.status || "not applicable"}${data.scenario_control?.return_code == null ? "" : ` (RC=${data.scenario_control.return_code})`}.`;
  data.lifecycle.forEach((record) => {
    const card = document.querySelector(`[data-tx-state="${record.state}"]`);
    if (card) {
      card.classList.add("complete");
      card.querySelector("b").textContent = record.state;
    }
  });
  renderTerminal();
}

function renderArtifacts(items) {
  const list = byId("artifact-list");
  list.innerHTML = "";
  items.forEach((item) => {
    const button = document.createElement("button");
    button.textContent = item.filename;
    button.addEventListener("click", async () => {
      const response = await fetch(apiBase && item.url.startsWith("/") ? `${apiBase}${item.url}` : item.url, { cache: "no-store" });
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
  byId("scenario-select").addEventListener("change", () => { activeScenario = byId("scenario-select").value; renderTerminal(); });
  const selectPanel = (panel) => { terminalPanel = panel; renderTerminal(); };
  document.querySelectorAll("[data-pf]").forEach((button) => button.addEventListener("click", () => selectPanel(button.dataset.pf)));
  const submitTerminalCommand = () => {
    const command = byId("terminal-command").value.trim().toUpperCase();
    byId("terminal-command").value = "";
    const panels = { "1": "MENU", "2": "SDSF", "3": "JCL", "4": "COBOL", "5": "TX", MENU: "MENU", SDSF: "SDSF", JCL: "JCL", COBOL: "COBOL", TX: "TX" };
    if (command === "SUBMIT") startJob(); else selectPanel(panels[command] || "MENU");
  };
  byId("terminal-enter").addEventListener("click", submitTerminalCommand);
  byId("terminal-command").addEventListener("keydown", (event) => { if (event.key === "Enter") submitTerminalCommand(); });
  byId("view-toggle").addEventListener("click", () => {
    document.body.classList.toggle("green-screen");
    byId("view-toggle").textContent = document.body.classList.contains("green-screen") ? "RETURN TO MODERN VIEW" : "OPEN z/OS-STYLE VIEW";
  });
  try {
    const [summary, job, session] = await Promise.all([fetchJson(apiUrl("api/v1/summary")), fetchJson(apiUrl("api/v1/job")), fetchJson(apiUrl("api/v1/session"))]);
    localApi = true;
    controlToken = session.token;
    lastJob = job;
    if (session.scenarios?.length) {
      byId("scenario-select").innerHTML = session.scenarios.map((item) => `<option value="${item.id}">${item.title}</option>`).join("");
    }
    if (job.scenario_id) {
      activeScenario = job.scenario_id;
      byId("scenario-select").value = job.scenario_id;
    }
    renderSummary(summary, apiBase ? "Live hosted runner · operator controlled" : "Live local API · operator controlled");
    byId("run-mode").textContent = `${apiBase ? "HOSTED" : "LOCAL"} REGTEST READY · PRESS RUN`;
    byId("run-job").textContent = apiBase ? "RUN IBTCM01 REMOTELY" : "RUN IBTCM01 LOCALLY";
    queueEvents(job.events || []);
    if (job.status === "COMPLETE") await refreshArtifacts();
  } catch {
    localApi = false;
    renderSummary({ status: "NO_DATA", records: 0, tip: null, transactions: 0, requiring_review: 0 }, "GitHub Pages · scripted showcase");
    byId("run-mode").textContent = "STATIC PAGES MODE · SCRIPTED DEMONSTRATION";
    byId("run-job").textContent = "RUN SCRIPTED SHOWCASE";
    queueEvents([{ stage: "JOB", status: "READY", message: "Static showcase ready; no Bitcoin Core or COBOL process is running", ts: new Date().toISOString() }]);
  }
  renderTerminal();
}

initialize();
