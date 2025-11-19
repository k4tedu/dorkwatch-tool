// static/js/audit.js

const originalTitle = document.title;
let progressInterval = null;

// --- Variabel Paginasi & Layout ---
let fullResultsList = [];
let displayedItemsCount = 0;
let resultsPerPage = 5;
let hasRenderedDocsTitle = false;
let hasRenderedDriveTitle = false;

// ===== FUNGSI HELPER DOWNLOAD (STATELESS) =====
function downloadStringAsFile(content, filename, mimeType) {
  // Tambahkan BOM untuk CSV agar Excel baca UTF-8 dengan benar
  const blobContent =
    mimeType === "text/csv" ? ["\uFEFF" + content] : [content];
  const blob = new Blob(blobContent, { type: mimeType });
  const url = URL.createObjectURL(blob);

  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ===== PROGRESS BAR =====
function startProgressSimulation() {
  const progressBar = document.getElementById("progress-bar");
  const progressText = document.getElementById("progress-text");
  progressBar.style.width = "0%";
  progressText.textContent = "0%";
  let progress = 0;
  progressInterval = setInterval(() => {
    if (progress < 95) {
      progress += 1;
      progressBar.style.width = progress + "%";
      progressText.textContent = progress + "%";
    } else {
      clearInterval(progressInterval);
    }
  }, 400);
}

function stopProgressSimulation() {
  clearInterval(progressInterval);
  const progressBar = document.getElementById("progress-bar");
  const progressText = document.getElementById("progress-text");
  progressBar.style.width = "100%";
  progressText.textContent = "100%";
}

// ===== FUNGSI LOAD DATA =====
function loadCachedResults() {
  const cachedDataString = sessionStorage.getItem("auditCache");
  if (cachedDataString) {
    console.log("Memuat hasil dari cache...");
    const resultsContainer = document.getElementById("results-container");

    const txtBtn = document.getElementById("download-txt");
    const csvBtn = document.getElementById("download-csv");
    const logBtn = document.getElementById("download-log");

    try {
      const cachedData = JSON.parse(cachedDataString);
      fullResultsList = cachedData.hasil;
      displayedItemsCount = 0;

      hasRenderedDocsTitle = false;
      hasRenderedDriveTitle = false;
      document.getElementById("col-left").innerHTML = "";
      document.getElementById("col-right").innerHTML = "";
      document.getElementById("no-results-placeholder").classList.add("hidden");

      loadMoreResults();

      // Setup Tombol Download (Dari String)
      const domainName = cachedData.domain || "domain";
      const timestamp = new Date().toISOString().slice(0, 10);

      txtBtn.onclick = () =>
        downloadStringAsFile(
          cachedData.txt_content,
          `hasil_${domainName}_${timestamp}.txt`,
          "text/plain"
        );
      csvBtn.onclick = () =>
        downloadStringAsFile(
          cachedData.csv_content,
          `hasil_${domainName}_${timestamp}.csv`,
          "text/csv"
        );

      txtBtn.disabled = false;
      csvBtn.disabled = false;

      if (cachedData.log_content && logBtn) {
        logBtn.onclick = () =>
          downloadStringAsFile(
            cachedData.log_content,
            `DusterLog_${domainName}_${timestamp}.txt`,
            "text/plain"
          );
        logBtn.disabled = false;
      }

      resultsContainer.classList.remove("hidden");
    } catch (e) {
      console.error("Gagal mem-parse cache:", e);
      sessionStorage.removeItem("auditCache");
    }
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.location.hash) {
    history.replaceState(
      null,
      null,
      window.location.pathname + window.location.search
    );
    window.scrollTo(0, 0);
  }
  loadCachedResults();

  document
    .getElementById("audit-form")
    .addEventListener("submit", handleAuditSubmit);
  document
    .getElementById("reset-audit-button")
    .addEventListener("click", handleResetAudit);
  document
    .getElementById("load-more-button")
    .addEventListener("click", loadMoreResults);
});

