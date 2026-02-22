from flask import Flask, request, jsonify, session, render_template, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from database.db_connect import supabase
from datetime import datetime, timedelta
from config import Config

app = Flask(__name__)
app.config.from_object(Config)


# ===============================
# Helper: Login Required
# ===============================
def login_required():
    return "user_id" in session


# =====================================================
# FRONTEND PAGE ROUTES
# =====================================================

@app.route("/")
def index_page():
    return render_template("index.html")


@app.route("/signup", methods=["GET"])
def signup_page():
    return render_template("signup.html")


@app.route("/login", methods=["GET"])
def login_page():
    return render_template("login.html")


@app.route("/dashboard")
def dashboard_page():
    if not login_required():
        return redirect(url_for("login_page"))
    return render_template("dashboard.html")


@app.route("/admin")
def admin_page():
    if "user_id" not in session:
        return redirect(url_for("login_page"))
    if session.get("role") != "admin":
        return "Access Denied", 403
    return render_template("admin.html")


@app.route("/add-donation", methods=["GET"])
def add_donation_page():
    if not login_required():
        return redirect(url_for("login_page"))
    return render_template("add_donation.html")


@app.route("/search")
def search_page():
    if not login_required():
        return redirect(url_for("login_page"))
    return render_template("search.html")


@app.route("/eligibility", methods=["GET"])
def eligibility_page():
    if not login_required():
        return redirect(url_for("login_page"))
    # If a JSON request, return data; otherwise render the page
    if request.accept_mimetypes.best == "application/json":
        return check_eligibility_api()
    return render_template("eligibility.html")


@app.route("/blood-requests", methods=["GET"])
def blood_requests_page():
    if not login_required():
        return redirect(url_for("login_page"))
    return render_template("blood_requests.html")


# =====================================================
# AUTH ROUTES (API)
# =====================================================

