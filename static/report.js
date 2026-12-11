document.addEventListener('DOMContentLoaded', function() {
    loadReport();
});

async function loadReport() {
    try {
        const response = await fetch('/api/report');
        const data = await response.json();

        if (data.status === 'success') {
            // Заполняем карточки
            document.getElementById('stat-total').textContent = data.stats.total_orders;
            document.getElementById('stat-dist').textContent = data.stats.distributed;
            document.getElementById('stat-unassigned').textContent = data.stats.unassigned;
            document.getElementById('stat-km').textContent = data.stats.total_km + ' км';
            document.getElementById('stat-violations').textContent = data.stats.violations_count;

            // Заполняем таблицу нарушений
            const violationsDiv = document.getElementById('violations-table');
            if (data.violations && data.violations.length > 0) {
                let html = '<ul style="color: #721c24; margin: 0; padding-left: 20px;">';
                data.violations.forEach(v => {
                    html += `<li>${v}</li>`;
                });
                html += '</ul>';
                violationsDiv.innerHTML = html;
            } else {
                violationsDiv.innerHTML = '<p style="color: #27ae60;">Нарушений не обнаружено.</p>';
            }

            // Заполняем таблицу маршрутов
            const tbody = document.getElementById('routes-table-body');
            if (data.routes && data.routes.length > 0) {
                tbody.innerHTML = '';
                data.routes.forEach(r => {
                    tbody.innerHTML += `<tr>
                        <td style="padding: 12px; border-bottom: 1px solid #eee;">${r.vehicle_name}</td>
                        <td style="padding: 12px; border-bottom: 1px solid #eee;">${r.total_km} км</td>
                    </tr>`;
                });
            } else {
                tbody.innerHTML = '<tr><td colspan="2" style="padding: 12px; text-align: center; color: #999;">Нет данных о маршрутах.</td></tr>';
            }
        }
    } catch (e) {
        console.error('Ошибка загрузки отчета:', e);
    }
}