const API_URL = "http://127.0.0.1:8000/new-product-agent";

const imageInput = document.getElementById("imageInput");
const fabricInput = document.getElementById("fabricInput");
const analyzeButton = document.getElementById("analyzeButton");
const statusText = document.getElementById("statusText");
const previewImage = document.getElementById("previewImage");

const productType = document.getElementById("productType");
const evidenceBadge = document.getElementById("evidenceBadge");
const summaryCards = document.getElementById("summaryCards");
const adviceGrid = document.getElementById("adviceGrid");
const attributesGrid = document.getElementById("attributesGrid");
const similarProductsTable = document.getElementById("similarProductsTable");

const chartsSection = document.getElementById("chartsSection");
const researchSection = document.getElementById("researchSection");
const similarSection = document.getElementById("similarSection");
const researchAnswer = document.getElementById("researchAnswer");
const researchResults = document.getElementById("researchResults");

const chartInstances = {};

imageInput.addEventListener("change", () => {
    const file = imageInput.files[0];
    if (!file) return;

    previewImage.src = URL.createObjectURL(file);
    previewImage.classList.remove("hidden");
});

analyzeButton.addEventListener("click", async () => {
    const file = imageInput.files[0];

    if (!file) {
        statusText.textContent = "Upload an image first.";
        return;
    }

    const formData = new FormData();
    formData.append("image", file);
    formData.append("fabric", fabricInput.value);

    setLoading(true);

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Analysis failed.");
        }

        renderResult(data);
        statusText.textContent = "Analysis complete.";
    } catch (error) {
        statusText.textContent = error.message;
    } finally {
        setLoading(false);
    }
});

function setLoading(isLoading) {
    analyzeButton.disabled = isLoading;
    analyzeButton.textContent = isLoading ? "Analyzing..." : "Analyze Product";
    statusText.textContent = isLoading
        ? "Running image model, database search, Tavily research, and agent advice..."
        : "";
}

function formatMoney(value) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
        return "Rs. 0";
    }

    return `Rs. ${Number(value).toLocaleString("en-IN")}`;
}

function renderResult(data) {
    const advice = data.advice || {};
    const behavior = data.past_behavior || {};
    const attributes = data.attributes || {};
    const marketResearch = data.market_research || {};

    productType.textContent =
        advice.product_type || attributes.sub_category || "Product analysis";

    if (data.evidence_type === "internal_past_behavior_with_web_research") {
        evidenceBadge.textContent = "Internal + Web Market Research";
    } else if (data.evidence_type === "internal_past_behavior") {
        evidenceBadge.textContent = "Internal Sales History";
    } else {
        evidenceBadge.textContent = "Web Market Research";
    }

    renderSummaryCards(data);
    renderAdvice(advice, behavior);
    renderAttributes(attributes);
    renderSimilarProducts(data.similar_products || []);

    const hasInternalCharts =
        (
            data.evidence_type === "internal_past_behavior" ||
            data.evidence_type === "internal_past_behavior_with_web_research"
        ) &&
        behavior.charts;

    if (hasInternalCharts) {
        chartsSection.classList.remove("hidden");
        renderCharts(behavior.charts);
    } else {
        chartsSection.classList.add("hidden");
        destroyCharts();
    }

    if (marketResearch && Object.keys(marketResearch).length > 0) {
        researchSection.classList.remove("hidden");
        renderResearch(marketResearch);
    } else {
        researchSection.classList.add("hidden");
    }
}

function renderSummaryCards(data) {
    const behavior = data.past_behavior || {};
    const advice = data.advice || {};

    const bestMonth = behavior.best_sales_month?.month || "N/A";

    const cards = [
        ["Launch", advice.launch_decision || "Unknown"],
        ["Recommended Price", formatMoney(advice.recommended_price)],
        ["Risk", advice.risk_level || "Unknown"],
        ["Demand Trend", behavior.demand_trend || "Research mode"],
        ["Units Sold", behavior.total_units_sold ?? "N/A"],
        ["Revenue", behavior.total_revenue ? formatMoney(behavior.total_revenue) : "N/A"],
        ["Best Month", bestMonth],
        ["Stock", behavior.stock_status || "N/A"],
    ];

    summaryCards.innerHTML = cards.map(([label, value]) => `
        <div class="metric-card">
            <span>${label}</span>
            <strong>${value}</strong>
        </div>
    `).join("");
}

