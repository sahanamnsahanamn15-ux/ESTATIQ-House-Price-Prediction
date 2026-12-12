
document.addEventListener("DOMContentLoaded", async () => {
    const form = document.getElementById("compare-form");
    const button = document.getElementById("compare-button");
    const errorMessage = document.getElementById("compare-error");
    const results = document.getElementById("compare-results");

    let comparisonChart = null;

    const formatRupees = value =>
        new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 0
        }).format(value);

    // Load availability options from model metadata
    async function loadMetadata() {
        try {
            const response = await fetch("/api/meta");

            if (!response.ok) {
                throw new Error("Unable to load property options.");
            }

            const metadata = await response.json();

            ["a-availability", "b-availability"].forEach(id => {
                const select = document.getElementById(id);
                select.innerHTML = "";

                metadata.availability_options.forEach(option => {
                    const element = document.createElement("option");
                    element.value = option;
                    element.textContent = option;
                    select.appendChild(element);
                });
            });

        } catch (error) {
            errorMessage.textContent = error.message;
            errorMessage.hidden = false;
        }
    }

    function getProperty(prefix) {
        return {
            total_sqft: Number(document.getElementById(`${prefix}-sqft`).value),
            bhk: Number(document.getElementById(`${prefix}-bhk`).value),
            bath: Number(document.getElementById(`${prefix}-bath`).value),
            balcony: Number(document.getElementById(`${prefix}-balcony`).value),
            location: document.getElementById(`${prefix}-location`).value.trim(),
            area_type: document.getElementById(`${prefix}-area-type`).value,
            availability_status: document.getElementById(`${prefix}-availability`).value
        };
    }

    async function predictProperty(property) {
        const response = await fetch("/api/predict", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(property)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Property prediction failed.");
        }

        return data;
    }

    function displayResults(propertyA, propertyB) {
        document.getElementById("a-result-price").textContent =
            formatRupees(propertyA.prediction_rupees);

        document.getElementById("b-result-price").textContent =
            formatRupees(propertyB.prediction_rupees);

        document.getElementById("a-result-sqft").textContent =
            formatRupees(propertyA.price_per_sqft);

        document.getElementById("b-result-sqft").textContent =
            formatRupees(propertyB.price_per_sqft);

        const difference = Math.abs(
            propertyA.prediction_rupees - propertyB.prediction_rupees
        );

        document.getElementById("price-difference").textContent =
            formatRupees(difference);

        let winner;

        if (propertyA.prediction_rupees < propertyB.prediction_rupees) {
            winner = "Property A has the lower estimated price.";
        } else if (propertyB.prediction_rupees < propertyA.prediction_rupees) {
            winner = "Property B has the lower estimated price.";
        } else {
            winner = "Both properties have the same estimated price.";
        }

        document.getElementById("comparison-winner").textContent = winner;

        if (comparisonChart) {
            comparisonChart.destroy();
        }

        comparisonChart = new Chart(
            document.getElementById("compare-chart"),
            {
                type: "bar",
                data: {
                    labels: ["Property A", "Property B"],
                    datasets: [{
                        label: "Estimated Price (₹)",
                        data: [
                            propertyA.prediction_rupees,
                            propertyB.prediction_rupees
                        ],
                        backgroundColor: ["#14b8a6", "#2563eb"],
                        borderRadius: 8
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            display: false
                        },
                        tooltip: {
                            callbacks: {
                                label: context => formatRupees(context.raw)
                            }
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: value =>
                                    `₹${(value / 100000).toFixed(0)} L`
                            }
                        }
                    }
                }
            }
        );

        results.hidden = false;
        results.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

    form.addEventListener("submit", async event => {
        event.preventDefault();

        errorMessage.hidden = true;
        results.hidden = true;
        button.disabled = true;
        button.textContent = "Comparing...";

        try {
            const propertyA = getProperty("a");
            const propertyB = getProperty("b");

            const [predictionA, predictionB] = await Promise.all([
                predictProperty(propertyA),
                predictProperty(propertyB)
            ]);

            displayResults(predictionA, predictionB);

        } catch (error) {
            errorMessage.textContent = error.message;
            errorMessage.hidden = false;

        } finally {
            button.disabled = false;
            button.textContent = "Compare Properties";
        }
    });

    await loadMetadata();
});
