from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from flask import Flask
app = Flask(__name__)

@app.route('/')
def home():
    return "Home page working!"

app = Flask(__name__)
app.secret_key = 'replace-this-with-a-secret-key'

UPLOAD_FOLDER = 'uploads'
PLOTS_FOLDER = os.path.join('static', 'plots')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PLOTS_FOLDER, exist_ok=True)

# Demo credentials (for project/demo use only)
CREDENTIALS = {
    'admin@example.com': {'password': 'admin123', 'role': 'admin'},
    'user@example.com': {'password': 'user123', 'role': 'user'}
}

PASS_MARK = 35  # <-- pass mark as you requested

SUBJECTS = ['subject1', 'subject2', 'subject3', 'subject4']  # expected subjects in Excel

def read_uploaded_excel():
    path = os.path.join(UPLOAD_FOLDER, 'data.xlsx')
    if not os.path.exists(path):
        return None
    try:
        df = pd.read_excel(path, engine='openpyxl')
    except Exception as e:
        print("Error reading Excel:", e)
        return None
    # Normalize column names for robustness
    df.columns = [str(col).strip().lower().replace(' ', '') for col in df.columns]
    # Ensure expected subject columns exist; if missing, add as zeros
    for s in SUBJECTS:
        if s not in df.columns:
            df[s] = 0
    return df

def compute_class_stats(df):
    # Convert subject columns to numeric and fill NaN with 0
    for s in SUBJECTS:
        df[s] = pd.to_numeric(df.get(s, 0), errors='coerce').fillna(0)

    # total and average (across 4 subjects)
    df['total'] = df[SUBJECTS].sum(axis=1)
    df['average'] = df['total'] / len(SUBJECTS)

    # overall pass: all subjects >= PASS_MARK
    df['overall_pass'] = df[SUBJECTS].ge(PASS_MARK).all(axis=1)

    total_students = len(df)
    total_pass = int(df['overall_pass'].sum())
    percentage_pass = (total_pass / total_students * 100) if total_students > 0 else 0
    avg_pass_percent = (df['overall_pass'].mean() * 100) if total_students > 0 else 0

    subj_stats = {}
    for s in SUBJECTS:
        pass_count = int((df[s] >= PASS_MARK).sum())
        fail_count = int((df[s] < PASS_MARK).sum())
        avg_score = float(df[s].mean()) if total_students > 0 else 0.0
        subj_stats[s] = {'pass': pass_count, 'fail': fail_count, 'avg': round(avg_score, 2)}

    return {
        'df': df,
        'total_students': total_students,
        'total_pass': total_pass,
        'percentage_pass': round(percentage_pass, 2),
        'avg_pass_percent': round(avg_pass_percent, 2),
        'subj_stats': subj_stats
    }

def grade_from_percentage(p):
    # Simple grade mapping; adjust if needed
    if p >= 90:
        return 'A+'
    if p >= 80:
        return 'A'
    if p >= 70:
        return 'B+'
    if p >= 60:
        return 'B'
    if p >= 50:
        return 'C'
    if p >= PASS_MARK:
        return 'D'
    return 'F'

