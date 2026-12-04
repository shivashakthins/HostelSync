from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from functools import wraps
from pymongo import MongoClient, DESCENDING
from bson import ObjectId
import os
import json

app = Flask(__name__)
app.secret_key = 'hostel_attendance_secret_key_2024'

# ─────────────────────────────────────────────
#  MongoDB Connection
# ─────────────────────────────────────────────
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGO_URI)
db = client['hostel_db']

# Collections
students_col    = db['students']
wardens_col     = db['wardens']
attendance_col  = db['attendance']
headcount_col   = db['meal_headcount']

# ─────────────────────────────────────────────
#  DB Initialisation (seed data)
# ─────────────────────────────────────────────
def init_db():
    # Indexes
    students_col.create_index('student_id', unique=True)
    students_col.create_index('email', unique=True)
    wardens_col.create_index('username', unique=True)
    attendance_col.create_index([('student_id', 1), ('date', 1)], unique=True)
    headcount_col.create_index('date', unique=True)

    # Seed default warden
    if not wardens_col.find_one({'username': 'admin'}):
        wardens_col.insert_one({
            'username': 'admin',
            'name': 'Hostel Warden',
            'password': generate_password_hash('admin123'),
            'email': 'warden@hostel.edu'
        })

    # Seed sample students
    sample_students = [
        ('STU001', 'Aarav Sharma',  'aarav@student.edu',  '9876543210', 'A-101', 'Computer Science', '2nd Year'),
        ('STU002', 'Priya Mehta',   'priya@student.edu',  '9876543211', 'B-205', 'Electronics',      '3rd Year'),
        ('STU003', 'Rohan Verma',   'rohan@student.edu',  '9876543212', 'A-102', 'Mechanical',       '1st Year'),
        ('STU004', 'Sneha Patel',   'sneha@student.edu',  '9876543213', 'C-310', 'Civil',            '4th Year'),
        ('STU005', 'Karan Singh',   'karan@student.edu',  '9876543214', 'B-202', 'Computer Science', '2nd Year'),
    ]
    for sid, name, email, phone, room, dept, year in sample_students:
        if not students_col.find_one({'student_id': sid}):
            students_col.insert_one({
                'student_id':  sid,
                'name':        name,
                'email':       email,
                'phone':       phone,
                'room_number': room,
                'department':  dept,
                'year':        year,
                'password':    generate_password_hash('student123'),
                'is_active':   True,
                'joined_date': date.today().isoformat(),
                'photo_url':   None,
                'source':      'warden'
            })

# ─────────────────────────────────────────────
#  Auth Decorators
# ─────────────────────────────────────────────
def student_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'student_id' not in session:
            flash('Please login as a student first.', 'error')
            return redirect(url_for('student_login'))
        return f(*args, **kwargs)
    return decorated

def warden_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'warden_id' not in session:
            flash('Please login as warden first.', 'error')
            return redirect(url_for('warden_login'))
        return f(*args, **kwargs)
    return decorated

# ─────────────────────────────────────────────
#  Helper – dict from mongo doc (remove _id)
# ─────────────────────────────────────────────
def to_dict(doc):
    if doc is None:
        return None
    d = dict(doc)
    d.pop('_id', None)
    return d

# ─────────────────────────────────────────────
#  Landing Page
# ─────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

# ─────────────────────────────────────────────
#  Student Routes
# ─────────────────────────────────────────────
@app.route('/student/login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip().upper()
        password   = request.form.get('password', '')
        student = students_col.find_one({'student_id': student_id, 'is_active': True})
        if student and check_password_hash(student['password'], password):
            session['student_id']   = student['student_id']
            session['student_name'] = student['name']
            return redirect(url_for('student_dashboard'))
        flash('Invalid Student ID or password.', 'error')
    return render_template('student_login.html')

@app.route('/student/register', methods=['GET', 'POST'])
def student_register():
    """Self-registration for new students."""
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip().upper()
        name       = request.form.get('name', '').strip()
        email      = request.form.get('email', '').strip()
        phone      = request.form.get('phone', '').strip()
        room       = request.form.get('room_number', '').strip()
        department = request.form.get('department', '').strip()
        year       = request.form.get('year', '').strip()
        password   = request.form.get('password', '')
        confirm    = request.form.get('confirm_password', '')

        if not all([student_id, name, email, password]):
            flash('Student ID, Name, Email and Password are required.', 'error')
            return render_template('student_register.html', form=request.form)
        if password != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('student_register.html', form=request.form)
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('student_register.html', form=request.form)

        # Check duplicates
        if students_col.find_one({'$or': [{'student_id': student_id}, {'email': email}]}):
            flash('Student ID or Email already exists. Please use a different one.', 'error')
            return render_template('student_register.html', form=request.form)

        students_col.insert_one({
            'student_id':  student_id,
            'name':        name,
            'email':       email,
            'phone':       phone,
            'room_number': room,
            'department':  department,
            'year':        year,
            'password':    generate_password_hash(password),
            'is_active':   True,
            'joined_date': date.today().isoformat(),
            'photo_url':   None,
            'source':      'self_registered'
        })
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('student_login'))

    return render_template('student_register.html', form={})

