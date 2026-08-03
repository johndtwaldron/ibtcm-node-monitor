const fallback = {
  mode: "public-demo",
  status: "HEALTHY",
  records: 102,
  tip: 101,
  transactions: 102,
  requiring_review: 0
};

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
