
document.addEventListener("DOMContentLoaded", () => {
    const locationCanvas = document.getElementById("overview-location-chart");
    if (!locationCanvas) return;

    const historyBody = document.getElementById("overview-history-body");
    const historyEmpty = document.getElementById("overview-history-empty");
    const errorMessage = document.getElementById("overview-error");

    let locationChart = null;
    let bhkChart = null;
    let areaChart = null;

    const money = (value) =>
        Number(value || 0).toLocaleString("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 0
        });

    async function loadMarketInsights() {
        try {
            const response = await fetch("/api/analytics");
            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to load market insights.");
            }

            updateSummary(data.summary);
            updateCharts(data);
        } catch (error) {
            errorMessage.textContent = error.message;
            errorMessage.hidden = false;
        }
    }

    function updateSummary(summary) {
        document.getElementById("overview-total-properties").textContent =
            Number(summary.total_properties).toLocaleString("en-IN");

        document.getElementById("overview-average-sqft").textContent =
            money(summary.average_price_per_sqft);

        document.getElementById("overview-median-price").textContent =
            money(summary.median_price_lakhs * 100000);
    }

    function updateCharts(data) {
        if (locationChart) locationChart.destroy();
        if (bhkChart) bhkChart.destroy();
        if (areaChart) areaChart.destroy();

        locationChart = new Chart(locationCanvas, {
            type: "bar",
            data: {
                labels: data.locations.map(item => item.location),
                datasets: [{
                    label: "Average Price (Lakhs)",
                    data: data.locations.map(item => item.average_price_lakhs),
                    backgroundColor: "#14b8a6",
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: { display: true, text: "Price (Lakhs)" }
                    }
                }
            }
        });

        bhkChart = new Chart(
            document.getElementById("overview-bhk-chart"),
            {
                type: "line",
                data: {
                    labels: data.bhk_comparison.map(item => `${item.bhk} BHK`),
                    datasets: [{
                        label: "Average Price (Lakhs)",
                        data: data.bhk_comparison.map(item => item.average_price_lakhs),
                        borderColor: "#2563eb",
                        backgroundColor: "rgba(37, 99, 235, 0.12)",
                        fill: true,
                        tension: 0.3
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: { y: { beginAtZero: true } }
                }
            }
        );

        areaChart = new Chart(
            document.getElementById("overview-area-chart"),
            {
                type: "doughnut",
                data: {
                    labels: data.area_comparison.map(item => item.area_type),
                    datasets: [{
                        data: data.area_comparison.map(item => item.average_price_lakhs),
                        backgroundColor: ["#14b8a6", "#2563eb", "#f59e0b", "#8b5cf6"]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false
                }
            }
        );
    }

    function loadRecentPredictions() {
        try {
            const history = JSON.parse(
                localStorage.getItem("estatiqPredictionHistory") || "[]"
            );

            if (!Array.isArray(history) || history.length === 0) {
                historyEmpty.style.display = "block";
                return;
            }

            historyBody.innerHTML = "";

            history.slice(0, 5).forEach(item => {
                const row = document.createElement("tr");

                const values = [
                    item.date || "—",
                    item.location || "—",
                    item.bhk ? `${item.bhk} BHK` : "—",
                    money(item.prediction_rupees)
                ];

                values.forEach(value => {
                    const cell = document.createElement("td");
                    cell.style.padding = "12px";
                    cell.style.borderTop = "1px solid var(--border, #ddd)";
                    cell.textContent = value;
                    row.appendChild(cell);
                });

                historyBody.appendChild(row);
            });

            historyEmpty.style.display = "none";
        } catch (error) {
            historyEmpty.textContent =
                "Unable to retrieve recent prediction records.";
            historyEmpty.style.display = "block";
        }
    }

    loadMarketInsights();
    loadRecentPredictions();
});
