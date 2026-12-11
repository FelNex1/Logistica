"""
Планирование автомобильных перевозок — серверная часть.
"""
import json
import math
import os
import re
from datetime import datetime

from flask import Flask, jsonify, render_template, request
from flask_sqlalchemy import SQLAlchemy

# ==========================================
# 1. КОНФИГУРАЦИЯ
# ==========================================

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///logistics.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

SPEED_KM_PER_HOUR = 60
SERVICE_TIME_MINUTES = 30
SHIFT_START = '08:00'
SHIFT_END = '20:00'
WAREHOUSE = 'склад'
DATA_DIR = 'data'

# ==========================================
# 2. МОДЕЛИ БД
# ==========================================

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    pickup_point = db.Column(db.String(50), nullable=False)
    delivery_point = db.Column(db.String(50), nullable=False)
    time_window = db.Column(db.String(50), nullable=False)
    cargo_weight = db.Column(db.Integer, nullable=False)


class Vehicle(db.Model):
    __tablename__ = 'vehicles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    license_plate = db.Column(db.String(20), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)


class Point(db.Model):
    __tablename__ = 'points'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    x_coord = db.Column(db.Float, nullable=False)
    y_coord = db.Column(db.Float, nullable=False)


class ProcessingJob(db.Model):
    __tablename__ = 'processing_jobs'
    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(20), default='pending')
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    end_time = db.Column(db.DateTime, nullable=True)
    error_code = db.Column(db.String(50), nullable=True)


class Route(db.Model):
    __tablename__ = 'routes'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    total_distance = db.Column(db.Float, nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('processing_jobs.id'), nullable=False)
    stops = db.relationship('RouteStop', backref='route', lazy=True, order_by='RouteStop.sequence')


class RouteStop(db.Model):
    __tablename__ = 'route_stops'
    id = db.Column(db.Integer, primary_key=True)
    route_id = db.Column(db.Integer, db.ForeignKey('routes.id'), nullable=False)
    point_name = db.Column(db.String(50), nullable=False)
    sequence = db.Column(db.Integer, nullable=False)


class SavedPlan(db.Model):
    __tablename__ = 'saved_plans'
    id = db.Column(db.Integer, primary_key=True)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    plan_data = db.Column(db.Text, nullable=False)

class RequestLog(db.Model):
    __tablename__ = 'request_logs'
    id = db.Column(db.Integer, primary_key=True)
    action_type = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    payload = db.Column(db.Text, nullable=False)

# ==========================================
# 3. УТИЛИТЫ
# ==========================================

def load_data(filename, default=None):
    if default is None:
        default = {}
    path = os.path.join(DATA_DIR, filename)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def calculate_distance(point1, point2):
    x1, y1 = point1
    x2, y2 = point2
    return round(math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2))

def get_distance(p1_name, p2_name):
    matrix = load_data('distance_matrix.json', {})
    if p1_name in matrix and p2_name in matrix[p1_name]:
        return matrix[p1_name][p2_name]
    points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
    if p1_name in points and p2_name in points:
        return round(math.sqrt(
            (points[p2_name][0] - points[p1_name][0]) ** 2 +
            (points[p2_name][1] - points[p1_name][1]) ** 2
        ), 2)
    return 0

def time_to_minutes(t_str):
    t_str = t_str.strip().replace('.', ':')
    h, m = map(int, t_str.split(':'))
    return h * 60 + m

def minutes_to_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"

_RUS_TO_ENG = {
    'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M',
    'Н': 'H', 'О': 'O', 'Р': 'P', 'С': 'C', 'Т': 'T',
    'У': 'Y', 'Х': 'X',
}
_PLATE_PATTERN = re.compile(r'^[A-Z]\d{3}[A-Z]{2}$')

def normalize_license_plate(raw):
    plate = (raw or '').strip().upper()
    eng = ''.join(_RUS_TO_ENG.get(ch, ch) for ch in plate)
    if not _PLATE_PATTERN.match(eng):
        raise ValueError("Неверный формат госномера. Используйте формат А123ВС.")
    return eng

