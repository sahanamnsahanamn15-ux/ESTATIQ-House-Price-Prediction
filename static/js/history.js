document.addEventListener("DOMContentLoaded", () => {
  const tableBody = document.getElementById("history-table-body");
  if (!tableBody) return;

  const searchInput = document.getElementById("history-search");
  const locationFilter = document.getElementById("history-filter");
  const countLabel = document.getElementById("history-count");
  const emptyMessage = document.getElementById("history-empty");
  const exportButton = document.getElementById("export-history");
  const clearButton = document.getElementById("clear-history");

  const STORAGE_KEY = "estatiqPredictionHistory";

  const money = (value) =>
    Number(value).toLocaleString("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0
    });

  const getHistory = () => {
    try {
      const history = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(history) ? history : [];
    } catch {
      return [];
    }
  };

  const escapeHTML = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    })[char]);

  const populateLocations = () => {
    const locations = [
      ...new Set(getHistory().map(item => item.location).filter(Boolean))
    ].sort();

    locationFilter.innerHTML =
      '<option value="">All locations</option>';

    locations.forEach(location => {
      const option = document.createElement("option");
      option.value = location;
      option.textContent = location;
      locationFilter.appendChild(option);
    });
  };

  const renderHistory = () => {
    const history = getHistory();
    const search = searchInput.value.trim().toLowerCase();
    const selectedLocation = locationFilter.value;

    const filtered = history.filter(item => {
      const matchesSearch =
        String(item.location || "").toLowerCase().includes(search) ||
        String(item.model_name || "").toLowerCase().includes(search);

      const matchesLocation =
        !selectedLocation || item.location === selectedLocation;

      return matchesSearch && matchesLocation;
    });

    tableBody.innerHTML = "";

    filtered.forEach(item => {
      const row = document.createElement("tr");

      const values = [
        item.date || "",
        item.location || "",
        `${item.total_sqft || 0} sq.ft.`,
        item.bhk || "",
        money(item.prediction_rupees),
        money(item.price_per_sqft),
        item.model_name || ""
      ];

      values.forEach(value => {
        const cell = document.createElement("td");
        cell.style.padding = "12px";
        cell.style.borderTop = "1px solid var(--border, #ddd)";
        cell.textContent = value;
        row.appendChild(cell);
      });

      tableBody.appendChild(row);
    });

    countLabel.textContent =
      `Showing ${filtered.length} of ${history.length} predictions`;

    emptyMessage.style.display =
      filtered.length === 0 ? "block" : "none";
  };

  searchInput.addEventListener("input", renderHistory);
  locationFilter.addEventListener("change", renderHistory);

  exportButton.addEventListener("click", () => {
    const history = getHistory();

    if (history.length === 0) {
      alert("There are no predictions to export.");
      return;
    }

    const columns = [
      "date",
      "location",
      "total_sqft",
      "bhk",
      "bath",
      "balcony",
      "area_type",
      "availability_status",
      "prediction_rupees",
      "price_per_sqft",
      "lower_bound_rupees",
      "upper_bound_rupees",
      "model_name"
    ];

    const csvCell = value =>
      `"${String(value ?? "").replace(/"/g, '""')}"`;

    const csv = [
      columns.join(","),
      ...history.map(item =>
        columns.map(column => csvCell(item[column])).join(",")
      )
    ].join("\r\n");

    const blob = new Blob(["\uFEFF" + csv], {
      type: "text/csv;charset=utf-8;"
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "estatiq_prediction_history.csv";
    link.click();

    URL.revokeObjectURL(url);
  });

  clearButton.addEventListener("click", () => {
    if (getHistory().length === 0) {
      alert("Prediction history is already empty.");
      return;
    }

    if (confirm("Are you sure you want to clear all prediction history?")) {
      localStorage.removeItem(STORAGE_KEY);
      populateLocations();
      renderHistory();
    }
  });

  populateLocations();
  renderHistory();
});