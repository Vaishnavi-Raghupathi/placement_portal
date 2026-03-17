from flask import Flask, render_template, request, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# In-memory databases (for development - replace with real DB in production)
students_db = {}
companies_db = {}
drives_db = {}
applications_db = {}
admin_user = {'username': 'admin', 'password': generate_password_hash('admin123')}

# Helper functions
def get_next_id(db_dict):
    """Generate next ID for database records"""
    if not db_dict:
        return 1
    return max(db_dict.keys()) + 1

def check_blacklist(role, entity_id):
    """Check if user/company is blacklisted"""
    if role == 'student' and entity_id in students_db:
        return students_db[entity_id].get('is_blacklisted', False)
    elif role == 'company' and entity_id in companies_db:
        return companies_db[entity_id].get('is_blacklisted', False)
    return False

# Routes
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role = request.form.get('role')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if role == 'admin':
            if email == admin_user['username'] and check_password_hash(admin_user['password'], password):
                session['role'] = 'admin'
                session['name'] = 'Admin'
                session['id'] = 'admin'
                flash('logged in as admin', 'success')
                return redirect(url_for('admin_dashboard'))
            else:
                flash('invalid admin credentials', 'danger')
        
        elif role == 'student':
            for sid, student in students_db.items():
                if (student['email'] == email or student.get('username') == email) and check_password_hash(student['password'], password):
                    if student.get('is_blacklisted'):
                        flash('your account is blacklisted', 'danger')
                        return redirect(url_for('login'))
                    session['role'] = 'student'
                    session['id'] = sid
                    session['name'] = student['name']
                    flash(f"logged in as {student['name']}", 'success')
                    return redirect(url_for('student_dashboard'))
            flash('invalid student credentials', 'danger')
        
        elif role == 'company':
            for cid, company in companies_db.items():
                if company['email'] == email and check_password_hash(company['password'], password):
                    if company.get('approval_status') == 'rejected':
                        flash('your company registration was rejected', 'danger')
                        return redirect(url_for('login'))
                    if company.get('is_blacklisted'):
                        flash('your company is blacklisted', 'danger')
                        return redirect(url_for('login'))
                    if company.get('approval_status') == 'pending':
                        flash('your registration is pending admin approval', 'warning')
                        return redirect(url_for('login'))
                    session['role'] = 'company'
                    session['id'] = cid
                    session['name'] = company['company_name']
                    flash(f"logged in as {company['company_name']}", 'success')
                    return redirect(url_for('company_dashboard'))
            flash('invalid company credentials', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('logged out successfully', 'success')
    return redirect(url_for('home'))

@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        degree = request.form.get('degree')
        branch = request.form.get('branch')
        cgpa = request.form.get('cgpa')
        graduation_year = request.form.get('graduation_year')
        
        # Check if email already exists
        for student in students_db.values():
            if student['email'] == email:
                flash('email already registered', 'danger')
                return redirect(url_for('register_student'))
        
        student_id = get_next_id(students_db)
        students_db[student_id] = {
            'student_id': student_id,
            'name': name,
            'email': email,
            'password': generate_password_hash(password),
            'phone': phone,
            'degree': degree,
            'branch': branch,
            'cgpa': float(cgpa) if cgpa else None,
            'graduation_year': int(graduation_year) if graduation_year else None,
            'resume_filename': None,
            'is_blacklisted': False
        }
        flash('student registered successfully', 'success')
        return redirect(url_for('login'))
    
    return render_template('register_student.html')

@app.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if request.method == 'POST':
        company_name = request.form.get('company_name')
        email = request.form.get('email')
        password = request.form.get('password')
        hr_contact = request.form.get('hr_contact')
        website = request.form.get('website')
        description = request.form.get('description')
        
        # Check if email already exists
        for company in companies_db.values():
            if company['email'] == email:
                flash('email already registered', 'danger')
                return redirect(url_for('register_company'))
        
        company_id = get_next_id(companies_db)
        companies_db[company_id] = {
            'company_id': company_id,
            'company_name': company_name,
            'email': email,
            'password': generate_password_hash(password),
            'hr_contact': hr_contact,
            'website': website,
            'description': description,
            'approval_status': 'pending',
            'is_blacklisted': False
        }
        flash('company registered successfully, waiting for admin approval', 'success')
        return redirect(url_for('login'))
    
    return render_template('register_company.html')

# Admin Dashboard
@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    total_students = len(students_db)
    total_companies = len(companies_db)
    total_drives = len(drives_db)
    total_applications = len(applications_db)
    pending_companies = sum(1 for c in companies_db.values() if c.get('approval_status') == 'pending')
    pending_drives = sum(1 for d in drives_db.values() if d.get('status') == 'pending')
    
    return render_template('admin_dashboard.html',
                         total_students=total_students,
                         total_companies=total_companies,
                         total_drives=total_drives,
                         total_applications=total_applications,
                         pending_companies=pending_companies,
                         pending_drives=pending_drives)

@app.route('/admin/companies')
def admin_companies():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    search = request.args.get('search', '').lower()
    companies = list(companies_db.values())
    
    if search:
        companies = [c for c in companies if search in c['company_name'].lower() or search in c['email'].lower()]
    
    return render_template('admin_companies.html', companies=companies, search=search)

@app.route('/admin/students')
def admin_students():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    search = request.args.get('search', '').lower()
    students = list(students_db.values())
    
    if search:
        students = [s for s in students if search in s['name'].lower() or search in s['email'].lower()]
    
    return render_template('admin_students.html', students=students, search=search)

@app.route('/admin/drives')
def admin_drives():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    drives = []
    for drive in drives_db.values():
        company = companies_db.get(drive['company_id'])
        drives.append({
            **drive,
            'company_name': company['company_name'] if company else 'N/A'
        })
    
    return render_template('admin_drives.html', drives=drives)

@app.route('/admin/applications')
def admin_applications():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    applications = []
    for app_id, app in applications_db.items():
        student = students_db.get(app['student_id'])
        drive = drives_db.get(app['drive_id'])
        company = companies_db.get(drive['company_id']) if drive else None
        
        applications.append({
            'application_id': app_id,
            'student_name': student['name'] if student else 'N/A',
            'student_email': student['email'] if student else 'N/A',
            'company_name': company['company_name'] if company else 'N/A',
            'job_title': drive['job_title'] if drive else 'N/A',
            'applied_at': app.get('applied_at'),
            'status': app.get('status')
        })
    
    return render_template('admin_applications.html', applications=applications)

@app.route('/admin/company/<int:company_id>/<action>')
def company_action(company_id, action):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    if company_id not in companies_db:
        flash('company not found', 'danger')
        return redirect(url_for('admin_companies'))
    
    company = companies_db[company_id]
    
    if action == 'approve':
        company['approval_status'] = 'approved'
        flash(f"{company['company_name']} approved", 'success')
    elif action == 'reject':
        company['approval_status'] = 'rejected'
        flash(f"{company['company_name']} rejected", 'danger')
    elif action == 'blacklist':
        company['is_blacklisted'] = True
        flash(f"{company['company_name']} blacklisted", 'warning')
    elif action == 'unblacklist':
        company['is_blacklisted'] = False
        flash(f"{company['company_name']} unblacklisted", 'success')
    elif action == 'delete':
        del companies_db[company_id]
        flash('company deleted', 'success')
        return redirect(url_for('admin_companies'))
    
    return redirect(url_for('admin_companies'))

@app.route('/admin/student/<int:student_id>/<action>')
def student_action(student_id, action):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    if student_id not in students_db:
        flash('student not found', 'danger')
        return redirect(url_for('admin_students'))
    
    student = students_db[student_id]
    
    if action == 'blacklist':
        student['is_blacklisted'] = True
        flash(f"{student['name']} blacklisted", 'warning')
    elif action == 'unblacklist':
        student['is_blacklisted'] = False
        flash(f"{student['name']} unblacklisted", 'success')
    elif action == 'delete':
        del students_db[student_id]
        flash('student deleted', 'success')
        return redirect(url_for('admin_students'))
    
    return redirect(url_for('admin_students'))

@app.route('/admin/drive/<int:drive_id>/<action>')
def drive_action(drive_id, action):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    if drive_id not in drives_db:
        flash('drive not found', 'danger')
        return redirect(url_for('admin_drives'))
    
    drive = drives_db[drive_id]
    
    if action == 'approve':
        drive['status'] = 'approved'
        flash('drive approved', 'success')
    elif action == 'reject':
        drive['status'] = 'rejected'
        flash('drive rejected', 'danger')
    
    return redirect(url_for('admin_drives'))

# Company Routes
@app.route('/company/dashboard')
def company_dashboard():
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    company_id = session.get('id')
    company = companies_db.get(company_id)
    
    if not company:
        return redirect(url_for('login'))
    
    drives = []
    for drive_id, drive in drives_db.items():
        if drive['company_id'] == company_id:
            applicant_count = sum(1 for app in applications_db.values() if app['drive_id'] == drive_id)
            drives.append({
                **drive,
                'applicant_count': applicant_count
            })
    
    return render_template('company_dashboard.html', company=company, drives=drives)

@app.route('/company/create-drive', methods=['GET', 'POST'])
def create_drive():
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        job_title = request.form.get('job_title')
        job_description = request.form.get('job_description')
        eligibility = request.form.get('eligibility')
        package = request.form.get('package')
        location = request.form.get('location')
        deadline = request.form.get('deadline')
        
        drive_id = get_next_id(drives_db)
        drives_db[drive_id] = {
            'drive_id': drive_id,
            'company_id': session.get('id'),
            'job_title': job_title,
            'job_description': job_description,
            'eligibility': eligibility,
            'package': package,
            'location': location,
            'deadline': deadline,
            'status': 'pending',
            'created_at': datetime.now().isoformat()
        }
        flash('drive submitted for approval', 'success')
        return redirect(url_for('company_dashboard'))
    
    return render_template('create_drive.html')

@app.route('/company/edit-drive/<int:drive_id>', methods=['GET', 'POST'])
def edit_drive(drive_id):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    if drive_id not in drives_db:
        flash('drive not found', 'danger')
        return redirect(url_for('company_dashboard'))
    
    drive = drives_db[drive_id]
    
    if drive['company_id'] != session.get('id'):
        flash('unauthorized', 'danger')
        return redirect(url_for('company_dashboard'))
    
    if request.method == 'POST':
        drive['job_title'] = request.form.get('job_title')
        drive['job_description'] = request.form.get('job_description')
        drive['eligibility'] = request.form.get('eligibility')
        drive['package'] = request.form.get('package')
        drive['location'] = request.form.get('location')
        drive['deadline'] = request.form.get('deadline')
        
        flash('drive updated', 'success')
        return redirect(url_for('company_dashboard'))
    
    return render_template('edit_drive.html', drive=drive)

@app.route('/company/drive/<int:drive_id>/applicants')
def drive_applicants(drive_id):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    if drive_id not in drives_db:
        flash('drive not found', 'danger')
        return redirect(url_for('company_dashboard'))
    
    drive = drives_db[drive_id]
    
    if drive['company_id'] != session.get('id'):
        flash('unauthorized', 'danger')
        return redirect(url_for('company_dashboard'))
    
    applicants = []
    for app_id, app in applications_db.items():
        if app['drive_id'] == drive_id:
            student = students_db.get(app['student_id'])
            applicants.append({
                'application_id': app_id,
                'name': student['name'] if student else 'N/A',
                'email': student['email'] if student else 'N/A',
                'branch': student.get('branch'),
                'cgpa': student.get('cgpa'),
                'resume_filename': student.get('resume_filename'),
                'applied_at': app.get('applied_at'),
                'status': app.get('status')
            })
    
    return render_template('drive_applicants.html', drive=drive, applicants=applicants)

@app.route('/company/drive/<int:drive_id>/close')
def close_drive(drive_id):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    if drive_id not in drives_db:
        flash('drive not found', 'danger')
        return redirect(url_for('company_dashboard'))
    
    drive = drives_db[drive_id]
    
    if drive['company_id'] != session.get('id'):
        flash('unauthorized', 'danger')
        return redirect(url_for('company_dashboard'))
    
    drive['status'] = 'closed'
    flash('drive closed', 'success')
    return redirect(url_for('company_dashboard'))

@app.route('/company/drive/<int:drive_id>/delete')
def delete_drive(drive_id):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    if drive_id not in drives_db:
        flash('drive not found', 'danger')
        return redirect(url_for('company_dashboard'))
    
    drive = drives_db[drive_id]
    
    if drive['company_id'] != session.get('id'):
        flash('unauthorized', 'danger')
        return redirect(url_for('company_dashboard'))
    
    del drives_db[drive_id]
    flash('drive deleted', 'success')
    return redirect(url_for('company_dashboard'))

@app.route('/application/<int:application_id>/status/<new_status>')
def update_application_status(application_id, new_status):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    
    if application_id not in applications_db:
        flash('application not found', 'danger')
        return redirect(url_for('company_dashboard'))
    
    app = applications_db[application_id]
    drive = drives_db.get(app['drive_id'])
    
    if drive['company_id'] != session.get('id'):
        flash('unauthorized', 'danger')
        return redirect(url_for('company_dashboard'))
    
    if new_status in ['applied', 'shortlisted', 'selected', 'rejected']:
        app['status'] = new_status
        flash(f'application status updated to {new_status}', 'success')
    
    return redirect(url_for('drive_applicants', drive_id=app['drive_id']))

# Student Routes
@app.route('/student/dashboard')
def student_dashboard():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    
    student_id = session.get('id')
    student = students_db.get(student_id)
    
    if not student:
        return redirect(url_for('login'))
    
    # Get drives student hasn't applied to yet
    applied_drive_ids = {app['drive_id'] for app in applications_db.values() if app['student_id'] == student_id}
    
    drives = []
    for drive_id, drive in drives_db.items():
        if drive_id not in applied_drive_ids and drive['status'] == 'approved':
            company = companies_db.get(drive['company_id'])
            drives.append({
                **drive,
                'company_name': company['company_name'] if company else 'N/A'
            })
    
    # Get applications
    applications = []
    for app_id, app in applications_db.items():
        if app['student_id'] == student_id:
            drive = drives_db.get(app['drive_id'])
            company = companies_db.get(drive['company_id']) if drive else None
            applications.append({
                'application_id': app_id,
                'company_name': company['company_name'] if company else 'N/A',
                'job_title': drive['job_title'] if drive else 'N/A',
                'package': drive.get('package'),
                'applied_at': app.get('applied_at'),
                'status': app.get('status')
            })
    
    return render_template('student_dashboard.html', student=student, drives=drives, applications=applications)

@app.route('/student/apply/<int:drive_id>')
def apply_to_drive(drive_id):
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    
    student_id = session.get('id')
    
    if drive_id not in drives_db:
        flash('drive not found', 'danger')
        return redirect(url_for('student_dashboard'))
    
    # Check if already applied
    for app in applications_db.values():
        if app['student_id'] == student_id and app['drive_id'] == drive_id:
            flash('already applied to this drive', 'warning')
            return redirect(url_for('student_dashboard'))
    
    app_id = get_next_id(applications_db)
    applications_db[app_id] = {
        'application_id': app_id,
        'student_id': student_id,
        'drive_id': drive_id,
        'status': 'applied',
        'applied_at': datetime.now().isoformat()
    }
    flash('application submitted', 'success')
    return redirect(url_for('student_dashboard'))

@app.route('/student/edit-profile', methods=['GET', 'POST'])
def edit_student_profile():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    
    student_id = session.get('id')
    student = students_db.get(student_id)
    
    if not student:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        student['name'] = request.form.get('name')
        student['phone'] = request.form.get('phone')
        student['degree'] = request.form.get('degree')
        student['branch'] = request.form.get('branch')
        cgpa = request.form.get('cgpa')
        student['cgpa'] = float(cgpa) if cgpa else None
        graduation_year = request.form.get('graduation_year')
        student['graduation_year'] = int(graduation_year) if graduation_year else None
        
        # Handle resume upload
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename:
                filename = secure_filename(f"resume_{student_id}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                student['resume_filename'] = filename
        
        flash('profile updated', 'success')
        return redirect(url_for('student_dashboard'))
    
    return render_template('edit_profile.html', student=student)

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return render_template('home.html'), 404

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