function renderAdvice(advice, behavior = {}) {
    const bestMonth = behavior.best_sales_month?.month || advice.best_time_or_season || "N/A";

    const items = [
        ["Target Audience", advice.target_audience],
        ["Best Time or Season", bestMonth],
        ["Marketing Angle", advice.marketing_angle],
        ["Behavior Summary", advice.past_or_market_behavior_summary],
        ["Market Research Summary", advice.market_research_summary],
        ["Reasoning", advice.reasoning],
    ];

    adviceGrid.innerHTML = items.map(([label, value]) => `
        <div class="advice-card">
            <span>${label}</span>
            <p>${value || "No detail available."}</p>
        </div>
    `).join("");
}

function renderAttributes(attributes) {
    attributesGrid.innerHTML = Object.entries(attributes)
        .filter(([, value]) => value !== null && value !== undefined)
        .map(([key, value]) => {
            const text = Array.isArray(value) ? value.join(", ") : value;
            return `<span class="pill">${key}: ${text}</span>`;
        })
        .join("");
}

function renderSimilarProducts(products) {
    if (!products.length) {
        similarSection.classList.add("hidden");
        similarProductsTable.innerHTML = "";
        return;
    }

    similarSection.classList.remove("hidden");

    similarProductsTable.innerHTML = products.map((product) => `
        <tr>
            <td>${product.name}</td>
            <td>${product.match_score}</td>
            <td>${formatMoney(product.price)}</td>
            <td>${product.stock_quantity}</td>
        </tr>
    `).join("");
}

function renderResearch(research) {
    researchSection.classList.remove("hidden");

    researchAnswer.textContent =
        research.answer ||
        research.summary ||
        "No market research summary available.";

    const results = research.results || [];

    researchResults.innerHTML = results.length
        ? results.map((item) => `
            <article class="research-item">
                <a href="${item.url}" target="_blank" rel="noreferrer">
                    ${item.title || "Research source"}
                </a>
                <p>${item.snippet || ""}</p>
            </article>
        `).join("")
        : `<p class="muted">No web results returned. Check your Tavily key or try a clearer image/product.</p>`;
}

function renderCharts(charts) {
    destroyCharts();

    chartInstances.monthlySales = makeLineChart(
        "monthlySalesChart",
        "Monthly Units Sold",
        charts.monthly_sales || [],
        "month",
        "units_sold"
    );

    chartInstances.monthlyRevenue = makeLineChart(
        "monthlyRevenueChart",
        "Monthly Revenue",
        charts.monthly_revenue || [],
        "month",
        "revenue"
    );

    chartInstances.topSales = makeBarChart(
        "topSalesChart",
        "Top Products by Sales",
        charts.top_products_by_sales || [],
        "name",
        "units_sold"
    );

    chartInstances.topViews = makeBarChart(
        "topViewsChart",
        "Top Products by Views",
        charts.top_products_by_views || [],
        "name",
        "views"
    );

    chartInstances.pricePerformance = makeBarChart(
        "pricePerformanceChart",
        "Price Performance",
        charts.price_performance || [],
        "selling_price",
        "units_sold"
    );
}

function destroyCharts() {
    Object.values(chartInstances).forEach((chart) => chart.destroy());
    Object.keys(chartInstances).forEach((key) => delete chartInstances[key]);
}

function makeLineChart(canvasId, label, rows, xKey, yKey) {
    return new Chart(document.getElementById(canvasId), {
        type: "line",
        data: {
            labels: rows.map((row) => row[xKey]),
            datasets: [{
                label,
                data: rows.map((row) => row[yKey]),
                borderColor: "#0f766e",
                backgroundColor: "rgba(15, 118, 110, 0.12)",
                fill: true,
                tension: 0.25,
            }],
        },
        options: baseChartOptions(),
    });
}

function makeBarChart(canvasId, label, rows, xKey, yKey) {
    return new Chart(document.getElementById(canvasId), {
        type: "bar",
        data: {
            labels: rows.map((row) => row[xKey]),
            datasets: [{
                label,
                data: rows.map((row) => row[yKey]),
                backgroundColor: "#0f766e",
            }],
        },
        options: baseChartOptions(),
    });
}

function baseChartOptions() {
    return {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                labels: {
                    boxWidth: 12,
                },
            },
        },
        scales: {
            x: {
                ticks: {
                    maxRotation: 45,
                    minRotation: 0,
                },
            },
            y: {
                beginAtZero: true,
            },
        },
    };
}