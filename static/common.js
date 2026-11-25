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