def make_plots(stats):
    df = stats['df']
    plot_files = []

    
    # 2) Pass vs Fail per subject (bar grouped)
    subjects = SUBJECTS
    pass_counts = [stats['subj_stats'][s]['pass'] for s in subjects]
    fail_counts = [stats['subj_stats'][s]['fail'] for s in subjects]

    x = range(len(subjects))
    plt.figure()
    plt.bar([i - 0.2 for i in x], pass_counts, width=0.4, label='Pass')
    plt.bar([i + 0.2 for i in x], fail_counts, width=0.4, label='Fail')
    plt.xticks(x, subjects)
    plt.title('Pass vs Fail per Subject')
    plt.ylabel('Number of Students')
    plt.legend()
    p2 = os.path.join(PLOTS_FOLDER, 'pass_fail_subjects.png')
    plt.tight_layout()
    plt.savefig(p2)
    plt.close()
    plot_files.append('plots/pass_fail_subjects.png')

   
    return plot_files

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        user = CREDENTIALS.get(email)
        if user and user['password'] == password:
            session['email'] = email
            session['role'] = user['role']
            flash('Logged in successfully.', 'success')
            if user['role'] == 'admin':
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('user'))
        else:
            flash('Invalid credentials. Use admin@example.com/admin123 or user@example.com/user123 for demo.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if session.get('role') != 'admin':
        flash('Please login as admin.', 'warning')
        return redirect(url_for('login'))
    uploaded = os.path.exists(os.path.join(UPLOAD_FOLDER, 'data.xlsx'))
    return render_template('admin.html', uploaded=uploaded)



@app.route('/upload_excel', methods=['POST'])
def upload_excel():
    if session.get('role') != 'admin':
        flash('Please login as admin.', 'warning')
        return redirect(url_for('login'))
    file = request.files.get('excel')
    if not file:
        flash('No file selected.', 'warning')
        return redirect(url_for('admin'))
    save_path = os.path.join(UPLOAD_FOLDER, 'data.xlsx')
    file.save(save_path)
    flash('Excel uploaded successfully.', 'success')
    return redirect(url_for('admin'))

@app.route('/view_performance')
def view_performance():
    if session.get('role') != 'admin':
        flash('Please login as admin.', 'warning')
        return redirect(url_for('login'))
    df = read_uploaded_excel()
    if df is None:
        flash('No valid uploaded Excel found. Upload first.', 'danger')
        return redirect(url_for('admin'))
    stats = compute_class_stats(df)
    plots = make_plots(stats)
    return render_template('admin_view.html', stats=stats, plots=plots, pass_mark=PASS_MARK, subjects=SUBJECTS)

@app.route('/user', methods=['GET', 'POST'])
def user():
    if session.get('role') not in ['user', 'admin']:
        flash('Please login as user.', 'warning')
        return redirect(url_for('login'))
    return render_template('user.html', subjects=SUBJECTS)

@app.route('/user_result', methods=['POST'])
def user_result():
    name = request.form.get('name', '').strip()
    usn = request.form.get('usn', '').strip()

    # read subject inputs (could be empty)
    subject_inputs = {}
    for s in SUBJECTS:
        val = request.form.get(s)
        subject_inputs[s] = val.strip() if val else ''

    df = read_uploaded_excel()
    found = None
    if df is not None:
        # match by name OR usn (case-insensitive)
        mask_name = df.get('name', pd.Series(['']*len(df))).astype(str).str.strip().str.lower() == name.lower() if name else pd.Series([False]*len(df))
        mask_usn = df.get('usn', pd.Series(['']*len(df))).astype(str).str.strip().str.lower() == usn.lower() if usn else pd.Series([False]*len(df))
        mask = mask_name | mask_usn
        matches = df[mask]
        if not matches.empty:
            row = matches.iloc[0]
            found = {'name': row.get('name', 'N/A'), 'usn': row.get('usn', 'N/A')}
            for s in SUBJECTS:
                found[s] = float(row.get(s, 0))
    # If not found, use any manual inputs provided (or zeros)
    if found is None:
        found = {'name': name or 'N/A', 'usn': usn or 'N/A'}
        for s in SUBJECTS:
            try:
                found[s] = float(subject_inputs.get(s)) if subject_inputs.get(s) != '' else 0.0
            except:
                found[s] = 0.0

    # prepare subjects list
    subjects_list = []
    for s in SUBJECTS:
        marks = round(float(found.get(s, 0)), 2)
        status = 'Pass' if marks >= PASS_MARK else 'Fail'
        subjects_list.append({'name': s, 'marks': marks, 'status': status})

    total = sum(item['marks'] for item in subjects_list)
    average = total / len(subjects_list) if len(subjects_list) > 0 else 0
    # assuming each subject is out of 100
    percentage = (total / (len(subjects_list) * 100)) * 100
    grade = grade_from_percentage(percentage)

    return render_template('user_result.html',
                           student={'name': found['name'], 'usn': found['usn']},
                           subjects=subjects_list,
                           total=round(total, 2),
                           average=round(average, 2),
                           percentage=round(percentage, 2),
                           grade=grade,
                           pass_mark=PASS_MARK)

@app.route('/download_excel')
def download_excel():
    if session.get('role') != 'admin':
        flash('Please login as admin.', 'warning')
        return redirect(url_for('login'))
    path = os.path.join(UPLOAD_FOLDER, 'data.xlsx')
    if not os.path.exists(path):
        flash('No uploaded file found', 'warning')
        return redirect(url_for('admin'))
    return send_from_directory(UPLOAD_FOLDER, 'data.xlsx', as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)