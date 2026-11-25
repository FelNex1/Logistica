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
        const colors = ['#3498db', '#e74c3c', '#9b59b6', '#f1c40f'];

        // 1. Маршруты (линии)
        routes.forEach((route, index) => {
            const color = colors[index % colors.length];
            const stops = route.stops || [];

            for (let i = 0; i < stops.length - 1; i++) {
                const p1 = points[stops[i]];
                const p2 = points[stops[i + 1]];
                if (!p1 || !p2) continue;

                const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
                line.setAttribute('x1', p1.x * 1.2);
                line.setAttribute('y1', p1.y * 1.2);
                line.setAttribute('x2', p2.x * 1.2);
                line.setAttribute('y2', p2.y * 1.2);
                line.setAttribute('stroke', color);
                line.setAttribute('stroke-width', '2');
                line.setAttribute('stroke-dasharray', '5,5');
                svg.appendChild(line);
            }

            if (legendDiv) {
                legendDiv.innerHTML += `<div style="margin-bottom: 5px;">
                    <span style="display:inline-block; width:20px; height:2px; background:${color}; margin-right:5px; vertical-align:middle;"></span>
                    Маршрут ${index + 1} (Машина ID: ${route.vehicle_id})
                </div>`;
            }
        });

        // 2. Точки поверх линий
        for (const [name, coords] of Object.entries(points)) {
            const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            circle.setAttribute('cx', coords.x * 1.2);
            circle.setAttribute('cy', coords.y * 1.2);
            circle.setAttribute('r', '8');
            circle.setAttribute('fill', name === 'склад' ? 'red' : 'green');
            circle.setAttribute('stroke', '#fff');
            circle.setAttribute('stroke-width', '2');
            svg.appendChild(circle);

            const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            text.setAttribute('x', coords.x * 1.2 + 12);
            text.setAttribute('y', coords.y * 1.2 + 5);
            text.setAttribute('fill', '#333');
            text.setAttribute('font-size', '14');
            text.setAttribute('font-weight', 'bold');
            text.textContent = name;
            svg.appendChild(text);
        }
    } catch (e) {
        console.error('Ошибка загрузки карты:', e);
    }
}