@app.route('/student/logout')
def student_logout():
    session.pop('student_id', None)
    session.pop('student_name', None)
    return redirect(url_for('index'))

@app.route('/student/dashboard')
@student_required
def student_dashboard():
    student = to_dict(students_col.find_one({'student_id': session['student_id']}))
    today   = date.today().isoformat()
    attendance = to_dict(attendance_col.find_one(
        {'student_id': session['student_id'], 'date': today}
    ))

    # Last 7 days
    records_cursor = attendance_col.find(
        {'student_id': session['student_id']}
    ).sort('date', DESCENDING).limit(7)
    records = [to_dict(r) for r in records_cursor]

    # Stats
    pipeline = [
        {'$match': {'student_id': session['student_id']}},
        {'$group': {
            '_id': None,
            'total_days':     {'$sum': 1},
            'morning_days':   {'$sum': '$morning_present'},
            'night_days':     {'$sum': '$night_present'},
            'morning_meals':  {'$sum': '$morning_meal'},
            'night_meals':    {'$sum': '$night_meal'},
        }}
    ]
    stats_list = list(attendance_col.aggregate(pipeline))
    stats = stats_list[0] if stats_list else {
        'total_days': 0, 'morning_days': 0, 'night_days': 0,
        'morning_meals': 0, 'night_meals': 0
    }

    now_hour = datetime.now().hour
    return render_template('student_dashboard.html',
        student=student, today=today,
        attendance=attendance, records=records,
        stats=stats, now_hour=now_hour
    )

@app.route('/student/mark_attendance', methods=['POST'])
@student_required
def mark_attendance():
    data       = request.get_json()
    period     = data.get('period')      # 'morning' or 'night'
    meal_opt   = data.get('meal', True)
    today      = date.today().isoformat()
    now_time   = datetime.now().strftime('%I:%M %p')
    student_id = session['student_id']

    existing = attendance_col.find_one({'student_id': student_id, 'date': today})

    if period == 'morning':
        if existing and existing.get('morning_present'):
            return jsonify({'success': False, 'message': 'Morning attendance already marked!'})
        if existing:
            attendance_col.update_one(
                {'student_id': student_id, 'date': today},
                {'$set': {'morning_present': 1, 'morning_meal': 1 if meal_opt else 0, 'morning_time': now_time}}
            )
        else:
            attendance_col.insert_one({
                'student_id':      student_id,
                'date':            today,
                'morning_present': 1,
                'night_present':   0,
                'morning_meal':    1 if meal_opt else 0,
                'night_meal':      0,
                'morning_time':    now_time,
                'night_time':      None
            })

    elif period == 'night':
        if existing and existing.get('night_present'):
            return jsonify({'success': False, 'message': 'Night attendance already marked!'})
        if existing:
            attendance_col.update_one(
                {'student_id': student_id, 'date': today},
                {'$set': {'night_present': 1, 'night_meal': 1 if meal_opt else 0, 'night_time': now_time}}
            )
        else:
            attendance_col.insert_one({
                'student_id':      student_id,
                'date':            today,
                'morning_present': 0,
                'night_present':   1,
                'morning_meal':    0,
                'night_meal':      1 if meal_opt else 0,
                'morning_time':    None,
                'night_time':      now_time
            })

    # Update meal headcount
    hc = headcount_col.find_one({'date': today})
    if hc:
        if period == 'morning' and meal_opt:
            headcount_col.update_one({'date': today}, {'$inc': {'morning_count': 1}})
        elif period == 'night' and meal_opt:
            headcount_col.update_one({'date': today}, {'$inc': {'night_count': 1}})
    else:
        headcount_col.insert_one({
            'date':          today,
            'morning_count': 1 if (period == 'morning' and meal_opt) else 0,
            'night_count':   1 if (period == 'night'   and meal_opt) else 0,
        })

    return jsonify({'success': True, 'message': f'{period.capitalize()} attendance marked successfully!'})

