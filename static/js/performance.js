
document.addEventListener("DOMContentLoaded", async () => {
    const errorBox = document.getElementById("performance-error");
    const tableBody = document.getElementById("performance-table-body");

    try {
        const response = await fetch("/api/performance");

        if (!response.ok) {
            throw new Error("Unable to load model performance metrics.");
        }

        const metrics = await response.json();
        const models = metrics.models;

        const names = Object.keys(models);

        const results = names.map(name => ({
            name,
            r2: models[name].test.r2,
            mae: models[name].test.mae_lakhs,
            rmse: models[name].test.rmse_lakhs,
            cvR2: models[name].cv_r2_mean
        }));

        const bestModel = results.reduce((best, current) =>
            current.r2 > best.r2 ? current : best
        );

        document.getElementById("best-model").textContent = bestModel.name;
        document.getElementById("best-r2").textContent = bestModel.r2.toFixed(4);
        document.getElementById("best-mae").textContent =
            bestModel.mae.toFixed(2) + " lakhs";
        document.getElementById("best-rmse").textContent =
            bestModel.rmse.toFixed(2) + " lakhs";

        tableBody.innerHTML = results.map(model => `
            <tr>
                <td>${model.name}</td>
                <td>${model.r2.toFixed(4)}</td>
                <td>${model.mae.toFixed(2)}</td>
                <td>${model.rmse.toFixed(2)}</td>
            </tr>
        `).join("");

        const chartCanvas = document.getElementById("model-comparison-chart");

        new Chart(chartCanvas, {
            type: "bar",
            data: {
                labels: results.map(model => model.name),
                datasets: [{
                    label: "R² Score",
                    data: results.map(model => model.r2),
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 1
                    }
                }
            }
        });

    } catch (error) {
        errorBox.hidden = false;
        errorBox.textContent = error.message;
        tableBody.innerHTML = `
            <tr><td colspan="4">Unable to load model metrics.</td></tr>
        `;
    }
});
