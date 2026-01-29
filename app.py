# Flask App Structure with Templates and Static Files

# File: app.py
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required,current_user
from flask import Flask, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime,timezone
import uuid
from flask_migrate import Migrate
from itertools import chain
import re
from markupsafe import Markup
from datetime import datetime
import pytz
from sqlalchemy.types import JSON
from sqlalchemy.dialects.sqlite import JSON 

app = Flask(__name__)
app.secret_key = 'secretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///dashboard.db'
db = SQLAlchemy(app)
# After initializing db
migrate = Migrate(app, db)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # your login route name

import os
from werkzeug.utils import secure_filename

# Ensure the uploads/ directory exists
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

@app.template_filter('highlight')
def highlight(text, search):
    if not search:
        return text
    # Escape regex special chars from search
    pattern = re.escape(search)
    regex = re.compile(f"({pattern})", re.IGNORECASE)
    highlighted = regex.sub(r'<span class="highlight">\1</span>', text)
    return Markup(highlighted)



# ------------------ MODELS ------------------

# Your models here



# association table
ticket_assignees = db.Table('ticket_assignees',
    db.Column('ticket_id', db.Integer, db.ForeignKey('ticket.id'), primary_key=True),
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True)
)

class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_no = db.Column(db.String(50), unique=True, default=lambda: str(uuid.uuid4())[:8])
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='New')
    severity = db.Column(db.String(10))
    ticket_type = db.Column(db.String(20)) 
    requested_by = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(pytz.timezone('Asia/Kolkata')))
    attachment = db.Column(db.JSON,default=[])  # uploaded filename
    link = db.Column(db.JSON,default=[])

    # many-to-many relation
    assigned_users = db.relationship(
        'User',
        secondary=ticket_assignees,
        back_populates='tickets_assigned'
    )

    # relationships
    comments = db.relationship("TicketComment", back_populates="ticket", cascade="all, delete-orphan")
    change_logs = db.relationship("TicketChangeLog", back_populates="ticket", cascade="all, delete-orphan")
    tasks = db.relationship("Task", back_populates="ticket", cascade="all, delete-orphan")


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100))
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default='admin')

    # relationships
    change_logs = db.relationship("TicketChangeLog", back_populates="user", lazy=True)
    ticket_comments = db.relationship("TicketComment", back_populates="user", lazy=True)
    created_tasks = db.relationship("Task", back_populates="created_by", lazy=True)

    # reverse side of assigned tickets
    tickets_assigned = db.relationship(
        'Ticket',
        secondary=ticket_assignees,
        back_populates='assigned_users'
    )

    def __repr__(self):
        return f'<User {self.username}>'


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.Text, nullable=False)
    ticket_id = db.Column(db.Integer, db.ForeignKey('ticket.id'), nullable=False)
    time_spent = db.Column(db.Integer)
    tool_used = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_by = db.relationship('User', back_populates='created_tasks')

    ticket = db.relationship('Ticket', back_populates='tasks')


class TicketComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey('ticket.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comment = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="ticket_comments")
    ticket = db.relationship("Ticket", back_populates="comments")


class TicketChangeLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey('ticket.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    field = db.Column(db.String(50), nullable=False)  # e.g., status, assigned_to, description
    old_value = db.Column(db.Text, nullable=True)
    new_value = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    ticket = db.relationship("Ticket", back_populates="change_logs")
    user = db.relationship("User", back_populates="change_logs")


class ArchivedTicket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_ticket_id = db.Column(db.Integer)
    ticket_no = db.Column(db.String(50))
    title = db.Column(db.String(100))
    description = db.Column(db.Text)
    status = db.Column(db.String(50))
    severity = db.Column(db.String(10))
    created_at = db.Column(db.DateTime)
    archived_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


# ------------------ ROUTES ------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

from werkzeug.security import generate_password_hash

@app.route('/create_user', methods=['GET', 'POST'])
def create_user():
    if current_user.role != 'admin':
        flash("Unauthorized access.", "danger")
        return redirect(url_for('home'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form.get('role', 'user')  # default to user

        # Check if username already exists
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            error = "Username already exists."
            return render_template('create_user.html', error=error)

        # ✅ Hash the password before saving
        hashed_password = generate_password_hash(password)

        new_user = User(username=username, password=hashed_password, role=role)
        db.session.add(new_user)
        db.session.commit()

        flash(f"User {username} created with role {role}.", "success")
        return redirect(url_for('list_users'))

    return render_template('create_user.html', error=None)


@app.route('/users', methods=['GET'])
def list_users():
    if current_user.role != 'admin':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    # Get search string from query parameters
    search_user = request.args.get('User', '').strip()

    if search_user:
        # Filter users containing the search string (case-insensitive)
        users = User.query.filter(User.username.ilike(f"%{search_user}%")).all()
    else:
        users = User.query.all()

    return render_template('users.html', users=users, search_user=search_user)





DEFAULT_ADMIN_USERNAME = "admin" 
@app.route('/')
@login_required
def home():
    users = None  # Default: no users for non-admins

    # Ticket counts
    if current_user.role == 'admin':
        users = User.query.all()
        # Admin sees all tickets
        open_count = Ticket.query.filter(Ticket.status.in_(['New', 'In Progress', 'On Hold'])).count()
        closed_count = Ticket.query.filter_by(status='Closed').count()

        # Tasks by user (for chart)
        task_data = (
            db.session.query(User.username, db.func.count(Task.id))
            .join(Task, Task.created_by_id == User.id)
            .group_by(User.username)
            .all()
        )
        task_labels = [row[0] for row in task_data]
        task_values = [row[1] for row in task_data]

    else:
        # Non-admin users see only their tickets
        open_count = Ticket.query.filter(
            Ticket.status.in_(['New', 'In Progress', 'On Hold']),
            Ticket.requested_by == current_user.username
        ).count()
        closed_count = Ticket.query.filter(
            Ticket.status == 'Closed',
            Ticket.requested_by == current_user.username
        ).count()

        # Only this user's tasks
        task_count = Task.query.filter_by(created_by_id=current_user.id).count()
        task_labels = [current_user.username]
        task_values = [task_count]

    return render_template(
        'dashboard.html',
        users=users,
        default_admin=DEFAULT_ADMIN_USERNAME,
        open_count=open_count,
        closed_count=closed_count,
        task_labels=task_labels,
        task_values=task_values
    )






from flask_login import login_user

from werkzeug.security import check_password_hash

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()

        if not user:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))

        stored_pw = user.password or ''
        ok = False

        # Case 1: hashed password
        if _seems_hashed(stored_pw):
            ok = check_password_hash(stored_pw, password)

        # Case 2: fallback to plaintext (legacy accounts)
        if not ok and stored_pw == password:
            ok = True
            # Auto-fix: hash this plaintext password
            try:
                user.password = generate_password_hash(password)
                db.session.commit()
            except Exception as e:
                app.logger.error(f"Failed to auto-hash plaintext password for {user.username}: {e}")

        if ok:
            login_user(user)
            return redirect(url_for('home'))
        else:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))

    return render_template('login.html')


from flask_login import logout_user

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/users/delete/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if current_user.role!= 'admin':
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('home'))

    user = User.query.get_or_404(user_id)
    if user.username == current_user.username:
        flash('You cannot delete yourself.', 'warning')
        return redirect(url_for('home'))
    
    if user.username == DEFAULT_ADMIN_USERNAME:
        flash('You cannot delete the default admin.', 'danger')
        return redirect(url_for('home'))

    db.session.delete(user)
    db.session.commit()
    flash(f'User {user.username} deleted successfully.', 'success')
    return redirect(url_for('home'))

from flask_mail import Mail, Message
import random

mail = Mail(app)