# ─────────────────────────────────────────────
#  Warden Routes
# ─────────────────────────────────────────────
@app.route('/warden/login', methods=['GET', 'POST'])
def warden_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        warden = wardens_col.find_one({'username': username})
        if warden and check_password_hash(warden['password'], password):
            session['warden_id']   = str(warden['_id'])
            session['warden_name'] = warden['name']
            return redirect(url_for('warden_dashboard'))
        flash('Invalid username or password.', 'error')
    return render_template('warden_login.html')

@app.route('/warden/logout')
def warden_logout():
    session.pop('warden_id', None)
    session.pop('warden_name', None)
    return redirect(url_for('index'))

@app.route('/warden/dashboard')
@warden_required
def warden_dashboard():
    today = date.today().isoformat()

    total_students = students_col.count_documents({'is_active': True})
    today_morning  = attendance_col.count_documents({'date': today, 'morning_present': 1})
    today_night    = attendance_col.count_documents({'date': today, 'night_present': 1})

    hc = headcount_col.find_one({'date': today})
    morning_meals = hc['morning_count'] if hc else 0
    night_meals   = hc['night_count']   if hc else 0

    # Today's records – join students with attendance
    active_students = list(students_col.find({'is_active': True}).sort('name', 1))
    today_records = []
    for s in active_students:
        att = attendance_col.find_one({'student_id': s['student_id'], 'date': today}) or {}
        today_records.append({
            'name':            s['name'],
            'student_id':      s['student_id'],
            'room_number':     s.get('room_number', ''),
            'department':      s.get('department', ''),
            'morning_present': att.get('morning_present', 0),
            'night_present':   att.get('night_present', 0),
            'morning_meal':    att.get('morning_meal', 0),
            'night_meal':      att.get('night_meal', 0),
            'morning_time':    att.get('morning_time'),
            'night_time':      att.get('night_time'),
        })

    # Last 7 days headcount for chart
    chart_data = []
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        h = headcount_col.find_one({'date': d})
        chart_data.append({
            'date':    d,
            'morning': h['morning_count'] if h else 0,
            'night':   h['night_count']   if h else 0,
        })

    students = [to_dict(s) for s in students_col.find({'is_active': True}).sort('name', 1)]

    return render_template('warden_dashboard.html',
        total_students=total_students,
        today_morning=today_morning,
        today_night=today_night,
        morning_meals=morning_meals,
        night_meals=night_meals,
        today_records=today_records,
        chart_data=json.dumps(chart_data),
        students=students,
        today=today,
        warden_name=session.get('warden_name')
    )

# ─────────────────────────────────────────────
#  Warden – Student CRUD
# ─────────────────────────────────────────────
@app.route('/warden/students')
@warden_required
def warden_students():
    students = [to_dict(s) for s in students_col.find().sort('name', 1)]
    return render_template('warden_students.html', students=students)

@app.route('/warden/students/add', methods=['POST'])
@warden_required
def add_student():
    data = request.get_json()
    if students_col.find_one({'$or': [
        {'student_id': data['student_id'].upper()},
        {'email': data['email']}
    ]}):
        return jsonify({'success': False, 'message': 'Student ID or email already exists.'})
    students_col.insert_one({
        'student_id':  data['student_id'].upper(),
        'name':        data['name'],
        'email':       data['email'],
        'phone':       data.get('phone', ''),
        'room_number': data.get('room', ''),
        'department':  data.get('department', ''),
        'year':        data.get('year', ''),
        'password':    generate_password_hash(data.get('password', 'student123')),
        'is_active':   True,
        'joined_date': date.today().isoformat(),
        'photo_url':   None,
        'source':      'warden'
    })
    return jsonify({'success': True, 'message': 'Student added successfully!'})

@app.route('/warden/students/update', methods=['POST'])
@warden_required
def update_student():
    data = request.get_json()
    students_col.update_one(
        {'student_id': data['student_id']},
        {'$set': {
            'name':        data['name'],
            'email':       data['email'],
            'phone':       data.get('phone', ''),
            'room_number': data.get('room', ''),
            'department':  data.get('department', ''),
            'year':        data.get('year', ''),
        }}
    )
    return jsonify({'success': True, 'message': 'Student updated successfully!'})

@app.route('/warden/students/delete', methods=['POST'])
@warden_required
def delete_student():
    data = request.get_json()
    students_col.update_one(
        {'student_id': data['student_id']},
        {'$set': {'is_active': False}}
    )
    return jsonify({'success': True, 'message': 'Student removed successfully!'})

