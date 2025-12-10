# app.py (merged)
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os
from functools import wraps

app = Flask(__name__)

# Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///washe.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'jwt-secret-key-change-in-production')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=24)
app.config['JWT_TOKEN_LOCATION'] = ['headers']
app.config['JWT_HEADER_NAME'] = 'Authorization'
app.config['JWT_HEADER_TYPE'] = 'Bearer'

# Initialize extensions
db = SQLAlchemy(app)
CORS(app, resources={r"/api/*": {"origins": "*"}})
jwt = JWTManager(app)

# --- MongoDB Setup (for user schedules) ---
from pymongo import MongoClient
import json
# Optional OpenAI
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
if OPENAI_API_KEY:
    try:
        import openai
        openai.api_key = OPENAI_API_KEY
    except Exception:
        openai = None
else:
    openai = None

MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017')
mongo_client = MongoClient(MONGO_URI)
mongo_db = mongo_client.get_database('washe_mongo')
schedules_coll = mongo_db.get_collection('schedules')

# Helpers for time parsing and overlap detection
from datetime import time as dt_time
def parse_time_str(t: str):
    # accepts "10:00 AM" or "10:00" (24h)
    t = t.strip()
    for fmt in ("%I:%M %p", "%H:%M", "%I:%M%p"):
        try:
            return datetime.strptime(t, fmt).time()
        except Exception:
            continue
    # fallback simple parse
    if ':' in t:
        parts = t.split(':')
        hour = int(parts[0]) % 24
        minute = int(parts[1][:2])
        return dt_time(hour, minute)
    raise ValueError(f"Unrecognized time format: {t}")

def time_to_minutes(t_str):
    t = parse_time_str(t_str)
    return t.hour * 60 + t.minute

def ranges_overlap(start1_min, end1_min, start2_min, end2_min):
    return not (end1_min <= start2_min or start1_min >= end2_min)

# Canonical UI times and days (adjust if your frontend differs)
CANON_TIMES = [
    "10:00 AM","11:00 AM","12:00 PM","01:00 PM","02:00 PM",
    "03:00 PM","04:00 PM","05:00 PM","06:00 PM","07:00 PM"
]
DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]

# Database models
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    is_guest = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    bookings = db.relationship('Booking', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'is_admin': self.is_admin,
            'is_guest': self.is_guest,
            'created_at': self.created_at.isoformat()
        }

class Booking(db.Model):
    __tablename__ = 'bookings'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    building = db.Column(db.String(50), nullable=False, index=True)
    day = db.Column(db.String(20), nullable=False, index=True)
    time = db.Column(db.String(20), nullable=False, index=True)
    weight = db.Column(db.String(20), nullable=True)
    machines = db.Column(db.Integer, default=1)
    comment = db.Column(db.Text, nullable=True)
    admin_comment = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending', index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'userEmail': self.user.email,
            'building': self.building,
            'day': self.day,
            'time': self.time,
            'weight': self.weight,
            'machines': self.machines,
            'comment': self.comment,
            'admin_comment': self.admin_comment,
            'status': self.status,
            'createdAt': self.created_at.isoformat(),
            'updatedAt': self.updated_at.isoformat()
        }


# Admin required decorator
def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        current_user_id = int(get_jwt_identity())
        user = User.query.get(current_user_id)
        if not user or not user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        return fn(*args, **kwargs)
    return wrapper

# Health endpoint
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'message': 'Wash-E Backend API is running',
        'timestamp': datetime.utcnow().isoformat()
    }), 200

# Auth endpoints
@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400

    existing = User.query.filter_by(email=email).first()
    if existing:
        return jsonify({'error': 'User already exists'}), 409

    user = User(email=email, is_guest=False)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify({'message': 'User registered', 'token': token, 'user': user.to_dict()}), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid credentials'}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({'message': 'Login successful', 'token': token, 'user': user.to_dict()}), 200

@app.route('/api/auth/guest', methods=['POST'])
def guest_login():
    # creates a guest user with a random email placeholder
    guest = User(email=f'guest_{int(datetime.utcnow().timestamp())}@guest', is_guest=True)
    guest.set_password('guest')
    db.session.add(guest)
    db.session.commit()
    token = create_access_token(identity=str(guest.id))
    return jsonify({'message': 'Guest created', 'token': token, 'user': guest.to_dict()}), 201

