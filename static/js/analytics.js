document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("analytics-filter-form");
    const resetButton = document.getElementById("reset-analytics");
    const errorMessage = document.getElementById("analytics-error");

    let locationChart = null;
    let bhkChart = null;
    let areaChart = null;

    async function loadAnalytics() {
        errorMessage.hidden = true;

        const params = new URLSearchParams();

        const filters = {
            location: document.getElementById("filter-location").value.trim(),
            area_type: document.getElementById("filter-area-type").value,
            min_price: document.getElementById("filter-min-price").value,
            max_price: document.getElementById("filter-max-price").value,
            min_bhk: document.getElementById("filter-min-bhk").value,
            max_bhk: document.getElementById("filter-max-bhk").value
        };

        Object.entries(filters).forEach(([key, value]) => {
            if (value !== "") {
                params.set(key, value);
            }
        });

        try {
            const response = await fetch(`/api/analytics?${params.toString()}`);
            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to load analytics.");
            }

            updateSummary(data.summary);
            updateCharts(data);

        } catch (error) {
            errorMessage.textContent = error.message;
            errorMessage.hidden = false;
        }
    }

    function updateSummary(summary) {
        document.getElementById("total-properties").textContent =
            summary.total_properties.toLocaleString("en-IN");

        document.getElementById("average-price").textContent =
            `₹${summary.average_price_lakhs.toFixed(2)} L`;

        document.getElementById("median-price").textContent =
            `₹${summary.median_price_lakhs.toFixed(2)} L`;

        document.getElementById("average-price-sqft").textContent =
            `₹${summary.average_price_per_sqft.toLocaleString("en-IN")}`;
    }

    function updateCharts(data) {
        if (locationChart) locationChart.destroy();
        if (bhkChart) bhkChart.destroy();
        if (areaChart) areaChart.destroy();

        locationChart = new Chart(
            document.getElementById("location-chart"),
            {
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
                    maintainAspectRatio: true,
                    plugins: {
                        legend: { display: false }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: "Price (Lakhs)"
                            }
                        }
                    }
                }
            }
        );

        bhkChart = new Chart(
            document.getElementById("bhk-chart"),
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
                    maintainAspectRatio: true,
                    scales: {
                        y: { beginAtZero: true }
                    }
                }
            }
        );

        areaChart = new Chart(
            document.getElementById("area-chart"),
            {
                type: "doughnut",
                data: {
                    labels: data.area_comparison.map(item => item.area_type),
                    datasets: [{
                        data: data.area_comparison.map(item => item.average_price_lakhs),
                        backgroundColor: [
                            "#14b8a6",
                            "#2563eb",
                            "#f59e0b",
                            "#8b5cf6"
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true
                }
            }
        );
    }

    form.addEventListener("submit", event => {
        event.preventDefault();
        loadAnalytics();
    });

    resetButton.addEventListener("click", () => {
        setTimeout(loadAnalytics, 0);
    });

    loadAnalytics();
});