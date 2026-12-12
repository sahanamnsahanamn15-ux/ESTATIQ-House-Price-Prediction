document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("prediction-form");
  if (!form) return;

  const button = document.getElementById("predict-button");
  const errorBox = document.getElementById("prediction-error");
  const resultBox = document.getElementById("prediction-result");

  const money = (value) =>
    Number(value).toLocaleString("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0
    });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    errorBox.textContent = "";
    resultBox.style.display = "none";

    const data = {
      total_sqft: Number(form.total_sqft.value),
      bhk: Number(form.bhk.value),
      bath: Number(form.bath.value),
      balcony: Number(form.balcony.value),
      location: form.location.value,
      area_type: form.area_type.value,
      availability_status: form.availability_status.value
    };

    button.disabled = true;
    button.textContent = "Generating estimate...";

    try {
      const result = await Estatiq.api("/api/predict", {
        method: "POST",
        body: data
      });

      // Save prediction to browser history
      let history = [];

      try {
        history = JSON.parse(
          localStorage.getItem("estatiqPredictionHistory") || "[]"
        );

        if (!Array.isArray(history)) history = [];
      } catch {
        history = [];
      }

      history.unshift({
        date: new Date().toLocaleString("en-IN"),
        ...data,
        prediction_rupees: result.prediction_rupees,
        price_per_sqft: result.price_per_sqft,
        lower_bound_rupees: result.lower_bound_rupees,
        upper_bound_rupees: result.upper_bound_rupees,
        model_name: result.model_name
      });

      localStorage.setItem(
        "estatiqPredictionHistory",
        JSON.stringify(history)
      );

      // Display prediction results
      document.getElementById("result-price").textContent =
        money(result.prediction_rupees);

      document.getElementById("result-per-sqft").textContent =
        money(result.price_per_sqft);

      document.getElementById("result-model").textContent =
        result.model_name;

      document.getElementById("result-lower").textContent =
        money(result.lower_bound_rupees);

      document.getElementById("result-upper").textContent =
        money(result.upper_bound_rupees);

      resultBox.style.display = "block";
      resultBox.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });

    } catch (error) {
      errorBox.textContent = error.message;
    } finally {
      button.disabled = false;
      button.textContent = "Generate Price Estimate";
    }
  });
});