async function handleAuditSubmit(event) {
  event.preventDefault();
  sessionStorage.removeItem("auditCache");

  fullResultsList = [];
  displayedItemsCount = 0;
  hasRenderedDocsTitle = false;
  hasRenderedDriveTitle = false;
  document.getElementById("load-more-button").classList.add("hidden");

  const wrapper = document.getElementById("action-buttons-wrapper");
  wrapper.classList.remove("justify-between");
  wrapper.classList.add("justify-center");

  const domainInput = document.getElementById("domain-input");
  const limitInput = document.getElementById("limit-input");
  const loadingSpinner = document.getElementById("loading-spinner");
  const loadingDomain = document.getElementById("loading-domain");
  const resultsContainer = document.getElementById("results-container");
  const errorMessage = document.getElementById("error-message");

  document.getElementById("col-left").innerHTML = "";
  document.getElementById("col-right").innerHTML = "";
  document.getElementById("no-results-placeholder").classList.add("hidden");

  const txtBtn = document.getElementById("download-txt");
  const csvBtn = document.getElementById("download-csv");
  const logBtn = document.getElementById("download-log");

  const domain = domainInput.value; // 1. (Frontend) Inisialisasi Domain Target
  const limit = limitInput.value;

  if (!domain) return;

  loadingDomain.textContent = domain;
  loadingSpinner.classList.remove("hidden");
  resultsContainer.classList.add("hidden");
  errorMessage.classList.add("hidden");

  txtBtn.disabled = true;
  csvBtn.disabled = true;
  if (logBtn) logBtn.disabled = true;

  document.title = `⏳ Menganalisis ${domain}...`;
  startProgressSimulation();

  try {
    const response = await fetch("/api/run-audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ domain: domain, limit: parseInt(limit) }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(
        data.error || `Server merespon dengan status: ${response.status}`
      );
    }

    sessionStorage.setItem("auditCache", JSON.stringify(data));
    fullResultsList = data.hasil;
    loadMoreResults();

    const domainName = data.domain || domain;
    const timestamp = new Date().toISOString().slice(0, 10);

    txtBtn.onclick = () =>
      downloadStringAsFile(
        data.txt_content,
        `hasil_${domainName}_${timestamp}.txt`,
        "text/plain"
      );
    csvBtn.onclick = () =>
      downloadStringAsFile(
        data.csv_content,
        `hasil_${domainName}_${timestamp}.csv`,
        "text/csv"
      );

    txtBtn.disabled = false;
    csvBtn.disabled = false;

    if (data.log_content && logBtn) {
      logBtn.onclick = () =>
        downloadStringAsFile(
          data.log_content,
          `DusterLog_${domainName}_${timestamp}.txt`,
          "text/plain"
        );
      logBtn.disabled = false;
    }
  } catch (error) {
    console.error("Error menjalankan audit:", error);
    errorMessage.textContent = `Error: ${error.message}`;
    errorMessage.classList.remove("hidden");
  } finally {
    stopProgressSimulation();
    setTimeout(() => {
      loadingSpinner.classList.add("hidden");
      resultsContainer.classList.remove("hidden");
      document.title = originalTitle;
    }, 500);
  }
}

function loadMoreResults() {
  const loadMoreButton = document.getElementById("load-more-button");
  const wrapper = document.getElementById("action-buttons-wrapper");
  const chunkToRender = fullResultsList.slice(
    displayedItemsCount,
    displayedItemsCount + resultsPerPage
  );

  if (chunkToRender.length === 0 && fullResultsList.length > 0) {
    loadMoreButton.classList.add("hidden");
    wrapper.classList.remove("justify-between");
    wrapper.classList.add("justify-center");
    return;
  }

  displayResultsChunk(chunkToRender);
  displayedItemsCount += chunkToRender.length;

  const remaining = fullResultsList.length - displayedItemsCount;
  if (remaining > 0) {
    loadMoreButton.textContent = `Load More... (${remaining})`;
    loadMoreButton.classList.remove("hidden");
    wrapper.classList.remove("justify-center");
    wrapper.classList.add("justify-between");
  } else {
    loadMoreButton.classList.add("hidden");
    wrapper.classList.remove("justify-between");
    wrapper.classList.add("justify-center");
  }
}

