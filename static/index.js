// ==========================================
// СТРАНИЦА: Заказы и транспорт (index.html)
// ==========================================

document.addEventListener('DOMContentLoaded', function() {
    loadPointsForSelect();
});

async function loadPointsForSelect() {
    try {
        const response = await fetch('/api/coordinates');
        const data = await response.json();
        
        if (data.status === 'success') {
            const pickupSelect = document.getElementById('o-pickup');
            const deliverySelect = document.getElementById('o-delivery');
            
            // Очищаем (кроме склада для pickup)
            deliverySelect.innerHTML = '<option value="">Выберите точку...</option>';
            
            for (const pointName in data.points) {
                if (pointName !== 'склад') {
                    // Добавляем в "Откуда"
                    const opt1 = document.createElement('option');
                    opt1.value = pointName;
                    opt1.textContent = pointName;
                    pickupSelect.appendChild(opt1);
                    
                    // Добавляем в "Куда"
                    const opt2 = document.createElement('option');
                    opt2.value = pointName;
                    opt2.textContent = pointName;
                    deliverySelect.appendChild(opt2);
                }
            }
        }
    } catch (e) {
        console.error("Ошибка загрузки точек:", e);
    }
}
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
function submitOrder() {
    const pickup = document.getElementById('o-pickup').value;
    const delivery = document.getElementById('o-delivery').value;
    const weight = parseInt(document.getElementById('o-weight').value);

    if (!pickup || !delivery) {
        alert("Ошибка: Выберите точки загрузки и доставки!");
        return;
    }
    if (isNaN(weight) || weight <= 0) {
        alert("Ошибка: Вес должен быть положительным числом!");
        return;
    }
    
    const startTime = document.getElementById('o-time-start').value;
    const endTime = document.getElementById('o-time-end').value;

    if (!pickup || !delivery) {
        alert("Ошибка: Выберите точки загрузки и доставки!");
        return;
    }
    if (!startTime || !endTime) {
        alert("Ошибка: Укажите время доставки!");
        return;
    }
    if (startTime >= endTime) {
        alert("Ошибка: Время окончания должно быть позже времени начала!");
        return;
    }
    if (isNaN(weight) || weight <= 0) {
        alert("Ошибка: Вес должен быть положительным числом!");
        return;
    }

    const data = {
        pickup: pickup,
        delivery: delivery,
        time: `${startTime}-${endTime}`,
        weight: weight
    };

    fetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(res => {
        if (res.status === 'success') {
            window.location.reload();
        } else {
            alert('Ошибка: ' + res.message);
        }
    });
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
function submitVehicle() {
    const name = document.getElementById('v-name').value.trim();
    const capacity = parseInt(document.getElementById('v-capacity').value);

    if (!name) {
        alert("Ошибка: Введите название автомобиля!");
        return;
    }
    if (isNaN(capacity) || capacity <= 0) {
        alert("Ошибка: Грузоподъемность должна быть больше нуля!");
        return;
    }
    // Приводим к верхнему регистру сразу
    let plate = document.getElementById('v-plate').value.trim().toUpperCase();

    if (!name) {
        alert("Ошибка: Введите название автомобиля!");
        return;
    }

    // Словарь для замены русских букв на английские
    const rusToEng = {
        'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 
        'Н': 'H', 'О': 'O', 'Р': 'P', 'С': 'C', 'Т': 'T', 
        'У': 'Y', 'Х': 'X'
    };
    
    // Заменяем буквы
    plate = plate.split('').map(char => rusToEng[char] || char).join('');

    // Проверка формата английского номера
    const plateRegex = /^[A-Z]{1}\d{3}[A-Z]{2}\d{2,3}$/;
    
    if (!plateRegex.test(plate)) {
        alert("Ошибка: Неверный формат госномера. Введите в формате А123ВС77 (строчные буквы автоматически станут заглавными).");
        return;
    }

    if (isNaN(capacity) || capacity <= 0) {
        alert("Ошибка: Грузоподъемность должна быть положительным числом!");
        return;
    }

    const data = {
        name: name,
        license_plate: plate,
        capacity: capacity
    };

    fetch('/api/vehicles', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(res => {
        if (res.status === 'success') {
            window.location.reload();
        } else {
            alert('Ошибка: ' + res.message);
        }
    })
    .catch(err => {
        console.error(err);
        alert('Ошибка при отправке данных на сервер');
    });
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