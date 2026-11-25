// ==========================================
// СТРАНИЦА: План по машинам
// ==========================================

document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('plan-result')) {
        loadLatestPlan();
    }
});

/**
 * Рендерит план в HTML. Возвращает строку.
 * Используется и в calculatePlan, и в loadLatestPlan.
 */
function buildPlanHtml(plan) {
    if (!plan || plan.length === 0) {
        return '<p>Нет рассчитанных маршрутов. Нажмите "Рассчитать".</p>';
    }

    let html = '<h3>План по автомобилям</h3>';
    plan.forEach(vehicle => {
        html += `<div style="margin-bottom: 20px; border: 1px solid #ccc; padding: 10px;">
            <h4>${escapeHtml(vehicle.vehicle_name)} [${escapeHtml(vehicle.license_plate)}]</h4>
            <table style="width:100%; margin-bottom: 10px;">
                <tr><th>Откуда</th><th>Куда</th><th>Расстояние</th></tr>`;
        (vehicle.route_details || []).forEach(seg => {
            html += `<tr>
                <td>${escapeHtml(seg.from)}</td>
                <td>${escapeHtml(seg.to)}</td>
                <td>${seg.distance} км</td>
            </tr>`;
        });
        html += `</table><strong>Общий пробег: ${vehicle.total_km} км</strong></div>`;
    });
    return html;
}

async function loadLatestPlan() {
    const planDiv = document.getElementById('plan-result');
    if (!planDiv) return;

    try {
        const response = await fetch('/api/plan/latest');
        const data = await response.json();
        if (data.status === 'success') {
            planDiv.innerHTML = buildPlanHtml(data.plan);
        }
    } catch (e) {
        console.error('Ошибка загрузки последнего плана:', e);
    }
}

async function calculatePlan() {
    const planDiv = document.getElementById('plan-result');
    const unassignedDiv = document.getElementById('unassigned-result');
    if (!planDiv || !unassignedDiv) return;

    planDiv.innerHTML = 'Расчет маршрутов...';
    unassignedDiv.innerHTML = '';

    try {
        const { ok, data } = await api('/api/plan', { method: 'POST' });

        if (!ok) {
            planDiv.innerHTML = `<div class="error">Ошибка: ${escapeHtml(data.message || 'неизвестно')}</div>`;
            return;
        }

        planDiv.innerHTML = buildPlanHtml(data.plan);

        if (data.unassigned && data.unassigned.length > 0) {
            let html = `<div style="background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; padding: 15px; border-radius: 5px;">
                <h4>Не удалось распределить заказы:</h4><ul>`;
            data.unassigned.forEach(item => {
                html += `<li><strong>Заказ #${item.order_id}:</strong> ${escapeHtml(item.reason)}</li>`;
            });
            html += '</ul></div>';
            unassignedDiv.innerHTML = html;
        }
    } catch (e) {
        planDiv.innerHTML = `<div class="error">Ошибка сети: ${escapeHtml(e.message)}</div>`;
    }
}