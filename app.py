import os
import json
from flask import Flask, render_template, redirect, url_for, flash, send_from_directory, abort
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from forms import RegisterForm, LoginForm, ActionForm
from models import db, User
from analysis.pipeline import run_full_pipeline, PipelineError, load_dataset

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__, instance_relative_config=True)

# Security: Load SECRET_KEY from environment variable (fallback generates a runtime key)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or os.urandom(24)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please sign in to access the ENV-01 Research Dashboard.'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.context_processor
def inject_global_forms():
    """Make CSRF-protected ActionForm available globally for navbar logout."""
    return dict(logout_form=ActionForm())

def load_or_generate_results():
    """Load saved pipeline JSON results, or generate them if not yet present."""
    json_path = os.path.join(BASE_DIR, 'outputs', 'tables', 'analysis_results.json')
    if not os.path.exists(json_path):
        return run_full_pipeline(BASE_DIR)
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)

# --- PUBLIC ROUTES ---
@app.route('/')
def home():
    return render_template(
        'home.html',
        student_name="Azumi C. Celo",
        student_id="TUPM-26-1941",
        section="BSECE 1D",
        topic_id="ENV-01"
    )

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    form = RegisterForm()
    if form.validate_on_submit():
        existing_user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if existing_user:
            flash("An account with this email is already registered.", "danger")
            return redirect(url_for('register'))
        hashed_pw = generate_password_hash(form.password.data)
        user = User(
            email=form.email.data.strip().lower(),
            password=hashed_pw,
            role=form.role.data
        )
        db.session.add(user)
        db.session.commit()
        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash("Signed in successfully. Welcome to the ENV-01 Analytics Portal.", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid email or password. Please try again.", "danger")
    return render_template('login.html', form=form)

@app.route('/logout', methods=['POST'])
@login_required
def logout():
    form = ActionForm()
    if form.validate_on_submit():
        user_email = current_user.email
        logout_user()
        return render_template('logout.html', user_email=user_email)
    abort(400)

# --- PROTECTED RESEARCH DASHBOARD & PIPELINE ROUTES ---
@app.route('/dashboard')
@login_required
def dashboard():
    action_form = ActionForm()
    try:
        results = load_or_generate_results()
    except PipelineError as pe:
        flash(f"Data Pipeline Error: {str(pe)}", "danger")
        results = None
    except Exception as e:
        flash(f"Unexpected Error loading dashboard: {str(e)}", "danger")
        results = None

    return render_template('dashboard.html', results=results, action_form=action_form)

@app.route('/run-pipeline', methods=['POST'])
@login_required
def run_pipeline_route():
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    try:
        run_full_pipeline(BASE_DIR)
        flash("Data pipeline refreshed! Statistics, static graphs, and animations have been regenerated.", "success")
    except PipelineError as pe:
        flash(f"Pipeline Execution Error: {str(pe)}", "danger")
    except Exception as e:
        flash(f"Unexpected Pipeline Failure: {str(e)}", "danger")
    return redirect(url_for('dashboard'))

@app.route('/simulate-error', methods=['POST'])
@login_required
def simulate_error():
    """Demonstrates graceful handling of a missing/corrupt dataset during live demo."""
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    try:
        load_dataset(os.path.join(BASE_DIR, 'data', 'missing_test_dataset.csv'))
    except PipelineError as pe:
        flash(f"Handled Dataset Error Successfully: {str(pe)}", "danger")
    return redirect(url_for('dashboard'))

@app.route('/outputs/static/<path:filename>')
@login_required
def serve_static_output(filename):
    static_out_dir = os.path.join(BASE_DIR, 'outputs', 'static')
    return send_from_directory(static_out_dir, filename)

@app.route('/outputs/animations/<path:filename>')
@login_required
def serve_animation_output(filename):
    anim_out_dir = os.path.join(BASE_DIR, 'outputs', 'animations')
    return send_from_directory(anim_out_dir, filename)

@app.route('/download/<file_type>')
@login_required
def download_output(file_type):
    tables_dir = os.path.join(BASE_DIR, 'outputs', 'tables')
    if file_type == 'csv':
        return send_from_directory(tables_dir, 'cleaned_aotizhongxin_2016.csv', as_attachment=True)
    elif file_type == 'json':
        return send_from_directory(tables_dir, 'analysis_results.json', as_attachment=True)
    abort(404)

# --- ERROR HANDLERS ---
@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(400)
def bad_request(e):
    flash("Invalid or expired security token (CSRF). Please try again.", "danger")
    return redirect(url_for('home'))

if __name__ == '__main__':
    os.makedirs(app.instance_path, exist_ok=True)
    with app.app_context():
        db.create_all()
    app.run(debug=True)