# ─────────────────────────────────────────────
#  Warden – Reports
# ─────────────────────────────────────────────
@app.route('/warden/reports')
@warden_required
def warden_reports():
    report_type = request.args.get('type', 'daily')
    target_date = request.args.get('date', date.today().isoformat())
    records     = []
    headcount   = None

    active_students = list(students_col.find({'is_active': True}).sort('name', 1))

    if report_type == 'daily':
        for s in active_students:
            att = attendance_col.find_one({'student_id': s['student_id'], 'date': target_date}) or {}
            records.append({
                'name':            s['name'],
                'student_id':      s['student_id'],
                'room_number':     s.get('room_number', ''),
                'department':      s.get('department', ''),
                'morning_present': att.get('morning_present', 0),
                'night_present':   att.get('night_present', 0),
                'morning_meal':    att.get('morning_meal', 0),
                'night_meal':      att.get('night_meal', 0),
                'morning_time':    att.get('morning_time'),
                'night_time':      att.get('night_time'),
                'date':            target_date,
            })
        hc = headcount_col.find_one({'date': target_date})
        headcount = {'morning_count': hc['morning_count'] if hc else 0,
                     'night_count':   hc['night_count']   if hc else 0}

    elif report_type == 'weekly':
        start = (datetime.strptime(target_date, '%Y-%m-%d') - timedelta(days=6)).date().isoformat()
        for s in active_students:
            atts = list(attendance_col.find({
                'student_id': s['student_id'],
                'date': {'$gte': start, '$lte': target_date}
            }))
            records.append({
                'name':          s['name'],
                'student_id':    s['student_id'],
                'days_present':  len(atts),
                'morning_total': sum(a.get('morning_present', 0) for a in atts),
                'night_total':   sum(a.get('night_present', 0)   for a in atts),
            })
        pipeline = [
            {'$match': {'date': {'$gte': start, '$lte': target_date}}},
            {'$group': {
                '_id':           None,
                'morning_count': {'$sum': '$morning_count'},
                'night_count':   {'$sum': '$night_count'},
            }}
        ]
        agg = list(headcount_col.aggregate(pipeline))
        headcount = agg[0] if agg else {'morning_count': 0, 'night_count': 0}

    elif report_type == 'monthly':
        year_month = target_date[:7]
        for s in active_students:
            atts = list(attendance_col.find({
                'student_id': s['student_id'],
                'date': {'$regex': f'^{year_month}'}
            }))
            records.append({
                'name':          s['name'],
                'student_id':    s['student_id'],
                'department':    s.get('department', ''),
                'morning_total': sum(a.get('morning_present', 0) for a in atts),
                'night_total':   sum(a.get('night_present', 0)   for a in atts),
                'morning_meals': sum(a.get('morning_meal', 0)    for a in atts),
                'night_meals':   sum(a.get('night_meal', 0)      for a in atts),
            })
        pipeline = [
            {'$match': {'date': {'$regex': f'^{year_month}'}}},
            {'$group': {
                '_id':           None,
                'morning_count': {'$sum': '$morning_count'},
                'night_count':   {'$sum': '$night_count'},
            }}
        ]
        agg = list(headcount_col.aggregate(pipeline))
        headcount = agg[0] if agg else {'morning_count': 0, 'night_count': 0}

    return render_template('warden_reports.html',
        records=records, headcount=headcount,
        report_type=report_type, target_date=target_date
    )

@app.route('/warden/attendance/detail')
@warden_required
def attendance_detail():
    student_id  = request.args.get('student_id')
    student = to_dict(students_col.find_one({'student_id': student_id}))
    records = [to_dict(r) for r in
               attendance_col.find({'student_id': student_id}).sort('date', DESCENDING).limit(30)]
    return jsonify({'student': student or {}, 'records': records})

# ─────────────────────────────────────────────
#  API – Today's headcount (live refresh)
# ─────────────────────────────────────────────
@app.route('/api/headcount')
def api_headcount():
    today = date.today().isoformat()
    hc    = headcount_col.find_one({'date': today})
    morning_att = attendance_col.count_documents({'date': today, 'morning_present': 1})
    night_att   = attendance_col.count_documents({'date': today, 'night_present': 1})
    return jsonify({
        'date':          today,
        'morning_meals': hc['morning_count'] if hc else 0,
        'night_meals':   hc['night_count']   if hc else 0,
        'morning_att':   morning_att,
        'night_att':     night_att,
    })

# ─────────────────────────────────────────────
#  API – Self-registered students (for warden)
# ─────────────────────────────────────────────
@app.route('/api/new_students')
def api_new_students():
    rows = list(students_col.find(
        {'source': 'self_registered', 'is_active': True},
        {'_id': 0, 'password': 0}
    ).sort('_id', DESCENDING))
    return jsonify(rows)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