from twilio.rest import Client  # if using Twilio for SMS

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        username = request.form['username']
        method = request.form['method']  # email or sms

        user = User.query.filter_by(username=username).first()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('forgot_password'))

        # Generate OTP
        otp = random.randint(100000, 999999)
        session['reset_otp'] = otp
        session['reset_user'] = user.id

        if method == "email":
            # Send OTP via Email (to user + your Gmail)
            msg = Message("Your OTP Code",
                          sender="yourmail@example.com",
                          recipients=[user.email, "avadaequare@gmail.com"])  
            msg.body = f"Your OTP code is {otp}. It will expire in 10 minutes."
            mail.send(msg)
            flash("OTP has been sent to your registered email.", "info")

        elif method == "sms":
            # Send OTP via SMS (Twilio example)
            account_sid = "your_twilio_sid"
            auth_token = "your_twilio_auth_token"
            client = Client(account_sid, auth_token)

            client.messages.create(
                body=f"Your OTP code is {otp}. It will expire in 10 minutes.",
                from_="+1234567890",   # your Twilio phone number
                to=user.phone_number   # registered phone from DB
            )
            flash("OTP has been sent to your registered mobile number.", "info")

        return redirect(url_for('verify_otp'))

    return render_template('forgot_password.html')

@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if request.method == 'POST':
        entered_otp = request.form['otp']
        if str(session.get('reset_otp')) == entered_otp:
            flash("OTP verified successfully. Please set a new password.", "success")
            return redirect(url_for('reset_password'))
        else:
            flash("Invalid OTP.", "danger")
            return redirect(url_for('verify_otp'))

    return render_template('verify_otp.html')

from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash

def _seems_hashed(s: str) -> bool:
    """Rudimentary check whether `s` looks like a password hash generated by werkzeug/bcrypt/argon2 etc."""
    if not s:
        return False
    s = str(s)
    # common signs of hashed strings: werkzeug -> "pbkdf2:sha256:...", bcrypt -> "$2b$...", argon2 -> "argon2..."
    if s.startswith("pbkdf2:") or s.startswith("$2a$") or s.startswith("$2b$") or s.startswith("$2y$") or s.startswith("argon2") or ":" in s and len(s) > 40:
        return True
    return False

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    message = None
    message_type = None  # success, danger, warning

    if request.method == 'POST':
        current_password = request.form.get('current_password', '') or ''
        new_password = request.form.get('new_password', '') or ''
        confirm_password = request.form.get('confirm_password', '') or ''

        # Debug logging (safe: do not log full hash)
        stored_pw = current_user.password or ''
        app.logger.debug(f"[pw-change] user_id={current_user.get_id()} username={getattr(current_user, 'username', None)}")
        app.logger.debug(f"[pw-change] stored_pw_type={type(stored_pw).__name__} len={len(stored_pw)} preview={stored_pw[:10]}...")

        # 1) Verify current password
        ok = False
        if _seems_hashed(stored_pw):
            ok = check_password_hash(stored_pw, current_password)
            app.logger.debug(f"[pw-change] check_password_hash result: {ok}")
        else:
            # stored value doesn't look hashed: try direct comparison (likely a legacy mistake)
            app.logger.warning("[pw-change] Stored password does not look like a hash. Trying plaintext match as fallback.")
            if stored_pw == current_password:
                ok = True
                # auto-fix: re-hash and store the current stored plaintext as a proper hash
                try:
                    current_user.password = generate_password_hash(current_password)
                    db.session.commit()
                    app.logger.info("[pw-change] Re-hashed and updated plaintext password for user %s", current_user.username)
                except Exception as e:
                    app.logger.exception("[pw-change] Failed to re-hash plaintext password: %s", e)

        if not ok:
            message = '❌ Current password is incorrect.'
            message_type = 'danger'
            return render_template('change_password.html', message=message, message_type=message_type)

        # 2) Confirm the new password matches
        if new_password != confirm_password:
            message = '⚠️ New password and Confirm password do not match.'
            message_type = 'warning'
            return render_template('change_password.html', message=message, message_type=message_type)

        # 3) Prevent reusing the same password
        #   check against the (possibly newly hashed) current_user.password
        if check_password_hash(current_user.password, new_password):
            message = '⚠️ New password cannot be the same as the current password.'
            message_type = 'warning'
            return render_template('change_password.html', message=message, message_type=message_type)

        # 4) Save new password (hashed)
        try:
            current_user.password = generate_password_hash(new_password)
            db.session.commit()
            # Good practice: log out and ask user to re-login
            logout_user()
            message = '✅ Password changed successfully! Please log in again.'
            message_type = 'success'
            return render_template('change_password.html', message=message, message_type=message_type)
        except Exception as e:
            app.logger.exception("[pw-change] Failed to save new password: %s", e)
            message = '❌ Failed to change password due to server error.'
            message_type = 'danger'
            return render_template('change_password.html', message=message, message_type=message_type)

    # GET: render form (message will be None)
    return render_template('change_password.html', message=message, message_type=message_type)



