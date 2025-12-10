from flask import Flask, render_template, redirect, url_for, request, session
import random
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from itsdangerous import URLSafeTimedSerializer, SignatureExpired
from database import db
import bcrypt

app = Flask(__name__)
app.secret_key = 'notes@22'

# Serializer for tokens
s = URLSafeTimedSerializer(app.secret_key)

# SMTP Credentials
SMTP_EMAIL = "vlmgopal2004@gmail.com"
SMTP_PASSWORD = "pmov boit agrr hkba"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

# ---------------------------
# EMAIL FUNCTION USING SMTP
# ---------------------------
def send_email(subject, receiver_email, body):
    try:
        msg = MIMEMultipart()
        msg["From"] = SMTP_EMAIL
        msg["To"] = receiver_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_EMAIL, SMTP_PASSWORD)
        server.sendmail(SMTP_EMAIL, receiver_email, msg.as_string())
        server.quit()
        return True

    except Exception as e:
        print("Email Error:", e)
        return False

# ---------------------------
# OTP GENERATION AND SENDING
# ---------------------------
def generate_otp():
    return str(random.randint(100000, 999999))

def send_otp_email(name, email, otp):
    body = f"Hello {name}!\n\nYour OTP is: {otp}\n\n- Notes Management System"
    return send_email("OTP Verification", email, body)

# ---------------------------
# ROUTES
# ---------------------------

@app.route('/')
def home():
    return render_template("home.html")

# LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':

        email = request.form.get('email')
        password = request.form.get('password')

        cursor = db.cursor()
        cursor.execute("SELECT id, username, password FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if user and bcrypt.checkpw(password.encode('utf-8'), user[2].encode('utf-8')):
            session['uname'] = user[1]
            session['user_id'] = user[0]

            # GENERATE OTP
            session['otp'] = generate_otp()

            if send_otp_email(session['uname'], email, session['otp']):
                return redirect(url_for("verify"))
            else:
                return render_template("login.html", info="Unable to send OTP")

        return render_template("login.html", info="Invalid login credentials")

    return render_template("login.html")

# REGISTER
@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == 'POST':
        username = request.form.get("uname")
        email = request.form.get("email")
        password = request.form.get("password")

        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        cursor = db.cursor()
        cursor.execute("SELECT username FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if user:
            return render_template('register.html', info='Email already registered')

        cursor.execute("INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
                       (username, email, hashed_password))
        db.commit()

        return redirect(url_for('login'))

    return render_template("register.html")

# FORGOT PASSWORD
@app.route('/forgotpassword', methods=["GET", "POST"])
def forgotpassword():
    if request.method == "POST":
        email = request.form.get("email")

        cursor = db.cursor()
        cursor.execute("SELECT username FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if user:
            session['email'] = email

            token = s.dumps(email, salt="password-reset-salt")
            reset_url = url_for("resetpassword", token=token, _external=True)

            body = f"""
Hello,
Click the link below to reset your password:
{reset_url}

This link will expire in 1 hour.
"""
            send_email("Password Reset Request", email, body)
            return render_template("forgotpassword.html", info="Reset link sent to your email")

        return render_template("forgotpassword.html", info="Email not registered")

    return render_template("forgotpassword.html")

# RESET PASSWORD
@app.route('/resetpassword/<token>', methods=['GET', 'POST'])
def resetpassword(token):
    try:
        email = s.loads(token, salt="password-reset-salt", max_age=3600)
        session['email'] = email
    except SignatureExpired:
        return render_template("forgotpassword.html", info="Token expired. Request new link")

    if request.method == "POST":
        newpassword = request.form.get("newpassword")
        confirmpassword = request.form.get("confirmpassword")

        if newpassword == confirmpassword:
            hashed = bcrypt.hashpw(newpassword.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

            cursor = db.cursor()
            cursor.execute("UPDATE users SET password=%s WHERE email=%s", (hashed, session['email']))
            db.commit()

            session.pop("email", None)
            return redirect(url_for("login"))

        return render_template("resetpassword.html", info="Passwords do not match")

    return render_template("resetpassword.html")

# OTP VERIFICATION
@app.route('/verify', methods=["GET", "POST"])
def verify():
    if request.method == "POST":
        enteredotp = request.form.get("otp")

        if enteredotp == session.get("otp"):
            session.pop("otp", None)
            session["Verified Login"] = True
            return redirect(url_for("dashboard"))

        return render_template("verify.html", info="Incorrect OTP")

    return render_template("verify.html")

# DASHBOARD
@app.route('/dashboard')
def dashboard():
    if 'Verified Login' in session and 'user_id' in session:
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM notes WHERE user_id=%s ORDER BY created_at DESC",
                       (session['user_id'],))
        notes = cursor.fetchall()

        return render_template("dashboard.html", username=session['uname'], notes=notes)

    return redirect(url_for('login'))

# CREATE NOTE
@app.route('/createnote', methods=["POST"])
def create_note():
    if 'user_id' in session:
        title = request.form.get("title")
        content = request.form.get("content")

        cursor = db.cursor()
        cursor.execute("INSERT INTO notes (user_id, title, content) VALUES (%s, %s, %s)",
                       (session['user_id'], title, content))
        db.commit()
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))

# DELETE NOTE
@app.route('/deletenote/<int:note_id>')
def delete_note(note_id):
    if 'user_id' in session:
        cursor = db.cursor()
        cursor.execute("DELETE FROM notes WHERE id=%s AND user_id=%s",
                       (note_id, session['user_id']))
        db.commit()

    return redirect(url_for("dashboard"))

# EDIT NOTE
@app.route('/editnote/<int:note_id>', methods=["GET", "POST"])
def edit_note(note_id):
    if 'user_id' not in session:
        return redirect(url_for("login"))

    cursor = db.cursor(dictionary=True)

    if request.method == 'POST':
        new_title = request.form.get("title")
        new_content = request.form.get("content")

        cursor.execute("UPDATE notes SET title=%s, content=%s WHERE id=%s AND user_id=%s",
                       (new_title, new_content, note_id, session['user_id']))
        db.commit()

        return redirect(url_for("dashboard"))

    cursor.execute("SELECT * FROM notes WHERE id=%s AND user_id=%s",
                   (note_id, session['user_id']))
    note = cursor.fetchone()

    if note:
        return render_template("editnote.html", note=note)

    return redirect(url_for("dashboard"))

# LOGOUT
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
