// ==========================================
// СТРАНИЦА: Заказы и транспорт (index.html)
// ==========================================

document.addEventListener('DOMContentLoaded', function () {
    // Ничего не грузим автоматически — всё по кнопкам
});

// ---------- Проверка данных ----------
async function checkData() {
    const resultDiv = document.getElementById('result');
    if (!resultDiv) return;

    showMessage(resultDiv, 'Проверка...', 'info');

    try {
        const { ok, data } = await api('/api/validate', { method: 'POST' });
        if (!ok) {
            showMessage(resultDiv,
                '<strong>Обнаружены ошибки:</strong><br>' + (data.errors || []).join('<br>'),
                'error');
        } else {
            showMessage(resultDiv, '<strong>Успех!</strong> ' + data.message, 'success');
        }
    } catch (e) {
        showMessage(resultDiv, 'Ошибка сети: ' + e.message, 'error');
    }
}

// ---------- История запросов ----------
async function showHistory() {
    const historyDiv = document.getElementById('history-result');
    if (!historyDiv) return;

    historyDiv.innerHTML = 'Загрузка истории...';

    try {
        const response = await fetch('/api/history');
        const data = await response.json();

        if (!data.length) {
            historyDiv.innerHTML = '<p>История пуста.</p>';
            return;
        }

        let html = '<h3>История запросов (последние 10)</h3>';
        html += '<table style="width:100%; background:#fff; border-collapse: collapse;">';
        html += '<tr><th>ID</th><th>Действие</th><th>Время</th><th>Данные (JSON)</th></tr>';

        data.slice(0, 10).forEach(log => {
            const payloadText = log.payload.length > 50
                ? escapeHtml(log.payload.substring(0, 50)) + '...'
                : escapeHtml(log.payload);
            html += `<tr>
                <td>${log.id}</td>
                <td>${escapeHtml(log.action_type)}</td>
                <td>${escapeHtml(log.timestamp)}</td>
                <td><code style="font-size:12px; color:#666;">${payloadText}</code></td>
            </tr>`;
        });
        html += '</table>';
        historyDiv.innerHTML = html;
    } catch (e) {
        historyDiv.innerHTML = `<p class="error">Ошибка загрузки истории: ${escapeHtml(e.message)}</p>`;
    }
}

// ---------- Добавление заказа ----------
async function submitOrder() {
    const pickup = document.getElementById('o-pickup').value.trim();
    const delivery = document.getElementById('o-delivery').value.trim();
    const startTime = document.getElementById('o-time-start').value;
    const endTime = document.getElementById('o-time-end').value;
    const weight = parseInt(document.getElementById('o-weight').value, 10);

    if (!pickup || !delivery) {
        alert('Ошибка: Заполните пункты загрузки и доставки!');
        return;
    }
    if (!startTime || !endTime) {
        alert('Ошибка: Укажите временное окно доставки!');
        return;
    }
    if (startTime >= endTime) {
        alert('Ошибка: Время окончания должно быть позже начала!');
        return;
    }
    if (isNaN(weight) || weight <= 0) {
        alert('Ошибка: Вес должен быть положительным числом!');
        return;
    }

    try {
        const { ok, data } = await api('/api/orders', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                pickup, delivery,
                time: `${startTime}-${endTime}`,
                weight
            })
        });

        if (ok) {
            window.location.reload();
        } else {
            alert('Ошибка сервера: ' + (data.message || 'неизвестно'));
        }
    } catch (e) {
        alert('Ошибка при отправке данных: ' + e.message);
    }
}

// ---------- Удаление заказа ----------
async function deleteOrder(id) {
    if (!confirm('Удалить этот заказ?')) return;
    try {
        const { ok, data } = await api(`/api/orders/${id}`, { method: 'DELETE' });
        if (ok) window.location.reload();
        else alert('Ошибка: ' + (data.message || 'неизвестно'));
    } catch (e) {
        alert('Ошибка: ' + e.message);
    }
}

// ---------- Добавление машины ----------
async function submitVehicle() {
    const name = document.getElementById('v-name').value.trim();
    const plate = document.getElementById('v-plate').value.trim();
    const capacity = parseInt(document.getElementById('v-capacity').value, 10);

    if (!name) { alert('Ошибка: Введите название автомобиля!'); return; }
    if (!plate) { alert('Ошибка: Введите госномер!'); return; }
    if (isNaN(capacity) || capacity <= 0) {
        alert('Ошибка: Грузоподъёмность должна быть положительным числом!');
        return;
    }

    try {
        const { ok, data } = await api('/api/vehicles', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, license_plate: plate, capacity })
        });
        if (ok) window.location.reload();
        else alert('Ошибка сервера: ' + (data.message || 'неизвестно'));
    } catch (e) {
        alert('Ошибка при отправке: ' + e.message);
    }
}

// ---------- Удаление машины (в старом коде не было!) ----------
async function deleteVehicle(id) {
    if (!confirm('Удалить этот автомобиль?')) return;
    try {
        const { ok, data } = await api(`/api/vehicles/${id}`, { method: 'DELETE' });
        if (ok) window.location.reload();
        else alert('Ошибка: ' + (data.message || 'неизвестно'));
    } catch (e) {
        alert('Ошибка: ' + e.message);
    }
}