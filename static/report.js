// ==========================================
// СТРАНИЦА: Отчёт и нарушения
// ==========================================

document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('report-result')) {
        loadReport();
    }
});

async function loadReport() {
    const reportDiv = document.getElementById('report-result');
    if (!reportDiv) return;

    reportDiv.innerHTML = '<p>Функция отчёта будет добавлена позже.</p>';
}