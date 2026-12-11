/* Pastel Chart.js visualizations for CashFlow Dashboard, Analytics, and Admin */
window.CashFlowCharts = (function () {
    const PASTEL_PALETTE = [
        '#B59CEB', // Lavender deep
        '#62B58F', // Mint deep
        '#D97E8A', // Pink deep
        '#DF9464', // Peach deep
        '#6CA9D6', // Sky deep
        '#DFD5F5', // Lavender soft
        '#DDF2E7', // Mint soft
    ];

    const BASE_FONT = {
        family: "'Plus Jakarta Sans', sans-serif",
        size: 12,
    };

    function renderDashboardCharts(data) {
        const monthlyCtx = document.getElementById('dashboardMonthlyChart');
        if (monthlyCtx) {
            new Chart(monthlyCtx, {
                type: 'bar',
                data: {
                    labels: data.monthly_labels.length ? data.monthly_labels : ['No Data'],
                    datasets: [
                        {
                            label: 'Income (₹)',
                            data: data.monthly_income.length ? data.monthly_income : [0],
                            backgroundColor: '#A7DFC3',
                            borderRadius: 8,
                        },
                        {
                            label: 'Expenses (₹)',
                            data: data.monthly_expense.length ? data.monthly_expense : [0],
                            backgroundColor: '#F3BCC2',
                            borderRadius: 8,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { labels: { font: BASE_FONT, color: '#443B50' } } },
                    scales: {
                        y: { beginAtZero: true, grid: { color: 'rgba(68,59,80,0.06)' } },
                        x: { grid: { display: false } },
                    },
                },
            });
        }

        const catCtx = document.getElementById('dashboardCategoryChart');
        if (catCtx) {
            new Chart(catCtx, {
                type: 'doughnut',
                data: {
                    labels: data.category_labels.length ? data.category_labels : ['No Data'],
                    datasets: [
                        {
                            data: data.category_values.length ? data.category_values : [1],
                            backgroundColor: PASTEL_PALETTE,
                            borderWidth: 2,
                            borderColor: '#FFFFFF',
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '62%',
                    plugins: { legend: { position: 'bottom', labels: { font: BASE_FONT, color: '#443B50' } } },
                },
            });
        }
    }

    function renderAnalyticsPageCharts(data) {
        const barEl = document.getElementById('analyticsBarChart');
        if (barEl) {
            new Chart(barEl, {
                type: 'bar',
                data: {
                    labels: data.monthly_labels,
                    datasets: [
                        { label: 'Income (₹)', data: data.monthly_income, backgroundColor: '#A7DFC3', borderRadius: 8 },
                        { label: 'Expense (₹)', data: data.monthly_expense, backgroundColor: '#F3BCC2', borderRadius: 8 },
                    ],
                },
                options: { responsive: true, maintainAspectRatio: false },
            });
        }

        const lineEl = document.getElementById('analyticsLineChart');
        if (lineEl) {
            new Chart(lineEl, {
                type: 'line',
                data: {
                    labels: data.monthly_labels,
                    datasets: [
                        {
                            label: 'Monthly Spending (₹)',
                            data: data.monthly_expense,
                            borderColor: '#B59CEB',
                            backgroundColor: 'rgba(223, 213, 245, 0.45)',
                            fill: true,
                            tension: 0.35,
                            pointRadius: 5,
                        },
                    ],
                },
                options: { responsive: true, maintainAspectRatio: false },
            });
        }

        const doughEl = document.getElementById('analyticsDoughnutChart');
        if (doughEl) {
            new Chart(doughEl, {
                type: 'doughnut',
                data: {
                    labels: data.category_labels,
                    datasets: [{ data: data.category_values, backgroundColor: PASTEL_PALETTE, borderColor: '#fff', borderWidth: 2 }],
                },
                options: { responsive: true, maintainAspectRatio: false, cutout: '58%' },
            });
        }

        const actEl = document.getElementById('analyticsActivityChart');
        if (actEl) {
            new Chart(actEl, {
                type: 'bar',
                data: {
                    labels: data.monthly_labels,
                    datasets: [
                        {
                            label: 'Transactions Count',
                            data: data.monthly_counts,
                            backgroundColor: '#AED8F2',
                            borderRadius: 8,
                        },
                    ],
                },
                options: { responsive: true, maintainAspectRatio: false },
            });
        }
    }

    function renderAdminChart(data) {
        const el = document.getElementById('adminSystemChart');
        if (!el) return;
        new Chart(el, {
            type: 'bar',
            data: {
                labels: data.monthly_labels,
                datasets: [
                    { label: 'System Inflows (₹)', data: data.monthly_income, backgroundColor: '#A7DFC3', borderRadius: 8 },
                    { label: 'System Outflows (₹)', data: data.monthly_expense, backgroundColor: '#F3BCC2', borderRadius: 8 },
                ],
            },
            options: { responsive: true, maintainAspectRatio: false },
        });
    }

    return { renderDashboardCharts, renderAnalyticsPageCharts, renderAdminChart };
})();
