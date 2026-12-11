// ==========================================
// ОБЩИЕ ФУНКЦИИ
// ==========================================

/**
 * Обёртка над fetch с обработкой JSON и ошибок.
 * Возвращает { ok, data } — ok=true, если status === 'success'.
 */
async function api(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    return { ok: data.status === 'success', data, httpStatus: response.status };
}

/**
 * Экранирование HTML — чтобы имена точек не ломали разметку.
 */
function escapeHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

/**
 * Показывает сообщение в контейнере resultDiv.
 * type: 'success' | 'error' | 'info'
 */
function showMessage(container, text, type = 'success', autoHideMs = 0) {
    if (!container) return;
    container.style.display = 'block';
    container.className = type;
    container.innerHTML = text;
    if (autoHideMs > 0) {
        setTimeout(() => { container.style.display = 'none'; }, autoHideMs);
    }
}
// --- СИСТЕМА РОЛЕЙ ---
document.addEventListener('DOMContentLoaded', function() {
    const roleSelector = document.getElementById('role-selector');
    if (roleSelector) {
        // Загружаем сохраненную роль (по умолчанию Логист)
        const savedRole = localStorage.getItem('userRole') || 'logist';
        roleSelector.value = savedRole;
        applyRolePermissions(savedRole);
    }
});

function changeRole(role) {
    localStorage.setItem('userRole', role);
    applyRolePermissions(role);
}

function applyRolePermissions(role) {
    // Находим все кнопки удаления (крестики) и кнопки сброса
    const deleteButtons = document.querySelectorAll('button[onclick^="delete"]');
    const resetButtons = document.querySelectorAll('button[onclick="resetPlan()"]');
    
    // Если роль НЕ Логист, скрываем опасные кнопки
    if (role !== 'logist') {
        deleteButtons.forEach(btn => btn.style.display = 'none');
        resetButtons.forEach(btn => btn.style.display = 'none');
    } else {
        // Если Логист — показываем кнопки обратно
        deleteButtons.forEach(btn => btn.style.display = 'inline-block');
        resetButtons.forEach(btn => btn.style.display = 'inline-block');
    }
}