# ==========================================
# 4. АЛГОРИТМ ПОСТРОЕНИЯ ПЛАНА
# ==========================================

def _route_distance(stops, points):
    total = 0
    for i in range(len(stops) - 1):
        a, b = stops[i], stops[i + 1]
        if a in points and b in points:
            total += calculate_distance(points[a], points[b])
    return total

def _build_initial_sequence(tasks, points, start=WAREHOUSE):
    events = []
    for idx, t in enumerate(tasks):
        if t['pickup'] != start:
            events.append((t['pickup'], 'p', idx))
        events.append((t['delivery'], 'd', idx))

    done_pickups = set()
    sequence = []
    current = start

    while events:
        candidates = []
        for name, kind, idx in events:
            if kind == 'd':
                t = tasks[idx]
                if t['pickup'] != start and idx not in done_pickups:
                    continue
            candidates.append((name, kind, idx))

        if not candidates:
            break

        nxt = min(candidates, key=lambda c: calculate_distance(
            points.get(current, (0, 0)),
            points.get(c[0], (0, 0))
        ) if current in points and c[0] in points else float('inf'))

        name, kind, idx = nxt
        sequence.append(name)
        events.remove(nxt)
        if kind == 'p':
            done_pickups.add(idx)
        current = name

    return sequence

def improve_order(tasks, points, start=WAREHOUSE, max_passes=10):
    if not tasks:
        return [], 0

    sequence = _build_initial_sequence(tasks, points, start)
    full = [start] + sequence + [start]
    best_dist = _route_distance(full, points)

    event_at = []
    done = set()
    for name in sequence:
        found = False
        for idx, t in enumerate(tasks):
            if t['pickup'] == name and idx not in done and t['pickup'] != start:
                event_at.append(('p', idx))
                done.add(idx)
                found = True
                break
        if found:
            continue
        for idx, t in enumerate(tasks):
            if t['delivery'] == name:
                event_at.append(('d', idx))
                break

    improved = True
    passes = 0
    while improved and passes < max_passes:
        improved = False
        passes += 1
        for i in range(len(sequence) - 1):
            for j in range(i + 1, len(sequence)):
                new_seq = sequence[:i] + sequence[i:j + 1][::-1] + sequence[j + 1:]
                new_event = event_at[:i] + event_at[i:j + 1][::-1] + event_at[j + 1:]

                ok = True
                seen_pickups = set()
                for kind, idx in new_event:
                    if kind == 'p':
                        seen_pickups.add(idx)
                    elif kind == 'd':
                        if tasks[idx]['pickup'] != start and idx not in seen_pickups:
                            ok = False
                            break
                if not ok:
                    continue

                full_new = [start] + new_seq + [start]
                new_dist = _route_distance(full_new, points)
                if new_dist < best_dist - 1e-9:
                    sequence, event_at = new_seq, new_event
                    best_dist = new_dist
                    improved = True

    return sequence, best_dist

def compute_arrival_times(route_stops, points, shift_start_min, has_warehouse_pickup=True):
    arrivals = {}
    clock = shift_start_min
    if has_warehouse_pickup:
        clock += SERVICE_TIME_MINUTES

    for i in range(len(route_stops) - 1):
        p1, p2 = route_stops[i], route_stops[i + 1]
        if p1 in points and p2 in points:
            dist = calculate_distance(points[p1], points[p2])
            clock += int((dist / SPEED_KM_PER_HOUR) * 60)
            arrivals[p2] = clock
            if i < len(route_stops) - 2:
                clock += SERVICE_TIME_MINUTES

    return arrivals