function displayResultsChunk(hasilChunk) {
  const colLeft = document.getElementById("col-left");
  const colRight = document.getElementById("col-right");
  const noResults = document.getElementById("no-results-placeholder");

  if (fullResultsList.length === 0) {
    noResults.classList.remove("hidden");
    return;
  }

  hasilChunk.forEach((item, index) => {
    let targetContainer;
    let categoryTitle = "";
    const catLower = item.category.toLowerCase();

    // Docs Exposure -> Kiri, Drive Exposure -> Kanan
    if (catLower.includes("docs")) {
      targetContainer = colLeft;
      if (!hasRenderedDocsTitle) {
        categoryTitle = `<h3 class="text-2xl font-bold text-cyan-400 mb-4 border-b border-slate-600 pb-2">--- Docs Exposure ---</h3>`;
        hasRenderedDocsTitle = true;
      }
    } else {
      targetContainer = colRight;
      if (!hasRenderedDriveTitle) {
        categoryTitle = `<h3 class="text-2xl font-bold text-cyan-400 mb-4 border-b border-slate-600 pb-2">--- Drive Exposure ---</h3>`;
        hasRenderedDriveTitle = true;
      }
    }

    if (categoryTitle) {
      targetContainer.insertAdjacentHTML("beforeend", categoryTitle);
    }

    let linksHtml = "";
    if (item.google_links && item.google_links.length > 0) {
      const linkItemsHtml = item.google_links
        .map(([link, status, flags]) => {
          const flagsHtml = flags
            .map(
              (flag) =>
                `<li class="text-sm text-yellow-400/90 ml-4">⚠️ ${flag}</li>`
            )
            .join("");
          const statusClass = status.includes("Publik")
            ? "text-red-400"
            : "text-green-400";
          return `
                    <li class="mt-3">
                        <p class="text-sm text-cyan-400 break-all">
                            - <a href="${link}" target="_blank" rel="noopener noreferrer" class="hover:underline">${link}</a>
                            <span class="ml-2 font-medium ${statusClass}">[${status}]</span>
                        </p>
                        <ul class="list-none mt-1">${flagsHtml}</ul>
                    </li>
                `;
        })
        .join("");
      linksHtml = `
                <p class="text-slate-300 mt-3 mb-2 font-medium">-> Google Links ditemukan:</p>
                <ul class="list-none pl-4">${linkItemsHtml}</ul>
            `;
    }

    const itemHtml = `
        <div class="feature-card bg-slate-700 p-4 rounded-lg border border-slate-600 mb-4">
            <h4 class="text-lg font-semibold text-white">
                ${displayedItemsCount + index + 1}. ${item.title}
            </h4>
            <p class="text-xs text-slate-400 mt-1 mb-2 break-all">
                <a href="${
                  item.url
                }" target="_blank" rel="noopener noreferrer" class="hover:underline">${
      item.url
    }</a>
            </p>
            ${linksHtml}
        </div>
        `;

    targetContainer.insertAdjacentHTML("beforeend", itemHtml);
  });
}

function handleResetAudit(event) {
  if (event) event.preventDefault();
  console.log("Menghapus cache dan mereset UI...");
  sessionStorage.removeItem("auditCache");

  document.getElementById("results-container").classList.add("hidden");
  document.getElementById("audit-form").reset();
  document
    .getElementById("advanced-search-section")
    .scrollIntoView({ behavior: "smooth" });

  fullResultsList = [];
  displayedItemsCount = 0;
  hasRenderedDocsTitle = false;
  hasRenderedDriveTitle = false;

  document.getElementById("col-left").innerHTML = "";
  document.getElementById("col-right").innerHTML = "";
  document.getElementById("no-results-placeholder").classList.add("hidden");
  document.getElementById("load-more-button").classList.add("hidden");

  const wrapper = document.getElementById("action-buttons-wrapper");
  wrapper.classList.remove("justify-between");
  wrapper.classList.add("justify-center");
}
