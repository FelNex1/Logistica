from flask import Flask, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
import json
import os
import math
import re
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
        return jsonify({"status": "success", "message": "Данные координат обновлены!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/orders', methods=['POST'])
def add_order():
    data = request.json
    try:
        # --- 1. ПРОВЕРКА ВЕСА ---
        weight = data.get('weight', 0)
        if weight <= 0:
            return jsonify({"status": "error", "message": "Вес груза должен быть положительным числом!"}), 400

        # --- 2. ПРОВЕРКА ВРЕМЕНИ ---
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

        # --- 3. ПРОВЕРКА ТОЧЕК ---
        pickup_name = data['pickup'].strip()
        delivery_name = data['delivery'].strip()

        # Проверяем, есть ли точка загрузки в базе (если это не "склад")
        if pickup_name.lower() != "склад":
            if not Point.query.filter_by(name=pickup_name).first():
                return jsonify({
                    "status": "error", 
                    "message": f"Ошибка: Точки загрузки '{pickup_name}' нет на карте! Сначала добавьте её во вкладке 'Ограничения и координаты'."
                }), 400

        # Проверяем, есть ли точка доставки в базе
        if not Point.query.filter_by(name=delivery_name).first():
            return jsonify({
                "status": "error", 
                "message": f"Ошибка: Точки доставки '{delivery_name}' нет на карте! Сначала добавьте её во вкладке 'Ограничения и координаты'."
            }), 400

        # --- 4. СОХРАНЕНИЕ ---
        db.session.add(Order(
            pickup_point=pickup_name, 
            delivery_point=delivery_name,
            time_window=time_str, 
            cargo_weight=weight
        ))
        db.session.commit()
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
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Заказ не найден"}), 404

@app.route('/api/vehicles/<int:vehicle_id>', methods=['DELETE'])
def delete_vehicle(vehicle_id):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if vehicle:
        db.session.delete(vehicle)
        db.session.commit()
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Машина не найдена"}), 404

@app.route('/api/vehicles', methods=['POST'])
def add_vehicle():
    data = request.json
    try:
        # 1. Проверка названия и грузоподъемности
        name = data.get('name', '').strip()
        capacity = data.get('capacity', 0)

        if not name:
            return jsonify({"status": "error", "message": "Название автомобиля не может быть пустым."}), 400
        if capacity <= 0:
            return jsonify({"status": "error", "message": "Грузоподъемность должна быть больше нуля."}), 400

        # 2. Приводим к верхнему регистру и убираем пробелы
        plate = data['license_plate'].strip().upper()
        
        # 3. Словарь для замены русских букв на английские аналоги
        rus_to_eng = {
            'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 
            'Н': 'H', 'О': 'O', 'Р': 'P', 'С': 'C', 'Т': 'T', 
            'У': 'Y', 'Х': 'X'
        }
        
        # 4. Заменяем все русские буквы на английские
        eng_plate = ""
        for char in plate:
            if char in rus_to_eng:
                eng_plate += rus_to_eng[char]
            else:
                eng_plate += char
        
        # 5. Проверяем английский номер по формату (1 буква, 3 цифры, 2 буквы, 2-3 цифры)
        import re
        pattern = r'^[A-Z]{1}\d{3}[A-Z]{2}\d{2,3}$'
        
        if not re.match(pattern, eng_plate):
            return jsonify({
                "status": "error", 
                "message": "Неверный формат госномера. Используйте формат А123ВС77 (можно вводить русские или английские буквы)."
            }), 400

        # 6. Сохраняем в базу
        db.session.add(Vehicle(
            name=name, 
            license_plate=eng_plate, 
            capacity=capacity
        ))
        db.session.commit()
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
    job = ProcessingJob(status='processing')
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    
    try:
        orders = Order.query.all()
        vehicles = Vehicle.query.all()
        points = {p.name: [p.x_coord, p.y_coord] for p in Point.query.all()}
        
        settings = load_data('settings.json')
        shift_start_min = time_to_minutes(settings.get('shift_start', '08:00'))
        
        sorted_vehicles = sorted(vehicles, key=lambda v: v.capacity, reverse=True)
        
        vehicle_routes = {
            v.id: {
                "name": v.name, "license_plate": v.license_plate, "capacity": v.capacity, 
                "orders": [], "total_weight": 0, "delivery_points": [], "pickup_points": [],
                "current_time": shift_start_min
            } for v in sorted_vehicles
        }
        
        unassigned = []
        
        def assign_order(order):
            try:
                parts = order.time_window.replace('.', ':').split('-')
                order_end_min = time_to_minutes(parts[1].strip())
            except:
                order_end_min = time_to_minutes('20:00')

            remaining_weight = order.cargo_weight
            
            while remaining_weight > 0:
                best_v_id = None
                max_free_space = 0
                is_passing_by = False
                
                # 1. Ищем машину, которая УЖЕ едет в эту точку
                for v_id, v_info in vehicle_routes.items():
                    free_space = v_info['capacity'] - v_info['total_weight']
                    if free_space >= remaining_weight:
                        if order.delivery_point in v_info['delivery_points'] or order.pickup_point in v_info['pickup_points']:
                            best_v_id = v_id
                            max_free_space = free_space
                            is_passing_by = True
                            break
                
                # 2. Если попутной нет, ищем самую большую свободную
                if not is_passing_by:
                    for v_id, v_info in vehicle_routes.items():
                        free_space = v_info['capacity'] - v_info['total_weight']
                        if free_space >= remaining_weight and free_space > max_free_space:
                            best_v_id = v_id
                            max_free_space = free_space
                
                # 3. Если не влезает целиком, дробим
                if not best_v_id:
                    for v_id, v_info in vehicle_routes.items():
                        free_space = v_info['capacity'] - v_info['total_weight']
                        if free_space > 0:
                            max_free_space = free_space
                            best_v_id = v_id
                            break
                
                if best_v_id:
                    v_info = vehicle_routes[best_v_id]
                    take_weight = min(remaining_weight, max_free_space)
                    
                    v_info['orders'].append({"order_id": order.id, "weight": take_weight})
                    v_info['total_weight'] += take_weight
                    remaining_weight -= take_weight
                    
                    if order.pickup_point != "склад" and order.pickup_point not in v_info['pickup_points']:
                        v_info['pickup_points'].append(order.pickup_point)
                    if order.delivery_point not in v_info['delivery_points']:
                        v_info['delivery_points'].append(order.delivery_point)
                else:
                    return False 
            return True

        # 1. Сначала распределяем ВОЗВРАТЫ (они создают "якорные" маршруты)
        return_orders = [o for o in orders if o.pickup_point != "склад"]
        for order in sorted(return_orders, key=lambda x: x.cargo_weight, reverse=True):
            if not assign_order(order):
                unassigned.append({"order_id": order.id, "reason": "Не хватает места."})

        # 2. Потом обычные заказы (они ищут попутные машины)
        regular_orders = [o for o in orders if o.pickup_point == "склад"]
        for order in regular_orders:
            if not assign_order(order):
                unassigned.append({"order_id": order.id, "reason": "Не хватает места."})

        # 3. Формируем результат
        result = []
        for v_id, v_info in vehicle_routes.items():
            if not v_info['orders']:
                continue
            
            # СТРОИМ МАРШРУТ: Склад -> Загрузки -> Доставки -> Склад
            route_stops = ["склад"]
            for p in v_info['pickup_points']:
                if p != "склад" and p not in route_stops:
                    route_stops.append(p)
            for d in v_info['delivery_points']:
                if d != "склад" and d not in route_stops:
                    route_stops.append(d)
            route_stops.append("склад")
            
            # СЧИТАЕМ ВЕС
            load_at = {}
            unload_at = {}
            for o in v_info['orders']:
                order_obj = db.session.get(Order, o['order_id'])
                if order_obj:
                    load_at[order_obj.pickup_point] = load_at.get(order_obj.pickup_point, 0) + o['weight']
                    unload_at[order_obj.delivery_point] = unload_at.get(order_obj.delivery_point, 0) + o['weight']

            current_load = 0
            route_details = []
            total_km = 0
            
            for i in range(len(route_stops) - 1):
                p1, p2 = route_stops[i], route_stops[i+1]
                
                if p1 == "склад":
                    current_load = load_at.get("склад", 0)
                else:
                    current_load -= unload_at.get(p1, 0)
                    current_load += load_at.get(p1, 0)
                    
                if current_load < 0:
                    current_load = 0

                if p1 in points and p2 in points:
                    dist = calculate_distance(points[p1], points[p2])
                    total_km += dist
                    route_details.append({
                        "from": p1, "to": p2, "distance": dist, "weight": current_load
                    })

            new_route = Route(vehicle_id=v_id, total_distance=total_km, job_id=job_id)
            db.session.add(new_route)
            db.session.flush()
            for idx, stop in enumerate(route_stops):
                db.session.add(RouteStop(route_id=new_route.id, point_name=stop, sequence=idx))

            final_time = f"{v_info['current_time'] // 60:02d}:{v_info['current_time'] % 60:02d}"
            result.append({
                "vehicle_name": v_info['name'], "vehicle_id": v_id, "license_plate": v_info['license_plate'],
                "route_details": route_details, "total_km": total_km, "arrival_time": final_time
            })

        db.session.commit()
        job.status = 'success'
        job.end_time = datetime.utcnow()
        db.session.commit()
        
        return jsonify({"status": "success", "plan": result, "unassigned": unassigned})
    except Exception as e:
        db.session.rollback()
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