from flask import Flask, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
import json
import os
import math
from datetime import datetime

app = Flask(__name__)

def calculate_distance(point1, point2):
    """Считает расстояние между двумя точками по координатам."""
    x1, y1 = point1
    x2, y2 = point2
    return round(math.sqrt((x2 - x1)**2 + (y2 - y1)**2))

# ==========================================
# 1. НАСТРОЙКА БАЗЫ ДАННЫХ
# ==========================================
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///logistics.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ==========================================
# 2. МОДЕЛИ БАЗЫ ДАННЫХ (ТАБЛИЦЫ)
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

class RequestLog(db.Model):
    __tablename__ = 'request_logs'
    id = db.Column(db.Integer, primary_key=True)
    action_type = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    payload = db.Column(db.Text, nullable=False)

class SavedPlan(db.Model):
    __tablename__ = 'saved_plans'
    id = db.Column(db.Integer, primary_key=True)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    plan_data = db.Column(db.Text, nullable=False) # Сюда запишем JSON с планом

# ==========================================
# 3. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================
def load_data(filename, default=None):
    """Загружает JSON-файл. Возвращает default, если файла нет."""
    if default is None:
        default = {}
    path = os.path.join('data', filename)
    try:
        with open(path, 'r', encoding='utf-8') as file:
            return json.load(file)
    except FileNotFoundError:
        return default