@app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)

    if request.method == 'POST':
        new_username = request.form['username']
        new_role = request.form['role']

        # update values
        user.username = new_username
        user.role = new_role
        db.session.commit()

        flash(f"User '{user.username}' updated successfully!", "success")
        return redirect(url_for('list_users'))  # redirect back to user list page

    return render_template('edit_user.html', user=user)



from flask_login import current_user

from flask_login import login_required, current_user

@app.route('/tasks/')
@app.route('/tasks', methods=['GET', 'POST'])
@login_required
def list_tasks():
    selected_user_id = request.args.get('user_id')

    if current_user.role == 'admin':
        users = User.query.all()

        if selected_user_id:
            tasks = Task.query.filter_by(created_by_id=selected_user_id).all()
        else:
            tasks = Task.query.all()

        return render_template('tasks.html', tasks=tasks, users=users, selected_user_id=selected_user_id)
    
    else:
        # Normal user: only see their own tasks
        tasks = Task.query.filter_by(created_by_id=current_user.id).all()
        return render_template('tasks.html', tasks=tasks, users=None)

# Add login_required to ensure only logged-in users can access this
@app.route('/tasks/create', methods=['GET', 'POST'])
@login_required
def create_task():
    open_tickets = Ticket.query.filter(Ticket.status != 'Closed').all()

    if request.method == 'POST':
        description = request.form['description']
        ticket_id = request.form['ticket_id']
        time_spent = request.form['time_spent']
        tool_used = request.form['tool_used']
        try:
            # Validate and convert to float
            time_spent = float(request.form['time_spent'])

            # Optional: You can check for negative numbers
            if time_spent < 0:
                raise ValueError("Time spent must be non-negative.")

        except ValueError:
            flash("Please enter a valid number for time spent.", "danger")
            return render_template('create_task.html', tickets=open_tickets)
        #  Include created_by_id from current_user.id
        task = Task(
            description=description,
            ticket_id=ticket_id,
            time_spent=time_spent,
            tool_used=tool_used,
            created_by_id=current_user.id
        )

        db.session.add(task)
        db.session.commit()
        return redirect(url_for('list_tasks'))

    return render_template('create_task.html', tickets=open_tickets)

