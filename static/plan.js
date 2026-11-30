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
        const response = await fetch('/api/plan', { method: 'POST' });
        const data = await response.json();

        if (data.status === 'error') {
            planDiv.innerHTML = `<div class="error">Ошибка: ${data.message}</div>`;
            return;
        }

        let html = '<h3>План по автомобилям</h3>';
        
        data.plan.forEach(vehicle => {
            html += `<div style="margin-bottom: 20px; border: 1px solid #ccc; padding: 15px; border-radius: 5px; background: #fff;">
                        <h4 style="margin-top: 0;">${vehicle.vehicle_name} [${vehicle.license_plate}]</h4>`;
            
            // Вывод взятых заказов
            if (vehicle.orders && vehicle.orders.length > 0) {
                html += `<div style="margin-bottom: 10px; background: #e8f8f5; padding: 10px; border-radius: 3px;">
                            <strong>Взятые заказы:</strong> `;
                vehicle.orders.forEach(o => {
                    html += `<span style="margin-right: 15px;">Заказ #${o.order_id} <strong>(${o.weight} кг)</strong> в ${o.delivery_point}</span>`;
                });
                html += `</div>`;
            }

            // Таблица маршрута
            html += `<table style="width:100%; margin-bottom: 10px; border-collapse: collapse;">
                        <tr style="background: #f8f9fa;">
                            <th style="padding: 8px; text-align: left;">Откуда</th>
                            <th style="padding: 8px; text-align: left;">Куда</th>
                            <th style="padding: 8px; text-align: left;">Расстояние</th>
                            <th style="padding: 8px; text-align: left;">Груз на борту</th>
                        </tr>`;
            
            vehicle.route_details.forEach(seg => {
                let weightText = seg.weight > 0 ? `${seg.weight} кг` : '—';
                let weightColor = seg.weight > 0 ? 'color: #27ae60; font-weight: bold;' : 'color: #999;';
                
                html += `<tr>
                            <td style="padding: 8px; border-bottom: 1px solid #eee;">${seg.from}</td>
                            <td style="padding: 8px; border-bottom: 1px solid #eee;">${seg.to}</td>
                            <td style="padding: 8px; border-bottom: 1px solid #eee;">${seg.distance} км</td>
                            <td style="padding: 8px; border-bottom: 1px solid #eee; ${weightColor}">${weightText}</td>
                         </tr>`;
            });
            
            html += `</table>
                     <div style="font-weight: bold; color: #e67e22;">Общий пробег: ${vehicle.total_km} км</div>
                     <div style="font-weight: bold; color: #2980b9; margin-top: 5px;">Время возвращения: ${vehicle.arrival_time || '—'}</div>
                     </div>`;
        });
        
        // Кнопка возврата (ДОБАВЛЕНА СЮДА, ПОСЛЕ ФОРМИРОВАНИЯ ПЛАНА)
        html += `<div style="text-align: center; margin-top: 20px;">
                    <button class="btn" onclick="window.location.href='/'">Вернуться к заказам (обновить время)</button>
                 </div>`;

        planDiv.innerHTML = html;

        // Вывод нераспределенных
        if (data.unassigned && data.unassigned.length > 0) {
            let uHtml = `<div style="background: #f8d7da; color: #721c24; padding: 15px; border-radius: 5px; margin-top: 20px;">
                            <h4>Не удалось распределить:</h4><ul>`;
            data.unassigned.forEach(item => {
                uHtml += `<li><strong>Заказ #${item.order_id}:</strong> ${item.reason}</li>`;
            });
            uHtml += `</ul></div>`;
            unassignedDiv.innerHTML = uHtml;
        }

    } catch (e) {
        planDiv.innerHTML = `<div class="error">Ошибка сети: ${e.message}</div>`;
    }
}

// --- Вспомогательная функция для отрисовки карточек машин ---
function buildPlanHtml(plan) {
    if (!plan || plan.length === 0) {
        return '<p>Нет загруженных машин для отображения плана.</p>';
    }

    let html = '<h3>План по автомобилям</h3>';

    plan.forEach(vehicle => {
        html += `<div style="margin-bottom: 20px; border: 1px solid #ccc; padding: 15px; border-radius: 5px; background: #fff;">
                    <h4 style="margin-top: 0; color: #2c3e50;">${escapeHtml(vehicle.vehicle_name)} [${escapeHtml(vehicle.license_plate)}]</h4>`;
        
        // --- ВЫВОД ВЗЯТЫХ ЗАКАЗОВ (Дробление) ---
        if (vehicle.orders && vehicle.orders.length > 0) {
            html += `<div style="margin-bottom: 10px; background: #e8f8f5; padding: 10px; border-radius: 3px; border-left: 4px solid #1abc9c;">
                        <strong>Взятые заказы:</strong> `;
            vehicle.orders.forEach(o => {
                html += `<span style="display:inline-block; margin-right: 15px;">
                            Заказ #${o.order_id} <strong>(${o.weight} кг)</strong> в ${escapeHtml(o.delivery_point)}
                         </span>`;
            });
            html += `</div>`;
        }

        // --- ВЫВОД МАРШРУТА ---
        html += `<table style="width:100%; margin-bottom: 10px; border-collapse: collapse;">
                    <tr style="background: #f8f9fa;">
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Откуда</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Куда</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Расстояние</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Груз на борту</th>
                    </tr>`;
        
        vehicle.route_details.forEach(seg => {
            let weightStyle = seg.weight > 0 ? 'color: #27ae60; font-weight: bold;' : 'color: #999;';
            let weightText = seg.weight > 0 ? `${seg.weight} кг` : '—';

            html += `<tr>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(seg.from)}</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(seg.to)}</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${seg.distance} км</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee; ${weightStyle}">${weightText}</td>
                     </tr>`;
        });
        
        // --- ВОТ ЗДЕСЬ МЫ ЗАКРЫВАЕМ БЛОК И ДОБАВЛЯЕМ ВРЕМЯ ---
        html += `</table>
                 <div style="font-weight: bold; color: #e67e22;">Общий пробег: ${vehicle.total_km} км</div>
                 <div style="font-weight: bold; color: #27ae60; margin-top: 5px;">Время возвращения: ${vehicle.arrival_time || '—'}</div>
                 </div>`;
    });

    return html;
}