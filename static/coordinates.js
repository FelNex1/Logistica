// ==========================================
// СТРАНИЦА: Ограничения и координаты
// ==========================================

document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('points-table')) {
        loadCoordinates();
    }
});

async function loadCoordinates() {
    try {
        const response = await fetch('/api/coordinates');
        const data = await response.json();

        // Настройки
        if (data.settings) {
            document.getElementById('max-time').value = data.settings.max_route_time || 480;
            document.getElementById('shift-start').value = data.settings.shift_start || '08:00';
            document.getElementById('shift-end').value = data.settings.shift_end || '20:00';
        }

        // Точки
        const table = document.getElementById('points-table');
        // Удаляем все строки, кроме заголовка
        while (table.rows.length > 1) table.deleteRow(1);

        for (const [name, coords] of Object.entries(data.points)) {
            addPointToTable(name, coords[0], coords[1]);
        }
    } catch (e) {
        console.error('Ошибка загрузки координат:', e);
    }
}

function addPointRow() {
    addPointToTable('', '', '');
}

function addPointToTable(name = '', x = '', y = '') {
    const table = document.getElementById('points-table');
    if (!table) return;

    const row = table.insertRow();
    const safeName = escapeHtml(name);

    row.insertCell(0).innerHTML =
        `<input type="text" value="${safeName}" style="width: 90%; padding: 5px; background: transparent; border: none; border-bottom: 1px solid #000; font-weight: bold;">`;
    row.insertCell(1).innerHTML =
        `<input type="number" value="${x}" style="width: 70%; padding: 5px; background: transparent; border: none; border-bottom: 1px solid #000; font-weight: bold;">`;
    row.insertCell(2).innerHTML =
        `<input type="number" value="${y}" style="width: 70%; padding: 5px; background: transparent; border: none; border-bottom: 1px solid #000; font-weight: bold;">`;

    const actionCell = row.insertCell(3);
    actionCell.style.textAlign = 'center';
    actionCell.innerHTML =
        `<button onclick="deletePointRow(this)" style="background: #e74c3c; color: white; border: none; border-radius: 50%; width: 25px; height: 25px; cursor: pointer; font-weight: bold;" title="Удалить точку">✕</button>`;
}

function deletePointRow(btn) {
    const row = btn.parentNode.parentNode;
    row.parentNode.removeChild(row);
}

async function saveAllData() {
    const settings = {
        max_route_time: parseInt(document.getElementById('max-time').value, 10) || 480,
        shift_start: document.getElementById('shift-start').value || '08:00',
        shift_end: document.getElementById('shift-end').value || '20:00'
    };

    const points = {};
    const rows = document.querySelectorAll('#points-table tr');

    for (let i = 1; i < rows.length; i++) {
        const inputs = rows[i].querySelectorAll('input');
        const name = inputs[0].value.trim();
        const x = parseFloat(inputs[1].value);
        const y = parseFloat(inputs[2].value);

        if (name) {
            points[name] = [x, y];
        }
    }

    const resDiv = document.getElementById('save-result');

    try {
        const { ok, data } = await api('/api/coordinates', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ points, settings })
        });

        if (!ok) {
            showMessage(resDiv, data.message || 'Ошибка', 'error');
        } else {
            showMessage(resDiv, 'Координаты успешно сохранены!', 'success', 3000);
        }
    } catch (e) {
        showMessage(resDiv, 'Ошибка сети: ' + e.message, 'error');
    }
}