@app.route("/task/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)

    # Optional: check permissions (admin or creator only)
    if current_user.role != "admin" and task.created_by_id != current_user.id:
        flash("You are not authorized to delete this task.", "danger")
        return redirect(url_for("list_tasks"))

    db.session.delete(task)
    db.session.commit()

    flash("Task deleted successfully!", "success")
    return redirect(url_for("list_tasks"))

@app.route('/tasks/<int:task_id>', methods=['GET', 'POST'])
@login_required
def view_task(task_id):
    task = Task.query.get_or_404(task_id)
    tickets = Ticket.query.filter(Ticket.status != 'Closed').all()

    if request.method == 'POST':
        task.description = request.form['description']
        task.ticket_id = request.form['ticket_id']
        task.time_spent = request.form['time_spent']
        task.tool_used = request.form['tool_used']
        db.session.commit()
        flash("Task updated successfully", "success")
        return redirect(url_for('list_tasks'))

    return render_template('view_task.html', task=task, tickets=tickets)

import random
import string

def generate_ticket_number():
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"SR{random_part}"



from flask_login import current_user, login_required
from flask import redirect, url_for, flash



@app.route('/tickets')
def list_tickets():
    if not current_user.is_authenticated:
        flash('Please log in to view tickets.', 'danger')
        return redirect(url_for('login'))

    selected_user_id = request.args.get('user', type=int)
    selected_status = request.args.get('status', default='open')
    ticket_no = request.args.get('ticket_no', type=str)  # <-- new input for searching by ticket number

    query = Ticket.query

    # --- Role-based ticket visibility ---
    if current_user.role == 'admin':
        if selected_user_id:
            query = query.filter(Ticket.assigned_users.any(id=selected_user_id))
    else:
        # Non-admin → only their own tickets
        query = query.filter(
            (Ticket.requested_by == current_user.id) |
            (Ticket.assigned_users.any(id=current_user.id))
        )

    # --- Status filter ---
    if selected_status == 'open':
        query = query.filter(Ticket.status.in_(['New', 'In Progress', 'On Hold']))
    elif selected_status == 'closed':
        query = query.filter(Ticket.status == 'Closed')

    # --- Ticket number search ---
    if ticket_no:
        query = query.filter(Ticket.ticket_no.ilike(f"%{ticket_no}%"))

    tickets = query.all()

    # Only admins see list of users for filtering
    users = User.query.all() if current_user.role == 'admin' else []

    return render_template(
        'tickets.html',
        tickets=tickets,
        users=users,
        selected_user_id=selected_user_id,
        current_user_role=current_user.role,
        selected_status=selected_status,
        ticket_no=ticket_no   # <-- pass to template for form prefill
    )



from flask import send_from_directory

@app.route('/uploads/<filename>')
@login_required
def download_file(filename):
    # Make sure your uploads folder exists
    uploads_dir = os.path.join(app.root_path, 'uploads')
    return send_from_directory(directory=uploads_dir, path=filename, as_attachment=True)

import os
from flask import request, redirect, render_template, url_for, flash
from werkzeug.utils import secure_filename
import json

# ---------------------------- CREATE TICKET ----------------------------
@app.route('/create_ticket', methods=['GET', 'POST'])
@login_required
def create_ticket():
    users = User.query.all()

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        status = request.form.get('status', 'New')
        severity = request.form.get('severity')
        ticket_type = request.form.get('ticket_type')
        assigned_to_ids = request.form.getlist('assigned_to')
        requested_by = current_user.username
        created_at = datetime.now(timezone.utc)
        ticket_no = request.form['ticket_no']

        # Handle file uploads
        saved_files = []
        for f in request.files.getlist("attachments"):
            if f and f.filename:
                filename = secure_filename(f.filename)
                f.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                saved_files.append(filename)

        # Merge with hidden uploaded_files JSON
        import json
        hidden_files = request.form.get("uploaded_files")
        if hidden_files:
            try:
                saved_files.extend(json.loads(hidden_files))
            except:
                pass

        # Handle links
        links = []
        hidden_links = request.form.get("submitted_links")
        if hidden_links:
            try:
                links.extend(json.loads(hidden_links))
            except:
                pass

        # Assigned users
        assigned_to_ids = [int(uid) for uid in assigned_to_ids]
        assigned_users = User.query.filter(User.id.in_(assigned_to_ids)).all()

        # Save as Python lists → SQLAlchemy JSON will handle serialization
        ticket = Ticket(
            title=title,
            description=description,
            status=status,
            severity=severity,
            ticket_type=ticket_type,
            assigned_users=assigned_users,
            requested_by=requested_by,
            created_at=created_at,
            ticket_no=ticket_no,
            attachment=list(set(saved_files)),
            link=list(set(links))
        )

        db.session.add(ticket)
        db.session.commit()

        # Log creation
        log = TicketChangeLog(
            ticket_id=ticket.id,
            user_id=current_user.id,
            field="Created",
            old_value=None,
            new_value="Ticket Created"
        )
        db.session.add(log)
        db.session.commit()

        flash("Ticket created successfully!", "success")
        return redirect(url_for('list_tickets'))

    ticket_no = generate_ticket_number()
    return render_template('create_ticket.html', users=users, ticket_no=ticket_no)



@app.route('/update_ticket/<int:id>', methods=['POST'])
def update_ticket(id):
    ticket = Ticket.query.get_or_404(id)
    new_status = request.form['status']
    ticket.status = new_status
    db.session.commit()
    return redirect('/tickets')

from itertools import chain
from flask_login import current_user

def handle_ticket_update(ticket, form):
    """Handles both ticket updates and comments for reuse in detail/edit routes."""
    updated_fields = {}

    # Case 1: new comment
    if 'comment' in form:
        new_comment = form.get('comment')
        if new_comment:
            comment = TicketComment(
                comment=new_comment,
                ticket_id=ticket.id,
                user_id=current_user.id
            )
            db.session.add(comment)
            db.session.commit()
            flash("Comment added successfully!", "success")
        return True  # indicate handled

    # Case 2: field updates
    new_status = form.get('status')
    new_severity = form.get('severity')
    new_assigned_to = form.get('assigned_users')
    new_description = form.get('description')

    if new_status and new_status != ticket.status:
        updated_fields['status'] = (ticket.status, new_status)
        ticket.status = new_status

    if new_severity and new_severity != ticket.severity:
        updated_fields['severity'] = (ticket.severity, new_severity)
        ticket.severity = new_severity

    if new_assigned_to:
        if not isinstance(new_assigned_to, list):
            new_assigned_to = [new_assigned_to]

        new_user_ids = [int(uid) for uid in new_assigned_to]
        current_user_ids = [u.id for u in ticket.assigned_users]

        if set(current_user_ids) != set(new_user_ids):
            updated_fields['assigned_users'] = (current_user_ids, new_user_ids)
            users = User.query.filter(User.id.in_(new_user_ids)).all()
            ticket.assigned_users = users

    if new_description and new_description != ticket.description:
        updated_fields['description'] = (ticket.description, new_description)
        ticket.description = new_description

    # Save ticket changes
    db.session.commit()

    # Create logs
    for field, (old, new) in updated_fields.items():
        log = TicketChangeLog(
            ticket_id=ticket.id,
            field=field,
            old_value=str(old),
            new_value=str(new),
            user_id=current_user.id if current_user.is_authenticated else None
        )
        db.session.add(log)

    if updated_fields:
        db.session.commit()
        flash("Ticket updated successfully!", "success")

    return bool(updated_fields)


import os
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
from flask_login import login_required, current_user
from datetime import datetime


app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# ---------------------------- TICKET DETAIL ----------------------------
@app.route("/ticket/<int:ticket_id>", methods=["GET", "POST"])
@login_required
def ticket_detail(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)

    if request.method == "POST":
        old_title = ticket.title
        old_status = ticket.status
        old_description = ticket.description
        old_severity = ticket.severity

        # Update basic fields
        ticket.title = request.form.get("title")
        ticket.status = request.form.get("status")
        ticket.description = request.form.get("description")
        ticket.severity = request.form.get("severity")

        # Handle Assigned Users
        assigned_user_ids = request.form.getlist("assigned_users")
        ticket.assigned_users = User.query.filter(User.id.in_(assigned_user_ids)).all()

        # Handle File Uploads
        existing_files = ticket.attachment or []
        new_files = []
        for f in request.files.getlist("attachments"):
            if f and f.filename:
                filename = secure_filename(f.filename)
                f.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                new_files.append(filename)

        
        if new_files:
            ticket.attachment = list(set((ticket.attachment or []) + new_files))

        # Handle Links
        new_links = request.form.getlist("link")
        if new_links:
            ticket.link = list(set((ticket.link or []) + new_links))


        # Save Comment (if any)
        if "comment" in request.form and request.form["comment"].strip():
            comment = TicketComment(
                ticket_id=ticket.id,
                user_id=current_user.id,
                comment=request.form["comment"].strip()
            )
            db.session.add(comment)

        # Save Change Logs
        if old_status != ticket.status:
            db.session.add(TicketChangeLog(
                ticket_id=ticket.id,
                user_id=current_user.id,
                field="status",
                old_value=old_status,
                new_value=ticket.status
            ))
        if old_title != ticket.title:
            db.session.add(TicketChangeLog(
                ticket_id=ticket.id,
                user_id=current_user.id,
                field="title",
                old_value=old_title,
                new_value=ticket.title
            ))
        if old_description != ticket.description:
            db.session.add(TicketChangeLog(
                ticket_id=ticket.id,
                user_id=current_user.id,
                field="description",
                old_value=old_description,
                new_value=ticket.description
            ))
        if old_severity != ticket.severity:
            db.session.add(TicketChangeLog(
                ticket_id=ticket.id,
                user_id=current_user.id,
                field="severity",
                old_value=old_severity,
                new_value=ticket.severity
            ))

        db.session.commit()
        flash("Ticket updated successfully!", "success")
        return redirect(url_for("ticket_detail", ticket_id=ticket.id))

    # GET → render details
    activities = sorted(
        chain(ticket.comments, ticket.change_logs),
        key=lambda x: x.timestamp,
        reverse=True,
    )

    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        users=User.query.all(),
        activities=activities
    )


