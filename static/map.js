// ==========================================
// СТРАНИЦА: Схема маршрутов
// ==========================================

document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('map-svg')) {
        loadMap();
    }
});

async function loadMap() {
    const svg = document.getElementById('map-svg');
    const legendDiv = document.getElementById('route-legend');
    if (!svg) return;

    try {
        const response = await fetch('/api/map-data');
        const data = await response.json();

        svg.innerHTML = '';
        if (legendDiv) legendDiv.innerHTML = '';

        const points = data.points;
        const routes = data.routes || [];
        const colors = ['#3498db', '#e74c3c', '#9b59b6', '#f1c40f', '#1abc9c'];

        if (routes.length === 0) {
            const msg = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            msg.setAttribute('x', '250');
            msg.setAttribute('y', '250');
            msg.setAttribute('text-anchor', 'middle');
            msg.setAttribute('fill', '#999');
            msg.setAttribute('font-size', '18');
            msg.textContent = 'Нет рассчитанных маршрутов. Нажмите «Рассчитать» на вкладке «План».';
            svg.appendChild(msg);
        }

        // 1. Маршруты (линии)
        routes.forEach((route, index) => {
            const color = colors[index % colors.length];
            const stops = route.stops || [];

            for (let i = 0; i < stops.length - 1; i++) {
                const p1 = points[stops[i]];
                const p2 = points[stops[i + 1]];
                if (!p1 || !p2) continue;

                // Пропускаем дубли (одна и та же точка)
                if (stops[i] === stops[i + 1]) continue;

                const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
                line.setAttribute('x1', p1.x);
                line.setAttribute('y1', p1.y);
                line.setAttribute('x2', p2.x);
                line.setAttribute('y2', p2.y);
                line.setAttribute('stroke', color);
                line.setAttribute('stroke-width', '2');
                line.setAttribute('stroke-dasharray', '5,5');
                svg.appendChild(line);

                // Стрелка на середине сегмента — показывает направление
                const mx = (p1.x + p2.x) / 2;
                const my = (p1.y + p2.y) / 2;
                const angle = Math.atan2(p2.y - p1.y, p2.x - p1.x) * 180 / Math.PI;

                const arrow = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
                // Треугольник, направленный вправо, поворачиваем на angle
                const size = 6;
                const pts = [
                    [size, 0],
                    [-size, -size * 0.6],
                    [-size, size * 0.6],
                ];
                const rad = angle * Math.PI / 180;
                const cos = Math.cos(rad), sin = Math.sin(rad);
                const transformed = pts.map(([x, y]) => [
                    mx + (x * cos - y * sin),
                    my + (x * sin + y * cos),
                ]);
                arrow.setAttribute('points', transformed.map(p => p.join(',')).join(' '));
                arrow.setAttribute('fill', color);
                svg.appendChild(arrow);
            }

            // Номер маршрута на старте (на складе)
            if (stops.length > 0 && points[stops[0]]) {
                const start = points[stops[0]];
                const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
                label.setAttribute('x', start.x + 10);
                label.setAttribute('y', start.y - 10 - index * 15);
                label.setAttribute('fill', color);
                label.setAttribute('font-size', '12');
                label.setAttribute('font-weight', 'bold');
                label.textContent = `М${index + 1}`;
                svg.appendChild(label);
            }

            if (legendDiv) {
                const name = route.vehicle_name || `Машина ID ${route.vehicle_id}`;
                legendDiv.innerHTML += `<div style="margin-bottom: 5px;">
                    <span style="display:inline-block; width:20px; height:2px; background:${color}; margin-right:5px; vertical-align:middle;"></span>
                    <strong>М${index + 1}:</strong> ${escapeHtml(name)}
                </div>`;
            }
        });

        // 2. Точки поверх линий
        for (const [name, coords] of Object.entries(points)) {
            const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            circle.setAttribute('cx', coords.x);
            circle.setAttribute('cy', coords.y);
            circle.setAttribute('r', '8');
            circle.setAttribute('fill', name === 'склад' ? 'red' : 'green');
            circle.setAttribute('stroke', '#fff');
            circle.setAttribute('stroke-width', '2');
            svg.appendChild(circle);

            const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            text.setAttribute('x', coords.x + 12);
            text.setAttribute('y', coords.y + 5);
            text.setAttribute('fill', '#333');
            text.setAttribute('font-size', '14');
            text.setAttribute('font-weight', 'bold');
            text.textContent = name;
            svg.appendChild(text);
        }
    } catch (e) {
        console.error('Ошибка загрузки карты:', e);
        if (svg) {
            svg.innerHTML = `<text x="250" y="250" text-anchor="middle" fill="#c00">Ошибка загрузки карты</text>`;
        }
    }
}

function escapeHtml(text) {
    if (!text) return '';
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}