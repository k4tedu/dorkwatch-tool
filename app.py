# app.py
from flask import Flask, render_template, request, jsonify
from audit_engine import run_audit 
import os
from dotenv import load_dotenv
from flask_mail import Mail, Message

load_dotenv()

app = Flask(__name__)

# ===== KONFIGURASI FLASK-MAIL =====
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_USERNAME')

mail = Mail(app)

# ===== RUTE HALAMAN (HTML) =====
@app.route("/")
def index():
    return render_template("index.html", active_page='home')

@app.route("/about")
def about():
    return render_template("about.html", active_page='about')

@app.route("/contact")
def contact():
    return render_template("contact.html", active_page='contact')

# ===== RUTE API AUDIT (STATELESS) =====
@app.route("/api/run-audit", methods=["POST"])
def api_audit():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Request JSON kosong."}), 400
            
        domain = data.get("domain")
        limit = int(data.get("limit", 10))

        if not domain or "." not in domain:
            return jsonify({"error": "Harap masukkan domain yang valid."}), 400

        # Terima konten string langsung dari engine
        hasil, txt_content, csv_content, log_content = run_audit(domain, limit)

        if not hasil:
            return jsonify({"error": f"Tidak ada hasil yang ditemukan untuk {domain}."}), 404
        
        # Kirim konten ke frontend via JSON
        return jsonify({
            "hasil": hasil,
            "txt_content": txt_content,
            "csv_content": csv_content,
            "log_content": log_content,
            "domain": domain
        })

    except Exception as e:
        print(f"Terjadi error di API: {e}")
        return jsonify({"error": f"Terjadi kesalahan internal: {e}"}), 500

# ===== API FORM KONTAK =====
@app.route('/api/contact', methods=['POST'])
def handle_contact():
    data = request.get_json()
    nama = data.get('nama')
    email = data.get('email')
    subjek = data.get('subjek')
    pesan = data.get('pesan')
    admin_email = os.getenv('MAIL_USERNAME')

    try:
        msg = Message(
            subject=f"Pesan Baru dari DorkWatch: {subjek}",
            sender=app.config['MAIL_DEFAULT_SENDER'],
            recipients=[admin_email]
        )
        msg.body = f"Nama: {nama}\nEmail: {email}\n\nPesan:\n{pesan}"
        mail.send(msg)
        return jsonify({'message': 'Pesan telah terkirim!'})
    except Exception as e:
        print(f"Error mail: {e}")
        return jsonify({'error': f'Gagal mengirim email: {e}'}), 500

if __name__ == "__main__":
    app.run(debug=True, port=1337)