@app.route("/delete_ticket/<int:ticket_id>", methods=["POST"])
@login_required
def delete_ticket(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)

    # Archive before deleting
    archive = ArchivedTicket(
        original_ticket_id=ticket.id,
        ticket_no=ticket.ticket_no,
        title=ticket.title,
        description=ticket.description,
        status=ticket.status,
        severity=ticket.severity,
        created_at=ticket.created_at
    )
    db.session.add(archive)

    db.session.delete(ticket)
    db.session.commit()
    flash("Ticket archived and deleted successfully.", "success")
    return redirect(url_for("list_tickets"))






# ------------------ MAIN ------------------
from werkzeug.security import generate_password_hash

DEFAULT_ADMIN_USERNAME = "admin"

if __name__ == "__main__":
    # make sure everything runs inside app context
    with app.app_context():
        db.create_all()

        # Auto-create admin user if it doesn't exist
        admin = User.query.filter_by(username=DEFAULT_ADMIN_USERNAME).first()
        if not admin:
            admin_user = User(
                username=DEFAULT_ADMIN_USERNAME,
                full_name="Administrator",
                password=generate_password_hash("admin1234"),
                role="admin"
            )
            db.session.add(admin_user)
            db.session.commit()
            print("Admin user created: admin / admin1234")
        else:
            print("Admin user already exists.")

        # Print all registered routes
        print("\nAll registered routes:")
        for rule in app.url_map.iter_rules():
            print(f"{rule.endpoint}: {rule}")

    app.run(debug=True)



# ------------------ Folder Structure ------------------
# task_manager/
# ├── app.py
# ├── dashboard.db
# ├── venv/
# ├── static/
# │   ├── css/
# │   │   └── styles.css
# │   ├── js/
# │   │   └── main.js
# │   └── images/
# │       ├── logo.png
# │       └── user-avatar.png
# └── templates/
#     ├── login.html
#     ├── dashboard.html
#     ├── tasks.html
#     └── tickets.html

# ------------------ Static Files ------------------
# static/css/styles.css
# body {
#   background-color: #121212;
#   color: #ffffff;
# }
# a {
#   color: #cccccc;
# }
# a:hover {
#   color: #ffffff;
#   text-decoration: none;
# }

# static/js/main.js
# console.log("Dashboard script loaded.");

# static/images/
# logo.png - (example: a small brand logo)
# user-avatar.png - (example: placeholder avatar image)