def build_plan(orders, vehicles, points, shift_start_min):
    sorted_vehicles = sorted(vehicles, key=lambda v: v.capacity, reverse=True)

    vehicle_state = {
        v.id: {
            "name": v.name,
            "license_plate": v.license_plate,
            "capacity": v.capacity,
            "orders": [],
            "tasks": [],
            "estimated_end": shift_start_min,
            "total_weight": 0,
            "delivery_points": [],
            "pickup_points": [],
        }
        for v in sorted_vehicles
    }

    unassigned = []

    def assign_order(order):
        remaining_weight = order.cargo_weight

        try:
            _, end_s = order.time_window.replace('.', ':').split('-')
            order_end_min = time_to_minutes(end_s.strip())
        except Exception:
            order_end_min = time_to_minutes(SHIFT_END)

        if order.pickup_point not in points or order.delivery_point not in points:
            return False

        while remaining_weight > 0:
            candidates = []
            for v_id, v_info in vehicle_state.items():
                free_space = v_info['capacity'] - v_info['total_weight']
                if free_space <= 0:
                    continue

                if v_info['tasks']:
                    last_point = v_info['tasks'][-1]['delivery']
                    start_pt = points.get(last_point, points.get(WAREHOUSE))
                    base_time = v_info.get('estimated_end', shift_start_min) + SERVICE_TIME_MINUTES
                else:
                    start_pt = points.get(WAREHOUSE, (0, 0))
                    base_time = shift_start_min + SERVICE_TIME_MINUTES

                pickup_pt = points[order.pickup_point]
                delivery_pt = points[order.delivery_point]

                leg1 = int((calculate_distance(start_pt, pickup_pt) / SPEED_KM_PER_HOUR) * 60)
                leg2 = int((calculate_distance(pickup_pt, delivery_pt) / SPEED_KM_PER_HOUR) * 60)
                estimated_arrival = base_time + leg1 + leg2

                if estimated_arrival > order_end_min:
                    continue

                candidates.append((v_id, free_space, estimated_arrival))

            if not candidates:
                return False

            passing = [
                c for c in candidates
                if order.delivery_point in vehicle_state[c[0]]['delivery_points']
                or order.pickup_point in vehicle_state[c[0]]['pickup_points']
            ]
            if passing:
                best_v_id, max_free_space, _ = max(passing, key=lambda c: c[1])
            else:
                best_v_id, max_free_space, _ = max(candidates, key=lambda c: c[1])

            v_info = vehicle_state[best_v_id]
            take_weight = min(remaining_weight, max_free_space)

            v_info['orders'].append({"order_id": order.id, "weight": take_weight})
            v_info['total_weight'] += take_weight
            remaining_weight -= take_weight

            v_info['tasks'].append({
                'order_id': order.id,
                'pickup': order.pickup_point,
                'delivery': order.delivery_point,
                'weight': take_weight,
            })

            if order.pickup_point != WAREHOUSE and order.pickup_point not in v_info['pickup_points']:
                v_info['pickup_points'].append(order.pickup_point)
            if order.delivery_point not in v_info['delivery_points']:
                v_info['delivery_points'].append(order.delivery_point)

            v_info['estimated_end'] = estimated_arrival

        return True

    return_orders = [o for o in orders if o.pickup_point != WAREHOUSE]
    for order in sorted(return_orders, key=lambda x: x.cargo_weight, reverse=True):
        if not assign_order(order):
            unassigned.append({"order_id": order.id, "reason": "Не хватает места или не успевает по времени."})

    regular_orders = [o for o in orders if o.pickup_point == WAREHOUSE]
    for order in regular_orders:
        if not assign_order(order):
            unassigned.append({"order_id": order.id, "reason": "Не хватает места или не успевает по времени."})

    routes = []
    for v_id, v_info in vehicle_state.items():
        if not v_info['orders']:
            continue

        tasks = v_info.get('tasks', [])

        greedy_sequence = _build_initial_sequence(tasks, points, start=WAREHOUSE)
        greedy_km = _route_distance([WAREHOUSE] + greedy_sequence + [WAREHOUSE], points)

        sequence, improved_km = improve_order(tasks, points, start=WAREHOUSE)
        route_stops = [WAREHOUSE] + sequence + [WAREHOUSE]

        has_wh_pickup = any(t['pickup'] == WAREHOUSE for t in tasks)
        arrivals = compute_arrival_times(route_stops, points, shift_start_min, has_warehouse_pickup=has_wh_pickup)

        task_windows = {}
        for t in tasks:
            order_obj = db.session.get(Order, t['order_id'])
            if not order_obj:
                continue
            try:
                _, end_s = order_obj.time_window.replace('.', ':').split('-')
                task_windows[t['order_id']] = time_to_minutes(end_s.strip())
            except Exception:
                task_windows[t['order_id']] = time_to_minutes(SHIFT_END)

        late_orders = {
            t['order_id'] for t in tasks
            if t['delivery'] in arrivals and t['order_id'] in task_windows
            and arrivals[t['delivery']] > task_windows[t['order_id']]
        }

        if late_orders:
            for oid in late_orders:
                v_info['orders'] = [o for o in v_info['orders'] if o['order_id'] != oid]
                v_info['tasks'] = [t for t in v_info['tasks'] if t['order_id'] != oid]
                v_info['total_weight'] = sum(o['weight'] for o in v_info['orders'])

                order_obj = db.session.get(Order, oid)
                reassigned = False
                if order_obj:
                    current_v_id = v_id
                    original_state = vehicle_state.pop(current_v_id)
                    try:
                        if assign_order(order_obj):
                            reassigned = True
                    finally:
                        vehicle_state[current_v_id] = original_state

                if not reassigned:
                    unassigned.append({
                        "order_id": oid,
                        "reason": "Е-03: ни одна машина не успевает к окну доставки."
                    })

            if not v_info['orders']:
                continue

            tasks = v_info['tasks']
            sequence, improved_km = improve_order(tasks, points, start=WAREHOUSE)
            route_stops = [WAREHOUSE] + sequence + [WAREHOUSE]
            has_wh_pickup = any(t['pickup'] == WAREHOUSE for t in tasks)
            arrivals = compute_arrival_times(route_stops, points, shift_start_min, has_warehouse_pickup=has_wh_pickup)

        load_at, unload_at = {}, {}
        for o in v_info['orders']:
            order_obj = db.session.get(Order, o['order_id'])
            if not order_obj:
                continue
            load_at[order_obj.pickup_point] = load_at.get(order_obj.pickup_point, 0) + o['weight']
            unload_at[order_obj.delivery_point] = unload_at.get(order_obj.delivery_point, 0) + o['weight']

        current_load = 0
        route_details = []
        total_km = 0
        for i in range(len(route_stops) - 1):
            p1, p2 = route_stops[i], route_stops[i + 1]
            if p1 == p2:
                continue
            unload_amount = unload_at.get(p1, 0)
            load_amount = load_at.get(p1, 0)
            if p1 == WAREHOUSE:
                current_load = load_at.get(WAREHOUSE, 0)
            else:
                current_load = max(0, current_load - unload_amount + load_amount)
            if p1 in points and p2 in points:
                dist = calculate_distance(points[p1], points[p2])
                total_km += dist
                route_details.append({
                    "from": p1,
                    "to": p2,
                    "distance": dist,
                    "weight": current_load,
                    "load_amount": load_amount,
                    "unload_amount": unload_amount,
                })

        final_arrival = arrivals.get(WAREHOUSE, shift_start_min)

        routes.append({
            "vehicle_name": v_info['name'],
            "vehicle_id": v_id,
            "license_plate": v_info['license_plate'],
            "route_details": route_details,
            "total_km": total_km,
            "total_km_greedy": greedy_km,
            "total_km_improved": improved_km,
            "arrival_time": minutes_to_time(final_arrival),
            "_stops": route_stops,
        })

    return routes, unassigned

