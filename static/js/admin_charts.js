// admin_charts.js

document.addEventListener("DOMContentLoaded", () => {
  const userCtx = document.getElementById("userChart");
  const feedbackCtx = document.getElementById("feedbackChart");

  // 🟢 User Distribution (Doughnut)
  new Chart(userCtx, {
    type: "doughnut",
    data: {
      labels: ["Genuine Users", "Honeypot Accounts"],
      datasets: [
        {
          data: [dashboardData.genuine, dashboardData.honeypot],
          backgroundColor: ["#16a34a", "#dc2626"],
          borderColor: "#ffffff",
          borderWidth: 2,
        },
      ],
    },
    options: {
      plugins: {
        legend: { position: "bottom" },
      },
    },
  });

  // 🔵 Feedback Overview (Bar)
  new Chart(feedbackCtx, {
    type: "bar",
    data: {
      labels: ["Total Feedback", "Replied", "Not Replied"],
      datasets: [
        {
          label: "Feedback Count",
          data: [
            dashboardData.feedback.total,
            dashboardData.feedback.replied,
            dashboardData.feedback.notReplied,
          ],
          backgroundColor: ["#3b82f6", "#16a34a", "#dc2626"],
          borderRadius: 10,
        },
      ],
    },
    options: {
      scales: {
        y: { beginAtZero: true },
      },
      plugins: {
        legend: { display: false },
      },
    },
  });
});
