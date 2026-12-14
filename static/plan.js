// ==========================================
// СТРАНИЦА: План по машинам
// ==========================================

function escapeHtml(text) {
    if (!text) return '';
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

/**
 * Рендерит план в HTML. Возвращает строку.
 */
function buildPlanHtml(plan) {
    if (!plan || plan.length === 0) {
        return '<p>Нет рассчитанных маршрутов. Нажмите "Рассчитать".</p>';
    }

    let html = '<h3>План по автомобилям</h3>';
    plan.forEach(vehicle => {
        html += `<div style="margin-bottom: 20px; border: 1px solid #e1e4e8; padding: 15px; border-radius: 8px; background: #ffffff; box-shadow: 0 2px 5px rgba(0,0,0,0.02);">
                    <h4 style="margin-top: 0; color: #2c3e50; border-bottom: 1px solid #eee; padding-bottom: 10px; font-size: 16px;">
                        ${escapeHtml(vehicle.vehicle_name)} 
                        <span style="color: #7f8c8d; font-weight: normal; font-size: 14px;">[${escapeHtml(vehicle.license_plate)}]</span>
                    </h4>`;

        // Таблица маршрута
        html += `<table style="width:100%; margin-bottom: 10px; border-collapse: collapse;">
                    <tr style="background: #f8f9fa;">
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Откуда</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Куда</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Расстояние</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Груз на борту</th>
                        <th style="padding: 8px; text-align: left; border-bottom: 2px solid #ddd;">Загрузка / Выгрузка</th>
                    </tr>`;
        
        vehicle.route_details.forEach(seg => {
            let weightStyle = seg.weight > 0 ? 'color: #27ae60; font-weight: bold;' : 'color: #999;';
            let weightText = seg.weight > 0 ? `${seg.weight} кг` : '—';
            
            let loadText = seg.load_amount > 0 ? `<span style="color: green;">+${seg.load_amount} кг</span>` : '';
            let unloadText = seg.unload_amount > 0 ? `<span style="color: red;">-${seg.unload_amount} кг</span>` : '';
            let actionText = (loadText || unloadText) ? `${loadText} ${unloadText}` : '—';

            html += `<tr>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(seg.from)}</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${escapeHtml(seg.to)}</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${seg.distance} км</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee; ${weightStyle}">${weightText}</td>
                        <td style="padding: 8px; border-bottom: 1px solid #eee;">${actionText}</td>
                    </tr>`;
        });
        
        html += `</table>`;

        // Итоги (ТЗ 8.3: сравнение алгоритмов)
        html += `<div style="display: flex; gap: 20px; flex-wrap: wrap; margin-top: 10px;">`;
        html += `<div style="font-weight: bold; color: #e67e22;">Общий пробег: ${vehicle.total_km} км</div>`;
        
        if (vehicle.total_km_greedy !== undefined && vehicle.total_km_improved !== undefined) {
            let saved = (vehicle.total_km_greedy - vehicle.total_km_improved).toFixed(1);
            html += `<div style="color: #8e44ad; font-size: 0.9em;">
                        (Жадный: ${vehicle.total_km_greedy} км → Улучшенный: ${vehicle.total_km_improved} км, экономия ${saved} км)
                     </div>`;
        }
        
        html += `<div style="font-weight: bold; color: #2980b9;">Время возвращения: ${vehicle.arrival_time || '—'}</div>`;
        html += `</div></div>`;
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

        planDiv.innerHTML = buildPlanHtml(data.plan);

        // Вывод нераспределенных
        if (data.unassigned && data.unassigned.length > 0) {
            let uHtml = `<div style="background: #f8d7da; color: #721c24; padding: 15px; border-radius: 5px; margin-top: 20px;">
                            <h4>Не удалось распределить:</h4><ul>`;
            data.unassigned.forEach(item => {
                uHtml += `<li><strong>Заказ #${item.order_id}:</strong> ${escapeHtml(item.reason)}</li>`;
            });
            uHtml += `</ul></div>`;
            unassignedDiv.innerHTML = uHtml;
        }

    } catch (e) {
        planDiv.innerHTML = `<div class="error">Ошибка сети: ${e.message}</div>`;
    }
}

async function resetPlan() {
    if (!confirm('Вы уверены, что хотите сбросить весь план? Все рассчитанные маршруты будут удалены.')) {
        return;
    }

    const planDiv = document.getElementById('plan-result');
    const unassignedDiv = document.getElementById('unassigned-result');
    
    if (planDiv) planDiv.innerHTML = 'Сброс...';
    if (unassignedDiv) unassignedDiv.innerHTML = '';

    try {
        const response = await fetch('/api/reset', { method: 'POST' });
        const data = await response.json();

        if (data.status === 'success') {
            if (planDiv) {
                planDiv.innerHTML = '<div style="color: #27ae60; font-weight: bold; padding: 10px; background: #d4edda; border-radius: 5px;">План успешно сброшен! Теперь заказы снова можно распределить заново.</div>';
            }
            setTimeout(() => { if (planDiv) planDiv.innerHTML = ''; }, 3000);
        } else {
            if (planDiv) planDiv.innerHTML = `<div class="error">Ошибка: ${data.message}</div>`;
        }
    } catch (e) {
        if (planDiv) planDiv.innerHTML = `<div class="error">Ошибка сети: ${e.message}</div>`;
    }
}
function downloadPDF() {
    const planDiv = document.getElementById('plan-result');
    const unassignedDiv = document.getElementById('unassigned-result');
    
    // Проверяем, есть ли что скачивать
    if (!planDiv || planDiv.innerHTML.includes('Нет рассчитанных') || planDiv.innerHTML === '') {
        alert('Сначала рассчитайте план!');
        return;
    }

    // Создаем временный контейнер, чтобы красиво оформить PDF
    const pdfContainer = document.createElement('div');
    pdfContainer.style.padding = '20px';
    pdfContainer.style.background = '#fff';
    
    // Добавляем заголовок
    pdfContainer.innerHTML = `
        <div style="text-align: center; margin-bottom: 20px;">
            <h2 style="margin: 0; color: #2c3e50;">План автомобильных перевозок</h2>
            <p style="margin: 5px 0; color: #7f8c8d;">Дата формирования: ${new Date().toLocaleString('ru-RU')}</p>
        </div>
    `;
    
    // Копируем сам план (без кнопок)
    pdfContainer.innerHTML += planDiv.innerHTML;
    
    // Если есть нераспределенные заказы, тоже добавляем
    if (unassignedDiv && unassignedDiv.innerHTML !== '') {
        pdfContainer.innerHTML += '<hr style="margin: 20px 0;">';
        pdfContainer.innerHTML += unassignedDiv.innerHTML;
    }

    // Настройки генерации PDF
    const opt = {
        margin:       10,
        filename:     'План_перевозок.pdf',
        image:        { type: 'jpeg', quality: 0.98 },
        html2canvas:  { scale: 2 }, // Высокое качество
        jsPDF:        { unit: 'mm', format: 'a4', orientation: 'portrait' } // А4, книжная
    };

    // Запускаем генерацию и скачивание
    html2pdf().set(opt).from(pdfContainer).save();
}

async function showSavedPlans() {
    const planDiv = document.getElementById('plan-result');
    planDiv.innerHTML = 'Загрузка истории...';

    try {
        const response = await fetch('/api/plan/saved');
        const data = await response.json();

        if (data.saved_plans.length === 0) {
            planDiv.innerHTML = '<p>Сохраненных планов пока нет.</p>';
            return;
        }

        let html = '<h3>История сохраненных планов</h3>';
        data.saved_plans.forEach((sp, index) => {
            html += `<div style="border: 1px solid #ccc; margin-bottom: 10px; padding: 10px;">
                        <strong>Сохранено: ${sp.date}</strong>
                        <button class="btn" style="padding: 2px 10px; margin-left: 10px;" onclick="loadSavedPlan(${index})">Показать</button>
                     </div>`;
        });
        planDiv.innerHTML = html;
        
        window.savedPlansData = data.saved_plans;

    } catch (e) {
        planDiv.innerHTML = `<div class="error">Ошибка: ${e.message}</div>`;
    }
}

function loadSavedPlan(index) {
    const plan = window.savedPlansData[index];
    if (plan) {
        document.getElementById('plan-result').innerHTML = plan.data;
    }
}