# ==========================================
# 5. HTTP-РОУТЫ: СТРАНИЦЫ
# ==========================================

@app.route('/')
def index():
    db.session.expire_all()
    return render_template('index.html', orders=Order.query.all(), vehicles=Vehicle.query.all())

@app.route('/coordinates')
def page_coordinates():
    return render_template('coordinates.html')

@app.route('/map')
def page_map():
    return render_template('map.html')

@app.route('/plan')
def page_plan():
    return render_template('plan.html')

@app.route('/report')
def page_report():
    return render_template('report.html')

# ==========================================
# 6. HTTP-РОУТЫ: API
# ==========================================

@app.route('/api/coordinates', methods=['GET'])
def get_coordinates():
    db.session.expire_all()
    points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
    return jsonify({"status": "success", "points": points, "settings": load_data('settings.json')})

@app.route('/api/coordinates', methods=['POST'])
def save_coordinates():
    data = request.json
    points_data = data.get('points', {})
    settings = data.get('settings', {})

    for name, coords in points_data.items():
        if not name.strip():
            return jsonify({"status": "error", "message": "Название точки не может быть пустым!"}), 400
        try:
            x, y = float(coords[0]), float(coords[1])
        except (ValueError, TypeError, IndexError):
            return jsonify({"status": "error", "message": f"Координаты для точки '{name}' должны быть числами!"}), 400
        if not (0 <= x <= 500) or not (0 <= y <= 500):
            return jsonify({"status": "error", "message": f"Ошибка: Точка '{name}' выходит за границы (0-500)."}), 400

    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        if settings:
            with open(os.path.join(DATA_DIR, 'settings.json'), 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)

        for point in Point.query.all():
            if point.name not in points_data:
                db.session.delete(point)

        for name, coords in points_data.items():
            point = Point.query.filter_by(name=name).first()
            if point:
                point.x_coord = float(coords[0])
                point.y_coord = float(coords[1])
            else:
                db.session.add(Point(name=name, x_coord=float(coords[0]), y_coord=float(coords[1])))

        db.session.commit()
        return jsonify({"status": "success", "message": "Данные координат обновлены!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/orders', methods=['POST'])
def add_order():
    data = request.json
    try:
        weight = data.get('weight', 0)
        if weight <= 0:
            return jsonify({"status": "error", "message": "Вес груза должен быть положительным числом!"}), 400

        time_str = (data.get('time') or '').strip().replace('.', ':')
        if '-' not in time_str:
            return jsonify({"status": "error", "message": "Неверный формат времени. Ожидается ЧЧ:ММ-ЧЧ:ММ"}), 400

        start_str, end_str = time_str.split('-')
        start_min = time_to_minutes(start_str)
        end_min = time_to_minutes(end_str)

        if start_min >= end_min:
            return jsonify({"status": "error", "message": "Время окончания должно быть позже времени начала"}), 400
        if end_min > time_to_minutes(SHIFT_END) or start_min < time_to_minutes(SHIFT_START):
            return jsonify({"status": "error", "message": f"Время доставки должно быть в пределах смены ({SHIFT_START} - {SHIFT_END})"}), 400

        pickup_name = data['pickup'].strip()
        delivery_name = data['delivery'].strip()

        if pickup_name.lower() != WAREHOUSE:
            if not Point.query.filter_by(name=pickup_name).first():
                return jsonify({"status": "error", "message": f"Ошибка: Точки загрузки '{pickup_name}' нет на карте!"}), 400

        if not Point.query.filter_by(name=delivery_name).first():
            return jsonify({"status": "error", "message": f"Ошибка: Точки доставки '{delivery_name}' нет на карте!"}), 400

        db.session.add(Order(pickup_point=pickup_name, delivery_point=delivery_name, time_window=time_str, cargo_weight=weight))
        db.session.commit()
        return jsonify({"status": "success", "message": "Заказ добавлен!"})

    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/orders/<int:order_id>', methods=['DELETE'])
def delete_order(order_id):
    order = db.session.get(Order, order_id)
    if not order:
        return jsonify({"status": "error", "message": "Заказ не найден"}), 404
    db.session.delete(order)
    db.session.commit()
    return jsonify({"status": "success"})

@app.route('/api/vehicles', methods=['POST'])
def add_vehicle():
    data = request.json
    try:
        name = (data.get('name') or '').strip()
        capacity = data.get('capacity', 0)

        if not name:
            return jsonify({"status": "error", "message": "Название автомобиля не может быть пустым."}), 400
        if capacity <= 0:
            return jsonify({"status": "error", "message": "Грузоподъемность должна быть больше нуля."}), 400

        try:
            plate = normalize_license_plate(data.get('license_plate'))
        except ValueError as e:
            return jsonify({"status": "error", "message": str(e)}), 400

        db.session.add(Vehicle(name=name, license_plate=plate, capacity=capacity))
        db.session.commit()
        return jsonify({"status": "success", "message": "Машина добавлена!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/vehicles/<int:vehicle_id>', methods=['DELETE'])
def delete_vehicle(vehicle_id):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return jsonify({"status": "error", "message": "Машина не найдена"}), 404
    db.session.delete(vehicle)
    db.session.commit()
    return jsonify({"status": "success"})

@app.route('/api/validate', methods=['POST'])
def api_validate():
    orders = Order.query.all()
    vehicles = Vehicle.query.all()

    if not vehicles:
        return jsonify({"status": "error", "errors": ["E-04: Нет доступного транспорта"]})

    errors = []
    total_weight = sum(o.cargo_weight for o in orders)
    total_capacity = sum(v.capacity for v in vehicles)

    if total_weight > total_capacity:
        errors.append(f"E-01: Общий вес заказов ({total_weight} кг) превышает общую грузоподъемность ({total_capacity} кг).")

    for order in orders:
        if not order.pickup_point or not order.delivery_point:
            errors.append(f"E-02: В заказе #{order.id} отсутствуют координаты.")

    if errors:
        return jsonify({"status": "error", "errors": errors})
    return jsonify({"status": "success", "message": "Все данные корректны!"})

@app.route('/api/plan', methods=['POST'])
def api_plan():
    job = ProcessingJob(status='processing')
    db.session.add(job)
    db.session.commit()
    job_id = job.id

    try:
        orders = Order.query.all()
        vehicles = Vehicle.query.all()
        points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
        shift_start_min = time_to_minutes(load_data('settings.json').get('shift_start', SHIFT_START))

        routes, unassigned = build_plan(orders, vehicles, points, shift_start_min)

        for route in routes:
            new_route = Route(vehicle_id=route['vehicle_id'], total_distance=route['total_km'], job_id=job_id)
            db.session.add(new_route)
            db.session.flush()
            for idx, stop in enumerate(route['_stops']):
                db.session.add(RouteStop(route_id=new_route.id, point_name=stop, sequence=idx))
            route.pop('_stops')

        job.status = 'success'
        job.end_time = datetime.utcnow()
        db.session.commit()
        return jsonify({"status": "success", "plan": routes, "unassigned": unassigned})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/reset', methods=['POST'])
def reset_plan():
    try:
        RouteStop.query.delete()
        Route.query.delete()
        ProcessingJob.query.delete()
        db.session.commit()
        return jsonify({"status": "success", "message": "План успешно сброшен!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/map-data', methods=['GET'])
def api_map_data():
    db.session.expire_all()
    points_dict = {p.name: {"x": p.x_coord, "y": p.y_coord} for p in Point.query.all()}
    latest_routes = Route.query.order_by(Route.id.desc()).limit(5).all()
    routes_data = []
    for r in latest_routes:
        vehicle = db.session.get(Vehicle, r.vehicle_id)
        routes_data.append({
        "vehicle_id": r.vehicle_id,
        "vehicle_name": vehicle.name if vehicle else f"ID {r.vehicle_id}",
        "stops": [s.point_name for s in r.stops],
    })
    return jsonify({"points": points_dict, "routes": routes_data})

@app.route('/api/plan/latest', methods=['GET'])
def api_plan_latest():
    db.session.expire_all()
    job = ProcessingJob.query.filter_by(status='success').order_by(ProcessingJob.id.desc()).first()
    if not job:
        return jsonify({"status": "success", "plan": []})

    result = []
    for r in Route.query.filter_by(job_id=job.id).all():
        vehicle = db.session.get(Vehicle, r.vehicle_id)
        if not vehicle:
            continue
        stops = [s.point_name for s in r.stops]
        route_details = [{"from": stops[i], "to": stops[i + 1], "distance": get_distance(stops[i], stops[i + 1])} for i in range(len(stops) - 1)]
        result.append({"vehicle_name": vehicle.name, "vehicle_id": vehicle.id, "license_plate": vehicle.license_plate, "route_details": route_details, "total_km": r.total_distance})
    return jsonify({"status": "success", "plan": result})

@app.route('/api/plan/save', methods=['POST'])
def save_plan():
    data = request.json
    try:
        db.session.add(SavedPlan(plan_data=json.dumps(data.get('plan', []), ensure_ascii=False)))
        db.session.commit()
        return jsonify({"status": "success", "message": "План сохранен!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/plan/saved', methods=['GET'])
def get_saved_plans():
    plans = SavedPlan.query.order_by(SavedPlan.date_created.desc()).all()
    return jsonify({"status": "success", "saved_plans": [{"id": p.id, "date": p.date_created.strftime("%d.%m.%Y %H:%M"), "data": json.loads(p.plan_data)} for p in plans]})

@app.route('/api/report', methods=['GET'])
def get_report():
    """Собирает статистику и список нарушений для экрана И-05."""
    try:
        orders = Order.query.all()
        vehicles = Vehicle.query.all()
        
        total_orders = len(orders)
        total_capacity = sum(v.capacity for v in vehicles)
        total_weight = sum(o.cargo_weight for o in orders)
        
        latest_job = ProcessingJob.query.filter_by(status='success').order_by(ProcessingJob.id.desc()).first()
        
        distributed_orders = 0
        total_km = 0
        violations = []
        routes_data = []
        
        if latest_job:
            routes = Route.query.filter_by(job_id=latest_job.id).all()
            for r in routes:
                total_km += r.total_distance
                vehicle = db.session.get(Vehicle, r.vehicle_id)
                if vehicle:
                    routes_data.append({"vehicle_name": vehicle.name, "total_km": r.total_distance})
            
            # Считаем, сколько заказов было распределено (упрощенно: если был расчет, считаем, что все, кроме нераспределенных)
            distributed_orders = total_orders 
        else:
            distributed_orders = 0

        # Собираем нарушения
        if total_weight > total_capacity:
            violations.append(f"E-01: Общий вес заказов ({total_weight} кг) превышает вместимость автопарка ({total_capacity} кг).")
            
        points = {p.name for p in Point.query.all()}
        for o in orders:
            if o.delivery_point not in points:
                violations.append(f"E-02: Точка '{o.delivery_point}' для заказа #{o.id} отсутствует на карте.")
                
        return jsonify({
            "status": "success",
            "stats": {
                "total_orders": total_orders,
                "distributed": distributed_orders,
                "unassigned": total_orders - distributed_orders,
                "total_km": round(total_km, 1),
                "violations_count": len(violations)
            },
            "violations": violations,
            "routes": routes_data
        })
    except Exception as e:
        print(f"ОШИБКА В API REPORT: {str(e)}")
        return jsonify({
            "status": "success",
            "stats": {"total_orders": 0, "distributed": 0, "unassigned": 0, "total_km": 0, "violations_count": 0},
            "violations": [f"Ошибка сервера: {str(e)}"],
            "routes": []
        })
# ==========================================
# 7. ИНИЦИАЛИЗАЦИЯ БД
# ==========================================

def init_db():
    with app.app_context():
        db.create_all()
        if Vehicle.query.first():
            return

        orders_data = load_data('orders.json', [])
        vehicles_data = load_data('vehicles.json', [])
        points_data = load_data('points.json', {})

        for o in orders_data:
            db.session.add(Order(id=o['id'], pickup_point=o['pickup'], delivery_point=o['delivery'], time_window=o['time'], cargo_weight=o['weight']))
        for v in vehicles_data:
            db.session.add(Vehicle(id=v['id'], name=v['name'], license_plate=v['license_plate'], capacity=v['capacity']))
        for name, coords in points_data.items():
            db.session.add(Point(name=name, x_coord=coords[0], y_coord=coords[1]))

        db.session.commit()

init_db()

if __name__ == '__main__':
    app.run(debug=True)