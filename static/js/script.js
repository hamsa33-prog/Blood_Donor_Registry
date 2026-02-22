/* =====================================
   GLOBAL FETCH HELPER
===================================== */

async function apiRequest(url, method = "GET", data = null) {
    try {
        const options = {
            method: method,
            headers: {
                "Content-Type": "application/json"
            }
        };

        if (data) {
            options.body = JSON.stringify(data);
        }

        const response = await fetch(url, options);
        const result = await response.json();

        return { status: response.status, data: result };

    } catch (error) {
        return { status: 500, data: { error: "Server error" } };
    }
}

/* =====================================
   SHOW MESSAGE
===================================== */

function showMessage(elementId, message, type = "success") {
    const el = document.getElementById(elementId);
    el.innerText = message;
    el.className = type === "success" ? "success" : "error";
}

/* =====================================
   SIGNUP FORM
===================================== */

const signupForm = document.getElementById("signupForm");

if (signupForm) {
    signupForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        const data = {
            name: document.getElementById("name").value,
            email: document.getElementById("email").value,
            password: document.getElementById("password").value,
            phone: document.getElementById("phone").value,
            city: document.getElementById("city").value,
            blood_group: document.getElementById("blood_group").value,
            role: document.getElementById("role").value   // FIX: include role
        };

        const res = await apiRequest("/signup", "POST", data);

        if (res.status === 201) {
            showMessage("message", "Signup successful! Redirecting...", "success");
            setTimeout(() => {
                window.location.href = "/login";
            }, 1500);
        } else {
            showMessage("message", res.data.error || "Signup failed", "error");
        }
    });
}

/* =====================================
   LOGIN FORM
===================================== */

const loginForm = document.getElementById("loginForm");

if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        const data = {
            email: document.getElementById("email").value,
            password: document.getElementById("password").value
        };

        const res = await apiRequest("/login", "POST", data);

        if (res.status === 200) {
            showMessage("message", "Login successful! Redirecting...", "success");

            setTimeout(() => {
                window.location.href = "/dashboard";
            }, 1200);
        } else {
            showMessage("message", res.data.error || "Login failed", "error");
        }
    });
}

/* =====================================
   ADD DONATION FORM
===================================== */

const donationForm = document.getElementById("donationForm");

if (donationForm) {
    donationForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        const data = {
            hospital_id: document.getElementById("hospital_id").value,
            donation_date: document.getElementById("donation_date").value,
            units: document.getElementById("units").value,
            remarks: document.getElementById("remarks").value
        };

        const res = await apiRequest("/add-donation", "POST", data);

        if (res.status === 201) {
            const nextDate = res.data.next_eligible_date || "";
            showMessage("message", `Donation added successfully! Next eligible date: ${nextDate}`, "success");
            donationForm.reset();
        } else {
            showMessage("message", res.data.error || "Failed to add donation", "error");
        }
    });
}

/* =====================================
   SEARCH DONORS
===================================== */

async function searchDonors() {
    const blood_group = document.getElementById("blood_group")?.value;
    const city = document.getElementById("city")?.value;

    let url = "/search-donors?";

    if (blood_group) url += "blood_group=" + blood_group + "&";
    if (city) url += "city=" + city;

    const res = await apiRequest(url);

    const resultsDiv = document.getElementById("results");
    const noResult = document.getElementById("noResult");

    if (!resultsDiv) return;

    resultsDiv.innerHTML = "";
    if (noResult) noResult.innerHTML = "";

    if (res.data.length === 0) {
        if (noResult) noResult.innerText = "No donors found.";
        return;
    }

    res.data.forEach(donor => {
        const card = `
            <div class="card">
                <h3>${donor.name}</h3>
                <p><strong>Blood Group:</strong> ${donor.blood_group}</p>
                <p><strong>City:</strong> ${donor.city}</p>
                <p><strong>Phone:</strong> ${donor.phone || 'N/A'}</p>
                <p><strong>Email:</strong> ${donor.email}</p>
            </div>
        `;
        resultsDiv.innerHTML += card;
    });
}