@app.route('/api/auth/me', methods=['GET'])
@jwt_required()
def get_current_user():
    current_user_id = int(get_jwt_identity())
    user = User.query.get(current_user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify({'user': user.to_dict()}), 200


# Booking Endpoints
@app.route('/api/bookings', methods=['GET'])
@jwt_required()
def get_bookings():
    current_user_id = int(get_jwt_identity())
    user = User.query.get(current_user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404

    # Get active bookings (not retrieved yet)
    active_bookings = Booking.query.filter(
        Booking.user_id == current_user_id,
        Booking.status.in_(['pending', 'in-progress', 'completed'])
    ).order_by(Booking.created_at.desc()).all()

    # Get history (retrieved bookings)
    history_bookings = Booking.query.filter(
        Booking.user_id == current_user_id,
        Booking.status == 'recupere'
    ).order_by(Booking.updated_at.desc()).all()

    return jsonify({
        'bookings': [booking.to_dict() for booking in active_bookings],
        'history': [booking.to_dict() for booking in history_bookings]
    }), 200


@app.route('/api/bookings', methods=['POST'])
@jwt_required()
def create_booking():
    current_user_id = int(get_jwt_identity())
    user = User.query.get(current_user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json() or {}
    building = data.get('building')
    day = data.get('day')
    time = data.get('time')
    machines = int(data.get('machines', 1))

    if not building or not day or not time:
        return jsonify({'error': 'building, day and time are required'}), 400

    # Check if already booked
    existing_booking = Booking.query.filter_by(building=building, day=day, time=time).first()
    if existing_booking:
        return jsonify({'error': 'This time slot is already booked at this building'}), 409

    # Create new booking
    comment = data.get('comment', '').strip()
    booking = Booking(
        user_id=current_user_id,
        building=building,
        day=day,
        time=time,
        weight=data.get('weight'),
        machines=machines,
        comment=comment if comment else None,  # Store None if empty
        status='pending'
    )

    db.session.add(booking)
    db.session.commit()

    return jsonify({
        'message': 'Booking created successfully',
        'booking': booking.to_dict()
    }), 201


@app.route('/api/bookings/<int:booking_id>', methods=['DELETE'])
@jwt_required()
def delete_booking(booking_id):
    current_user_id = int(get_jwt_identity())
    user = User.query.get(current_user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404

    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'error': 'Booking not found'}), 404

    # Only owner or admin can delete
    if booking.user_id != current_user_id and not user.is_admin:
        return jsonify({'error': 'Not authorized to delete this booking'}), 403

    db.session.delete(booking)
    db.session.commit()
    return jsonify({'message': 'Booking deleted'}), 200


@app.route('/api/admin/bookings', methods=['GET'])
@admin_required
def admin_get_all_bookings():
    status_filter = request.args.get('status')
    building_filter = request.args.get('building')
    query = Booking.query

    if status_filter:
        # handle history alias
        if status_filter == 'history':
            query = query.filter(Booking.status == 'recupere')
        else:
            query = query.filter_by(status=status_filter)
        print(f"[DEBUG] Filtering for status='{status_filter}'")

    if building_filter and building_filter != 'all':
        query = query.filter_by(building=building_filter)
        print(f"[DEBUG] Filtering for building='{building_filter}'")

    # Get bookings ordered by date
    if status_filter == 'history':
        bookings = query.order_by(Booking.updated_at.desc()).all()
    else:
        bookings = query.order_by(Booking.created_at.desc()).all()

    print(f"[DEBUG] Found {len(bookings)} bookings")
    if bookings:
        print(f"[DEBUG] Sample statuses: {[b.status for b in bookings[:3]]}")

    return jsonify({
        'bookings': [booking.to_dict() for booking in bookings]
    }), 200


@app.route('/api/admin/bookings/<int:booking_id>/status', methods=['PATCH'])
@admin_required
def admin_update_booking_status(booking_id):
    booking = Booking.query.get(booking_id)

    if not booking:
        return jsonify({'error': 'Booking not found'}), 404

    data = request.get_json() or {}
    status = data.get('status')
    admin_comment = data.get('admin_comment', '').strip()

    allowed = ['pending', 'in-progress', 'completed', 'recupere', 'cancelled']
    if status not in allowed:
        return jsonify({'error': f'Invalid status. Allowed: {allowed}'}), 400

    booking.status = status
    booking.admin_comment = admin_comment if admin_comment else None
    db.session.commit()
    return jsonify({'message': 'Booking status updated', 'booking': booking.to_dict()}), 200


# Endpoint: upload user schedule (stored in MongoDB)
@app.route('/api/schedule/upload', methods=['POST'])
@jwt_required()
def upload_schedule():
    current_user_id = int(get_jwt_identity())
    payload = request.get_json() or {}
    slots = payload.get('slots', [])

    normalized = []
    for s in slots:
        try:
            day = s.get('day')
            start = parse_time_str(s.get('start'))
            end = parse_time_str(s.get('end'))
            if start >= end:
                return jsonify({'error': 'start must be before end for all slots'}), 400
            normalized.append({
                'day': day,
                'start': start.strftime("%H:%M"),
                'end': end.strftime("%H:%M")
            })
        except Exception as e:
            return jsonify({'error': f'Invalid slot: {e}'}), 400

    schedules_coll.update_one(
        {'user_id': current_user_id},
        {'$set': {'user_id': current_user_id, 'slots': normalized, 'updated_at': datetime.utcnow()}},
        upsert=True
    )
    return jsonify({'message': 'Schedule uploaded', 'slots': normalized}), 200

# Endpoint: suggestions for bookings with recommendations based on user schedule and existing bookings
@app.route('/api/bookings/suggestions', methods=['GET'])
@jwt_required()
def suggest_slots():
    current_user_id = int(get_jwt_identity())
    building = request.args.get('building')
    if not building:
        return jsonify({'error': 'building is required'}), 400

    sched_doc = schedules_coll.find_one({'user_id': current_user_id})
    user_slots = sched_doc.get('slots', []) if sched_doc else []

    # existing bookings in SQL DB for the building
    bookings = Booking.query.filter(
        Booking.building == building,
        Booking.status.in_(['pending','in-progress','completed'])
    ).all()
    booked_set = set((b.day, b.time) for b in bookings)

    suggestions = []
    for day in DAYS:
        for time_slot in CANON_TIMES:
            if (day, time_slot) in booked_set:
                status = 'booked'
                recommendation = 'booked'
            else:
                slot_start_min = time_to_minutes(time_slot)
                slot_end_min = slot_start_min + 60  # assume 1-hour slot
                conflict = False
                for us in user_slots:
                    if us.get('day') != day:
                        continue
                    us_start = int(us['start'][:2]) * 60 + int(us['start'][3:5])
                    us_end = int(us['end'][:2]) * 60 + int(us['end'][3:5])
                    if ranges_overlap(slot_start_min, slot_end_min, us_start, us_end):
                        conflict = True
                        break
                recommendation = 'yellow' if conflict else 'green'
                status = 'available'
            suggestions.append({
                'day': day,
                'time': time_slot,
                'status': status,
                'recommendation': recommendation
            })

    # Optional: refine with OpenAI if available (non-blocking best-effort)
    if openai:
        try:
            prompt = {
                "user_busy": user_slots,
                "example_slots": suggestions[:30]
            }
            system_msg = "You are a scheduling assistant. Re-evaluate the example_slots given the user's busy slots (user_busy). Return a JSON list similar to example_slots with possibly updated 'recommendation' fields (green/yellow/booked). Only return JSON."
            resp = openai.ChatCompletion.create(
                model="gpt-4o-mini",
                messages=[
                    {"role":"system","content":system_msg},
                    {"role":"user","content":json.dumps(prompt)}
                ],
                temperature=0.2,
                max_tokens=800
            )
            text = resp.choices[0].message.content
            refined = json.loads(text)
            refined_map = {(r['day'], r['time']): r.get('recommendation') for r in refined if 'day' in r and 'time' in r}
            for s in suggestions:
                key = (s['day'], s['time'])
                if key in refined_map:
                    s['recommendation'] = refined_map[key]
        except Exception:
            pass

    return jsonify({'slots': suggestions}), 200


# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({'error': 'Internal server error'}), 500


# Initialize database
def init_db():
    with app.app_context():
        db.create_all()

        # Create admin user if doesn't exist
        admin_email = 'a.admin@aui.ma'
        admin = User.query.filter_by(email=admin_email).first()

        if not admin:
            admin = User(email=admin_email, is_admin=True)
            admin.set_password('administrator')
            db.session.add(admin)
            db.session.commit()
            print(f'✅ Admin user created: {admin_email}')
        else:
            print(f'✅ Admin user already exists: {admin_email}')


if __name__ == '__main__':
    init_db()
    print('🚀 Starting Wash-E Backend API...')
    print('📍 API will be available at: http://localhost:5000')
    print('📍 Health check: http://localhost:5000/api/health')
    app.run(debug=True, host='0.0.0.0', port=5000)