@app.route("/signup", methods=["POST"])
def signup():
    try:
        data = request.json

        required_fields = ["name", "email", "password"]
        if not all(field in data and data[field] for field in required_fields):
            return jsonify({"error": "Missing required fields"}), 400

        existing_user = supabase.table("users") \
            .select("id") \
            .eq("email", data["email"]) \
            .execute()

        if existing_user.data:
            return jsonify({"error": "Email already registered"}), 409

        hashed_password = generate_password_hash(data["password"])

        supabase.table("users").insert({
            "name": data["name"],
            "email": data["email"],
            "password_hash": hashed_password,
            "phone": data.get("phone"),
            "city": data.get("city"),
            "blood_group": data.get("blood_group"),
            "role": data.get("role", "donor")
        }).execute()

        return jsonify({"message": "User registered successfully"}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/login", methods=["POST"])
def login():
    try:
        data = request.json

        user = supabase.table("users") \
            .select("*") \
            .eq("email", data.get("email")) \
            .execute()

        if not user.data:
            return jsonify({"error": "User not found"}), 404

        user_data = user.data[0]

        if not check_password_hash(user_data["password_hash"], data.get("password")):
            return jsonify({"error": "Invalid password"}), 401

        session["user_id"] = user_data["id"]
        session["role"] = user_data["role"]
        session["name"] = user_data["name"]

        return jsonify({"message": "Login successful", "role": user_data["role"]}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index_page"))


# =====================================================
# SESSION INFO (used by frontend to check role)
# =====================================================

@app.route("/session-info")
def session_info():
    if not login_required():
        return jsonify({"error": "Not logged in"}), 401
    return jsonify({
        "user_id": session.get("user_id"),
        "role": session.get("role"),
        "name": session.get("name")
    })


# =====================================================
# DONATION & ELIGIBILITY
# =====================================================

@app.route("/add-donation", methods=["POST"])
def add_donation():
    if not login_required():
        return jsonify({"error": "Unauthorized"}), 401

    try:
        data = request.json
        user_id = session["user_id"]

        donation_date = datetime.strptime(data["donation_date"], "%Y-%m-%d")
        next_eligible = donation_date + timedelta(days=90)

        supabase.table("donations").insert({
            "user_id": user_id,
            "hospital_id": data.get("hospital_id"),
            "donation_date": donation_date.date().isoformat(),
            "units": data.get("units"),
            "remarks": data.get("remarks")
        }).execute()

        supabase.table("eligibility_status").upsert({
            "user_id": user_id,
            "last_donation_date": donation_date.date().isoformat(),
            "next_eligible_date": next_eligible.date().isoformat(),
            "is_eligible": False,
            "updated_at": datetime.utcnow().isoformat()
        }).execute()

        return jsonify({
            "message": "Donation recorded successfully",
            "next_eligible_date": next_eligible.date().isoformat()
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Eligibility API — always returns JSON
@app.route("/eligibility", methods=["GET"])
def check_eligibility_api():
    if not login_required():
        return jsonify({"error": "Unauthorized"}), 401

    try:
        user_id = session["user_id"]

        record = supabase.table("eligibility_status") \
            .select("*") \
            .eq("user_id", user_id) \
            .execute()

        if not record.data:
            return jsonify({"eligible": True})

        data = record.data[0]
        today = datetime.utcnow().date()

        if data["next_eligible_date"]:
            next_date = datetime.strptime(
                data["next_eligible_date"], "%Y-%m-%d"
            ).date()

            if today >= next_date:
                supabase.table("eligibility_status") \
                    .update({"is_eligible": True}) \
                    .eq("user_id", user_id) \
                    .execute()
                return jsonify({"eligible": True})

            return jsonify({
                "eligible": False,
                "next_eligible_date": next_date.isoformat()
            })

        return jsonify({"eligible": True})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# DONATION HISTORY (for eligibility page)
# =====================================================

@app.route("/my-donations", methods=["GET"])
def my_donations():
    if not login_required():
        return jsonify({"error": "Unauthorized"}), 401

    try:
        user_id = session["user_id"]
        result = supabase.table("donations") \
            .select("*") \
            .eq("user_id", user_id) \
            .order("donation_date", desc=True) \
            .execute()
        return jsonify(result.data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# BLOOD REQUESTS
# =====================================================

@app.route("/blood-request", methods=["POST"])
def post_blood_request():
    if not login_required():
        return jsonify({"error": "Unauthorized"}), 401

    if session.get("role") != "hospital":
        return jsonify({"error": "Only hospitals can post requests"}), 403

    try:
        data = request.json

        # Look up hospital UUID from hospitals table using logged-in user's name
        # because blood_requests.hospital_id is FK to hospitals.id (not users.id)
        user_name = session.get("name", "")
        hospital_res = supabase.table("hospitals") \
            .select("id") \
            .ilike("name", f"%{user_name}%") \
            .limit(1) \
            .execute()

        hospital_uuid = hospital_res.data[0]["id"] if hospital_res.data else None

        supabase.table("blood_requests").insert({
            "hospital_id": hospital_uuid,
            "blood_group": data.get("blood_group"),
            "units_required": data.get("units_required"),
            "city": data.get("city"),
            "urgency": data.get("urgency"),
            "required_by": data.get("required_by"),
            "status": "open",
            "created_at": datetime.utcnow().isoformat()
        }).execute()

        return jsonify({"message": "Blood request posted successfully"}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/blood-requests", methods=["GET"])
def get_requests():
    try:
        result = supabase.table("blood_requests") \
            .select("*, hospitals(name)") \
            .eq("status", "open") \
            .order("created_at", desc=True) \
            .execute()
        return jsonify(result.data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# SEARCH DONORS — FIX: case-insensitive city search
# =====================================================

@app.route("/search-donors", methods=["GET"])
def search_donors():
    try:
        blood_group = request.args.get("blood_group")
        city = request.args.get("city")

        query = supabase.table("users") \
            .select("id, name, email, phone, city, blood_group") \
            .eq("role", "donor")

        if blood_group:
            query = query.eq("blood_group", blood_group)

        if city:
            # FIX: use ilike for case-insensitive partial match
            query = query.ilike("city", f"%{city}%")

        result = query.execute()
        return jsonify(result.data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# ADMIN API ROUTES
# =====================================================

@app.route("/admin/stats")
def admin_stats():
    if not login_required() or session.get("role") != "admin":
        return jsonify({"error": "Forbidden"}), 403

    try:
        # Fetch all needed data
        users_res = supabase.table("users").select("id, name, email, role, blood_group, city").execute()
        donations_res = supabase.table("donations").select("*, hospitals(name)").order("donation_date", desc=True).execute()
        requests_res = supabase.table("blood_requests").select("*").order("created_at", desc=True).execute()

        users = users_res.data or []
        donations = donations_res.data or []
        requests = requests_res.data or []

        # Compute stats
        total_users = len(users)
        total_hospitals = sum(1 for u in users if u.get("role") == "hospital")
        open_requests = sum(1 for r in requests if r.get("status") == "open")
        total_donations = len(donations)

        # Blood group distribution (donors only)
        blood_distribution = {}
        for u in users:
            if u.get("role") == "donor" and u.get("blood_group"):
                bg = u["blood_group"]
                blood_distribution[bg] = blood_distribution.get(bg, 0) + 1

        return jsonify({
            "total_users": total_users,
            "total_hospitals": total_hospitals,
            "open_requests": open_requests,
            "total_donations": total_donations,
            "blood_distribution": blood_distribution,
            "recent_users": users[:20],
            "recent_requests": requests[:15],
            "recent_donations": donations[:15]
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/admin/delete-user/<user_id>", methods=["DELETE"])
def admin_delete_user(user_id):
    if not login_required() or session.get("role") != "admin":
        return jsonify({"error": "Forbidden"}), 403

    try:
        supabase.table("users").delete().eq("id", user_id).execute()
        return jsonify({"message": "User deleted"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# HOSPITALS LIST (for add donation dropdown)
# Add this route to your app.py
# =====================================================

@app.route("/hospitals")
def get_hospitals():
    if not login_required():
        return jsonify({"error": "Unauthorized"}), 401
    try:
        result = supabase.table("hospitals") \
            .select("id, name, city, phone") \
            .order("name") \
            .execute()
        return jsonify(result.data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# RUN APP
# =====================================================

if __name__ == "__main__":
    app.run(debug=True)