def sync_to_json():
    """Синхронизирует данные из БД обратно в JSON-файлы."""
    try:
        os.makedirs('data', exist_ok=True)
        
        orders = Order.query.all()
        orders_data = [{"id": o.id, "pickup": o.pickup_point, "delivery": o.delivery_point, 
                        "time": o.time_window, "weight": o.cargo_weight} for o in orders]
        with open(os.path.join('data', 'orders.json'), 'w', encoding='utf-8') as f:
            json.dump(orders_data, f, ensure_ascii=False, indent=4)

        vehicles = Vehicle.query.all()
        vehicles_data = [{"id": v.id, "name": v.name, "license_plate": v.license_plate, 
                          "capacity": v.capacity} for v in vehicles]
        with open(os.path.join('data', 'vehicles.json'), 'w', encoding='utf-8') as f:
            json.dump(vehicles_data, f, ensure_ascii=False, indent=4)
            
        points = Point.query.all()
        points_data = {p.name: [p.x_coord, p.y_coord] for p in points}
        with open(os.path.join('data', 'points.json'), 'w', encoding='utf-8') as f:
            json.dump(points_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Ошибка синхронизации с JSON: {e}")

def get_distance(p1_name, p2_name):
    """Берет расстояние из матрицы. Если нет — считает по координатам."""
    matrix = load_data('distance_matrix.json', {})
    
    # Пытаемся найти в фиксированной матрице
    if p1_name in matrix and p2_name in matrix[p1_name]:
        return matrix[p1_name][p2_name]
    
    # Если в матрице нет (например, добавили новую точку), считаем по прямой
    points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
    if p1_name in points and p2_name in points:
        x1, y1 = points[p1_name]
        x2, y2 = points[p2_name]
        return round(math.sqrt((x2 - x1)**2 + (y2 - y1)**2), 2)
    
    return 0

def time_to_minutes(t_str):
    """'09:30' -> 570. Принимает и '9.30'."""
    t_str = t_str.strip().replace('.', ':')
    h, m = map(int, t_str.split(':'))
    return h * 60 + m

def init_db():
    """Создает таблицы и переносит данные из JSON в базу"""
    with app.app_context():
        db.create_all()
        
        if not Vehicle.query.first():
            orders_data = load_data('orders.json', [])
            vehicles_data = load_data('vehicles.json', [])
            points_data = load_data('points.json', {})
            
            for o in orders_data:
                db.session.add(Order(id=o['id'], pickup_point=o['pickup'], 
                                     delivery_point=o['delivery'], time_window=o['time'], 
                                     cargo_weight=o['weight']))
                
            for v in vehicles_data:
                db.session.add(Vehicle(id=v['id'], name=v['name'], 
                                       license_plate=v['license_plate'], capacity=v['capacity']))
                
            for name, coords in points_data.items():
                db.session.add(Point(name=name, x_coord=coords[0], y_coord=coords[1]))
                
            db.session.commit()
            print("База данных успешно создана и заполнена из JSON!")

init_db()

# ==========================================
# 4. МАРШРУТЫ ДЛЯ СТРАНИЦ (HTML)
# ==========================================
@app.route('/')
def index():
    db.session.expire_all()
    orders = Order.query.all()
    vehicles = Vehicle.query.all()
    return render_template('index.html', orders=orders, vehicles=vehicles)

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
# 5. API МАРШРУТЫ (JSON)
# ==========================================
@app.route('/api/history', methods=['GET'])
def get_history():
    db.session.expire_all()
    logs = RequestLog.query.order_by(RequestLog.id.desc()).all()
    result = [{
        "id": log.id, "action_type": log.action_type,
        "timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "payload": log.payload
    } for log in logs]
    return jsonify(result)

@app.route('/api/coordinates', methods=['GET'])
def get_coordinates():
    db.session.expire_all()
    points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
    settings = load_data('settings.json')
    return jsonify({"status": "success", "points": points, "settings": settings})

@app.route('/api/coordinates', methods=['POST'])
def save_coordinates():
    data = request.json
    points_data = data.get('points', {})
    settings = data.get('settings', {})
    
    for name, coords in points_data.items():
        if not name.strip():
            return jsonify({"status": "error", "message": "Название точки не может быть пустым!"}), 400
        try:
            x = float(coords[0])
            y = float(coords[1])
        except (ValueError, TypeError, IndexError):
            return jsonify({"status": "error", "message": f"Координаты для точки '{name}' должны быть числами!"}), 400
        if not (0 <= x <= 500) or not (0 <= y <= 500):
            return jsonify({"status": "error", "message": f"Ошибка: Точка '{name}' выходит за границы (0-500)."}), 400

    try:
        os.makedirs('data', exist_ok=True)
        if settings:
            with open(os.path.join('data', 'settings.json'), 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)

        existing_points = Point.query.all()
        for point in existing_points:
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
        sync_to_json()
        return jsonify({"status": "success", "message": "Данные координат обновлены!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/orders', methods=['POST'])
def add_order():
    data = request.json
    try:
        time_str = (data.get('time') or '').strip().replace('.', ':')
        if '-' not in time_str:
            return jsonify({"status": "error", "message": "Неверный формат времени. Ожидается ЧЧ:ММ-ЧЧ:ММ"}), 400

        start_str, end_str = time_str.split('-')
        start_min = time_to_minutes(start_str)
        end_min = time_to_minutes(end_str)

        if start_min >= end_min:
            return jsonify({"status": "error", "message": "Время окончания должно быть позже времени начала"}), 400
        if end_min > time_to_minutes('20:00') or start_min < time_to_minutes('08:00'):
            return jsonify({"status": "error", "message": "Время доставки должно быть в пределах смены (08:00 - 20:00)"}), 400

        db.session.add(Order(pickup_point=data['pickup'], delivery_point=data['delivery'],
                             time_window=time_str, cargo_weight=data['weight']))
        db.session.commit()
        sync_to_json()
        return jsonify({"status": "success", "message": "Заказ добавлен!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/orders/<int:order_id>', methods=['DELETE'])
def delete_order(order_id):
    order = db.session.get(Order, order_id)
    if order:
        db.session.delete(order)
        db.session.commit()
        sync_to_json()
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Заказ не найден"}), 404

@app.route('/api/vehicles/<int:vehicle_id>', methods=['DELETE'])
def delete_vehicle(vehicle_id):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if vehicle:
        db.session.delete(vehicle)
        db.session.commit()
        sync_to_json()
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Машина не найдена"}), 404

@app.route('/api/vehicles', methods=['POST'])
def add_vehicle():
    data = request.json
    try:
        db.session.add(Vehicle(name=data['name'], license_plate=data['license_plate'], capacity=data['capacity']))
        db.session.commit()
        sync_to_json()
        return jsonify({"status": "success", "message": "Машина добавлена!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/validate', methods=['POST'])
def api_validate():
    orders = Order.query.all()
    vehicles = Vehicle.query.all()
    
    errors = []
    if not vehicles:
        return jsonify({"status": "error", "errors": ["E-04: Нет доступного транспорта"]})
        
    # Считаем общий вес всех заказов и общую вместимость всех машин
    total_weight = sum(o.cargo_weight for o in orders)
    total_capacity = sum(v.capacity for v in vehicles)
    
    # Проверяем, хватает ли машин на весь груз
    if total_weight > total_capacity:
        errors.append(f"E-01: Общий вес заказов ({total_weight} кг) превышает общую грузоподъемность автопарка ({total_capacity} кг). Часть заказов не будет распределена.")
    
    # Проверяем наличие координат у каждого заказа
    for order in orders:
        if not order.pickup_point or not order.delivery_point:
            errors.append(f"E-02: В заказе #{order.id} отсутствуют координаты.")
            
    if errors:
        return jsonify({"status": "error", "errors": errors})
    else:
        return jsonify({"status": "success", "message": "Все данные корректны! Грузоподъемности достаточно."})

@app.route('/api/plan', methods=['POST'])
def api_plan():
    # 1. Создаем задачу в БД
    job = ProcessingJob(status='processing')
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    
    try:
        # 2. Достаем данные из базы
        orders = Order.query.all()
        vehicles = Vehicle.query.all()
        points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
        
        # 3. Загружаем настройки смены
        settings = load_data('settings.json')
        shift_start_str = settings.get('shift_start', '08:00')
        shift_end_str = settings.get('shift_end', '20:00')
        
        def time_to_minutes(t_str):
            h, m = map(int, t_str.split(':'))
            return h * 60 + m

        shift_start_min = time_to_minutes(shift_start_str)
        shift_end_min = time_to_minutes(shift_end_str)
        
        sorted_vehicles = sorted(vehicles, key=lambda v: (v.capacity, v.id), reverse=True)

        # 4. Инициализируем машины
        vehicle_routes = {
            v.id: {
                "name": v.name, 
                "license_plate": v.license_plate, 
                "capacity": v.capacity, 
                "orders": [], 
                "total_weight": 0,
                "delivery_points": [],
                "current_time": shift_start_min
            } for v in sorted_vehicles
        }
        
        # --- НАСТРОЙКИ ВРЕМЕНИ ---
        AVG_SPEED_KMH = 40
        LOAD_TIME_MIN = 15

        unassigned = []
        
                # 5. Логика распределения
                # 5. Логика распределения (с учетом временных окон)
        unassigned = []
        
        for order in orders:
            # Парсим время заказа
            try:
                time_str = order.time_window.replace('.', ':')
                window_parts = time_str.split('-')
                order_start_min = time_to_minutes(window_parts[0].strip())
                order_end_min = time_to_minutes(window_parts[1].strip())
            except:
                # Если время кривое, ставим дефолт
                order_start_min = shift_start_min
                order_end_min = shift_end_min

            remaining_weight = order.cargo_weight
            
            while remaining_weight > 0:
                assigned = False
                
                for v_id, v_info in vehicle_routes.items():
                    free_space = v_info['capacity'] - v_info['total_weight']
                    
                    if free_space > 0:
                        # Считаем время прибытия
                        current_point_name = "склад"
                        if v_info['delivery_points']:
                            current_point_name = v_info['delivery_points'][-1]
                        
                        dist = 0
                        if current_point_name in points and order.delivery_point in points:
                            dist = calculate_distance(points[current_point_name], points[order.delivery_point])
                        
                        travel_time = int((dist / 60) * 60) # Скорость 60 км/ч
                        arrival_time = v_info['current_time'] + travel_time + 30 # +30 мин разгрузка
                        
                        # --- ПРОВЕРКА ВРЕМЕННОГО ОКНА ---
                        # Машина должна приехать до конца окна И не раньше начала (упрощенно: просто до конца)
                        if arrival_time > order_end_min:
                            continue # Не успевает - ищем другую машину
                        
                        # Если окно начинается позже, машина должна подождать (упрощенно)
                        # Для простоты считаем, что она выезжает так, чтобы приехать к началу окна
                        if arrival_time < order_start_min:
                            arrival_time = order_start_min + 30
                        
                        # Назначаем
                        take_weight = min(remaining_weight, free_space)
                        
                        v_info['orders'].append({
                            "order_id": order.id,
                            "weight": take_weight,
                            "delivery_point": order.delivery_point
                        })
                        v_info['total_weight'] += take_weight
                        remaining_weight -= take_weight
                        
                        if order.delivery_point not in v_info['delivery_points']:
                            v_info['delivery_points'].append(order.delivery_point)
                        
                        v_info['current_time'] = arrival_time
                        assigned = True
                        break
                
                if not assigned:
                    unassigned.append({
                        "order_id": order.id,
                        "reason": f"Машина не успевает к временному окну {order.time_window} или не хватает места."
                    })
                    break

        # 6. Формируем результат
        result = []
        for v_id, v_info in vehicle_routes.items():
            if not v_info['orders']:
                continue
            
            # --- АЛГОРИТМ БЛИЖАЙШЕГО СОСЕДА ---
            # У нас есть список точек, куда надо заехать (без дублей)
            unvisited_points = list(set(v_info['delivery_points'])) 
            route_stops = ["склад"] # Начинаем со склада
            current_point = "склад"
            
            while unvisited_points:
                # Ищем ближайшую точку из оставшихся
                nearest_point = None
                min_dist = float('inf')
                
                for point_name in unvisited_points:
                    if current_point in points and point_name in points:
                        dist = calculate_distance(points[current_point], points[point_name])
                        if dist < min_dist:
                            min_dist = dist
                            nearest_point = point_name
                            
                # Если нашли ближайшую, добавляем её в маршрут и переходим туда
                if nearest_point:
                    route_stops.append(nearest_point)
                    unvisited_points.remove(nearest_point)
                    current_point = nearest_point
                else:
                    break # Защита от ошибки, если точек нет в базе
            
            route_stops.append("склад") # Возвращаемся на склад
            # -----------------------------------

            route_details = []
            total_km = 0
            
            # Считаем общий вес для каждой точки, чтобы потом вывести в таблице
            weight_at_point = {}
            for o in v_info['orders']:
                pt = o['delivery_point']
                weight_at_point[pt] = weight_at_point.get(pt, 0) + o['weight']
            
            # Считаем километраж между точками в новом порядке
            for i in range(len(route_stops) - 1):
                p1_name = route_stops[i]
                p2_name = route_stops[i+1]
                
                if p1_name in points and p2_name in points:
                    dist = calculate_distance(points[p1_name], points[p2_name])
                    total_km += dist
                    
                    # Вытаскиваем вес для точки, в которую едем
                    cargo_at_this_leg = weight_at_point.get(p2_name, 0)
                    if p2_name == "склад":
                        cargo_at_this_leg = 0
                        
                    route_details.append({
                        "from": p1_name, 
                        "to": p2_name, 
                        "distance": dist,
                        "weight": cargo_at_this_leg
                    })
            
            # --- СОХРАНЕНИЕ МАРШРУТА В БАЗУ ДАННЫХ ---
            new_route = Route(vehicle_id=v_id, total_distance=total_km, job_id=job_id)
            db.session.add(new_route)
            db.session.flush()

            for seq_index, stop_name in enumerate(route_stops):
                db.session.add(RouteStop(route_id=new_route.id, point_name=stop_name, sequence=seq_index))
                       # --- ОБНОВЛЕНИЕ ВРЕМЕНИ В ЗАКАЗАХ ---
            final_time_str = f"{v_info['current_time'] // 60:02d}:{v_info['current_time'] % 60:02d}"
            for o_data in v_info['orders']:
                order_to_update = db.session.get(Order, o_data['order_id'])
                if order_to_update:
                    # Записываем время прибытия в заказ
                    order_to_update.time_window = f"Доставка к {final_time_str}"

            # Добавляем данные в итоговый ответ для фронтенда
            result.append({
                "vehicle_name": v_info['name'], 
                "vehicle_id": v_id, 
                "license_plate": v_info['license_plate'],
                "route_details": route_details, 
                "total_km": total_km,
                "arrival_time": final_time_str
            })
            
        # КОММИТ ПОСЛЕ ЦИКЛА (когда все заказы и маршруты обновлены)
        db.session.commit()
            
        # 7. Завершаем задачу
        job = db.session.get(ProcessingJob, job_id)
        job.status = 'success'
        job.end_time = datetime.utcnow()
        
        db.session.add(RequestLog(action_type='plan', payload=json.dumps({
            "job_id": job_id, "routes_count": len(result), "unassigned_count": len(unassigned)
        }, ensure_ascii=False)))
        
        db.session.commit()
        
        return jsonify({"status": "success", "plan": result, "unassigned": unassigned})
        
    except Exception as e:
        db.session.rollback()
        job = db.session.get(ProcessingJob, job_id)
        if job:
            job.status = 'error'
            job.error_code = str(e)
            job.end_time = datetime.utcnow()
            db.session.commit()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/reset', methods=['POST'])
def reset_plan():
    """Полный сброс плана и возврат заказов в исходное состояние."""
    try:
        # 1. Удаляем все остановки маршрутов
        RouteStop.query.delete()
        # 2. Удаляем все маршруты
        Route.query.delete()
        # 3. Удаляем логи задач и запросов
        RequestLog.query.delete()
        ProcessingJob.query.delete()
        
        # 4. Возвращаем заказам исходное время (чтобы они не были "Доставлено к...")
        orders = Order.query.all()
        for order in orders:
            order.time_window = "08:00-20:00" # Исходная заглушка
            
        db.session.commit()
        return jsonify({"status": "success", "message": "План успешно сброшен!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/map-data', methods=['GET'])
def api_map_data():
    db.session.expire_all()
    points = Point.query.all()
    points_dict = {p.name: {"x": p.x_coord, "y": p.y_coord} for p in points}
    latest_routes = Route.query.order_by(Route.id.desc()).limit(5).all()
    routes_data = [{"vehicle_id": r.vehicle_id, "stops": [s.point_name for s in r.stops]} for r in latest_routes]
    return jsonify({"points": points_dict, "routes": routes_data})

@app.route('/api/plan/latest', methods=['GET'])
def api_plan_latest():
    db.session.expire_all()
    job = ProcessingJob.query.filter_by(status='success').order_by(ProcessingJob.id.desc()).first()
    if not job:
        return jsonify({"status": "success", "plan": []})
    
    routes = Route.query.filter_by(job_id=job.id).all()
    
    result = []
    for r in routes:
        vehicle = db.session.get(Vehicle, r.vehicle_id)
        if not vehicle:
            continue
        stops = [s.point_name for s in r.stops]
        route_details = []
        for i in range(len(stops) - 1):
            p1, p2 = stops[i], stops[i+1]
            dist = get_distance(p1, p2)
            route_details.append({"from": p1, "to": p2, "distance": dist})
            
        result.append({
            "vehicle_name": vehicle.name, "vehicle_id": vehicle.id,
            "license_plate": vehicle.license_plate, "route_details": route_details, "total_km": r.total_distance
        })
    return jsonify({"status": "success", "plan": result})

@app.route('/api/plan/save', methods=['POST'])
def save_plan():
    """Сохраняет текущий план в базу данных."""
    data = request.json
    try:
        new_saved = SavedPlan(plan_data=json.dumps(data.get('plan', []), ensure_ascii=False))
        db.session.add(new_saved)
        db.session.commit()
        return jsonify({"status": "success", "message": "План сохранен!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/plan/saved', methods=['GET'])
def get_saved_plans():
    """Отдает список всех сохраненных планов."""
    plans = SavedPlan.query.order_by(SavedPlan.date_created.desc()).all()
    result = [{"id": p.id, "date": p.date_created.strftime("%d.%m.%Y %H:%M"), "data": json.loads(p.plan_data)} for p in plans]
    return jsonify({"status": "success", "saved_plans": result})

if __name__ == '__main__':
    app.run(debug=True)