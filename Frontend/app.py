import streamlit as st
import os
import requests
import extra_streamlit_components as stx
from datetime import datetime, timedelta
import time
import os
from concurrent.futures import ThreadPoolExecutor



# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="CreditScore AI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

API_URL = os.getenv("API_URL", "http://127.0.0.1:8001").rstrip("/")

# False = the login page is always shown when the app is opened (or refreshed).
# True  = the login is remembered in a browser cookie for 7 days (auto-login).
REMEMBER_LOGIN = False

# Reuse HTTP connections within this user's Streamlit session.
if "api_http_session" not in st.session_state:
    st.session_state.api_http_session = requests.Session()

api_session = st.session_state.api_http_session

api_session.headers["Connection"] = "close"


# --------------------------------------------------
# PAGE DATA CACHE (kept per user session)
# --------------------------------------------------
# Profile, history and model info are downloaded ONCE (in parallel, right after
# login) and kept in st.session_state. Switching pages therefore never waits
# for the backend. A dataset is only downloaded again when it is changed
# (profile update, new prediction) or when its time-to-live expires.

DATA_TTL = {
    "profile": 600,
    "history": 600,
    "model_info": 900,
}


def _fetch_data(name, session, token):
    """Download one dataset. Safe for worker threads (no st.* calls here)."""
    headers = {"Authorization": f"Bearer {token}"}

    if name == "profile":
        response = session.get(
            f"{API_URL}/auth/profile", headers=headers, timeout=20
        )
        response.raise_for_status()
        return response.json()["profile"]

    if name == "history":
        response = session.get(
            f"{API_URL}/predictions/history", headers=headers, timeout=20
        )
        response.raise_for_status()
        return response.json().get("history", [])

    response = session.get(f"{API_URL}/model-info", timeout=15)
    response.raise_for_status()
    return response.json()


def get_data(name, force=False):
    """Return a dataset from the session cache, downloading it only if needed."""
    cache = st.session_state.data_cache
    entry = cache.get(name)

    if entry and not force and time.time() - entry[0] < DATA_TTL[name]:
        return entry[1]

    value = _fetch_data(name, api_session, st.session_state.access_token)
    cache[name] = (time.time(), value)
    return value


def set_cached_data(name, value):
    st.session_state.data_cache[name] = (time.time(), value)


def invalidate_data(name):
    st.session_state.data_cache.pop(name, None)


def _is_fresh(name):
    entry = st.session_state.data_cache.get(name)
    return bool(entry) and time.time() - entry[0] < DATA_TTL[name]


@st.cache_resource
def _get_executor():
    return ThreadPoolExecutor(max_workers=6)


def warm_up_data():
    """Download all page datasets at the same time (runs once after login).

    Streamlit may start a second script run while the first one is still
    waiting; downloads already in flight are reused instead of repeated.
    """
    cache = st.session_state.data_cache
    inflight = st.session_state.data_inflight
    token = st.session_state.access_token
    executor = _get_executor()

    for name in ("profile", "history", "model_info"):
        if not _is_fresh(name) and name not in inflight:
            inflight[name] = executor.submit(
                _fetch_data, name, api_session, token
            )

    for name, future in list(inflight.items()):
        try:
            cache[name] = (time.time(), future.result())
        except Exception:
            # Not fatal: the page will try again and show its own error.
            pass
        inflight.pop(name, None)



# --------------------------------------------------
# PERSISTENT LOGIN COOKIE
# --------------------------------------------------

_cookie_manager = None


def get_cookie_manager():
    """Create the browser cookie component only when cookie access is needed."""
    global _cookie_manager

    if _cookie_manager is None:
        _cookie_manager = stx.CookieManager(key="creditscore_auth")

    return _cookie_manager



# --------------------------------------------------
# SESSION COOKIE HELPER
# --------------------------------------------------

def set_session_auth_cookie(token):
    # Use the library's own set(): it adds the expiry date the browser needs.
    # (Calling the raw component without "expires" never stored the cookie.)
    get_cookie_manager().set(
        "creditscore_token",
        token,
        key="persist_creditscore_token",
        path="/",
        expires_at=datetime.now() + timedelta(days=7),
        same_site="strict"
    )


def delete_session_auth_cookie():
    # Call the component directly: CookieManager.delete() raises KeyError when
    # the cookie list has not been loaded yet (always true for a freshly created,
    # lazily loaded CookieManager).
    get_cookie_manager().cookie_manager(
        method="delete",
        cookie="creditscore_token",
        key="delete_creditscore_token",
        default=False
    )


# --------------------------------------------------
# INPUT FIELDS AND DEFAULT VALUES
# --------------------------------------------------

INPUT_DEFAULTS = {
    "Month": "January",
    "Age": 28.0,
    "Occupation": "Engineer",
    "Annual_Income": 45000.0,
    "Monthly_Inhand_Salary": 3200.0,
    "Num_Bank_Accounts": 3.0,
    "Num_Credit_Card": 4.0,
    "Interest_Rate": 3.0,
    "Num_of_Loan": 2.0,
    "Type_of_Loan": "Auto Loan, Personal Loan",
    "Delay_from_due_date": 5.0,
    "Num_of_Delayed_Payment": 2.0,
    "Changed_Credit_Limit": 10.0,
    "Num_Credit_Inquiries": 2.0,
    "Credit_Mix": "Standard",
    "Outstanding_Debt": 1000.0,
    "Credit_Utilization_Ratio": 30.0,
    "Credit_History_Age": "10 Years and 2 Months",
    "Payment_of_Min_Amount": "No",
    "Total_EMI_per_month": 100.0,
    "Amount_invested_monthly": 100.0,
    "Payment_Behaviour": "Low_spent_Small_value_payments",
    "Monthly_Balance": 300.0,
}

for key, value in INPUT_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

if "active_page" not in st.session_state:
    st.session_state.active_page = "Credit Prediction"
if "active_section" not in st.session_state:
    st.session_state.active_section = "Personal Info"
if "prediction_result" not in st.session_state:
    st.session_state.prediction_result = None
if "prediction_history" not in st.session_state:
    st.session_state.prediction_history = []
if "interface_theme" not in st.session_state:
    st.session_state.interface_theme = "Light"
if "access_token" not in st.session_state:
    st.session_state.access_token = None
if "current_user" not in st.session_state:
    st.session_state.current_user = None
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "auth_validated" not in st.session_state:
    st.session_state.auth_validated = False

# INITIALIZE LOGOUT FLAG
if "logout_in_progress" not in st.session_state:
    st.session_state.logout_in_progress = False

# PAGE DATA CACHE + COOKIE WORK THAT MUST HAPPEN AFTER A RERUN
if "data_cache" not in st.session_state:
    st.session_state.data_cache = {}
if "data_warmed" not in st.session_state:
    st.session_state.data_warmed = False
if "data_inflight" not in st.session_state:
    st.session_state.data_inflight = {}
if "pending_cookie_set" not in st.session_state:
    st.session_state.pending_cookie_set = None
if "pending_cookie_delete" not in st.session_state:
    st.session_state.pending_cookie_delete = False




# --------------------------------------------------
# CUSTOM CSS
# --------------------------------------------------

st.markdown("""
<style>
/* Main application */
.stApp {
    background-color: #F4F7FC;
    color: #172B4D;
    font-family: 'Segoe UI', sans-serif;
}

/* Streamlit header and main content */
header[data-testid="stHeader"] {
    background: transparent;
}
.block-container {
    padding-top: 1.7rem;
    padding-bottom: 2rem;
    max-width: 1500px;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: #FFFFFF;
    border-right: 1px solid #E7ECF4;
}
section[data-testid="stSidebar"] > div {
    padding-top: 1.8rem;
}
.sidebar-brand h2 {
    color: #173F70;
    font-size: 22px;
    font-weight: 750;
    margin: 0 0 5px 0;
}
.sidebar-brand p {
    color: #8290A3;
    font-size: 13px;
    margin: 0;
}
.sidebar-heading {
    color: #8491A2;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.1px;
    margin: 12px 0 12px 0;
}

/* Sidebar navigation buttons: inactive = white */
section[data-testid="stSidebar"] button[kind="secondary"] {
    background: #FFFFFF !important;
    color: #34445A !important;
    border: 1px solid #E3E9F0 !important;
    border-radius: 8px !important;
    min-height: 45px;
    font-size: 14px;
    font-weight: 500 !important;
    text-align: left !important;
    box-shadow: none !important;
    transition: all .18s ease;
}

section[data-testid="stSidebar"] button[kind="secondary"]:hover {
    background: #F0F5FB !important;
    color: #1B4F91 !important;
    border-color: #B9CDE7 !important;
}

/* Active navigation button and Logout */
section[data-testid="stSidebar"] button[kind="primary"] {
    background: #1B4F91 !important;
    color: #FFFFFF !important;
    border: 1px solid #1B4F91 !important;
    border-radius: 8px !important;
    min-height: 45px;
    font-size: 14px;
    font-weight: 650 !important;
    text-align: left !important;
    box-shadow: 0 2px 5px rgba(27,79,145,.12) !important;
}

/* Sidebar footer */
.sidebar-divider {
    border-top: 1px solid #E7ECF4;
    margin: 30px 0 22px 0;
}
.sidebar-footer p {
    color: #8491A2;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .8px;
    margin: 0 0 4px 0;
}
.sidebar-footer span {
    color: #8995A5;
    font-size: 12px;
}

/* General buttons */
.stButton > button {
    background: #1B4F91;
    color: #FFFFFF;
    border: 1px solid #1B4F91;
    border-radius: 8px;
    min-height: 42px;
    font-weight: 600;
    transition: all .2s ease;
}
.stButton > button:hover {
    background: #123B70;
    color: #FFFFFF;
    border-color: #123B70;
}

/* Top application brand bar */
.top-header {
    width: 100%;
    box-sizing: border-box;
    background: linear-gradient(110deg, #173F70 0%, #1B4F91 100%);
    color: #FFFFFF;
    padding: 17px 24px;
    border-radius: 11px;
    margin: 0 0 27px 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    box-shadow: 0 4px 12px rgba(23,63,112,.12);
}
.top-header-brand {
    font-size: 21px;
    line-height: 1.25;
    font-weight: 750;
    letter-spacing: .2px;
    color: #FFFFFF;
}
.top-header-subtitle {
    color: #DCE9F8;
    font-size: 12px;
    margin-top: 4px;
}
.top-header-tag {
    color: #EAF2FC;
    border: 1px solid rgba(255,255,255,.28);
    background: rgba(255,255,255,.09);
    border-radius: 20px;
    padding: 7px 12px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    white-space: nowrap;
}
@media (max-width: 640px) {
    .top-header { padding: 14px 16px; }
    .top-header-brand { font-size: 18px; }
    .top-header-tag { display: none; }
}

/* Page heading */
.page-heading {
    text-align: center;
    margin: 0 0 27px 0;
}
.page-heading h1 {
    font-size: 29px;
    color: #142D50;
    font-weight: 750;
    margin: 0 0 7px 0;
}
.page-heading p {
    color: #68778D;
    font-size: 14px;
    margin: 0;
}

/* Prediction workspace cards */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #FFFFFF;
    border: 1px solid #E2EAF3 !important;
    border-radius: 14px !important;
    padding: 20px 22px 18px 22px;
    box-shadow: 0 4px 16px rgba(30,55,90,.045);
}

/* Panels and cards */
.panel {
    background: #FFFFFF;
    border: 1px solid #E6ECF4;
    border-radius: 13px;
    padding: 20px 22px;
    box-shadow: 0 3px 14px rgba(30,55,90,.045);
    margin-bottom: 16px;
}
.panel-title, .result-title {
    font-size: 18px;
    font-weight: 700;
    color: #18385F;
    margin-bottom: 14px;
}
.result-card {
    background: #FFFFFF;
    border: 1px solid #E6ECF4;
    border-radius: 13px;
    padding: 22px;
    box-shadow: 0 3px 14px rgba(30,55,90,.045);
}

/* Customer information section navigation */
.section-divider {
    border-top: 1px solid #E9EEF5;
    margin: 8px 0 20px 0;
}
div[data-testid="stRadio"] > div[role="radiogroup"] {
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 18px;
}
div[data-testid="stRadio"] > div[role="radiogroup"] label {
    background: #F6F8FC;
    border: 1px solid #E4EAF2;
    border-radius: 8px;
    padding: 8px 12px;
    margin: 0;
    transition: all .18s ease;
}
div[data-testid="stRadio"] > div[role="radiogroup"] label:hover {
    background: #EDF4FC;
    border-color: #C8D9EE;
}
div[data-testid="stRadio"] > div[role="radiogroup"] label p {
    color: #34445A;
    font-size: 13px;
    font-weight: 550;
}

/* Form labels and controls */
label, .stSelectbox label, .stNumberInput label, .stTextInput label {
    color: #263D5C !important;
    font-weight: 600 !important;
}
div[data-baseweb="input"] input,
div[data-baseweb="select"] > div {
    border-radius: 7px !important;
}

/* Result */
.score-box {
    border-radius: 10px;
    text-align: center;
    padding: 23px 10px;
    margin: 8px 0 20px 0;
}
.score-label {
    font-size: 13px;
}
.score-value {
    font-size: 32px;
    font-weight: 800;
    margin-top: 5px;
}
.probability-row {
    display: flex;
    justify-content: space-between;
    padding: 11px 12px;
    border-radius: 7px;
    margin-bottom: 9px;
    font-size: 14px;
    color: #25364B;
}
.good-row { background: #EAF7EC; }
.standard-row { background: #FFF5DB; }
.poor-row { background: #FCEAEA; }
.muted {
    color: #718096;
    font-size: 13px;
}

/* Authentication screens */
.auth-wrap { max-width: 560px; margin: 3rem auto 0 auto; }
.auth-brand { text-align:center; color:#173F70; font-size:30px; font-weight:800; margin-bottom:5px; }
.auth-subtitle { text-align:center; color:#718096; font-size:14px; margin-bottom:24px; }
.auth-note { color:#718096; text-align:center; font-size:13px; }
.auth-card-title { color:#18385F; font-size:23px; font-weight:750; text-align:center; margin-bottom:5px; }

/* Disabled profile fields: darker, readable text */
div[data-testid="stTextInput"] input:disabled,
div[data-testid="stTextArea"] textarea:disabled {
    color: #333333 !important;
    -webkit-text-fill-color: #333333 !important;
    opacity: 1 !important;
}

/* Hide zero-height helper components (cookie manager) */
.element-container:has(iframe[height="0"]) { display: none; }

/* Hide Streamlit footer */
footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# Apply the selected application theme across all pages.
if st.session_state.interface_theme == "Dark":
    st.markdown("""
    <style>
    .stApp, [data-testid="stAppViewContainer"] {
        background-color: #101827 !important;
        color: #E5EAF2 !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #111C2D !important;
        border-right: 1px solid #26364D !important;
    }
    .sidebar-brand h2, .page-heading h1, .panel-title, .result-title,
    .auth-card-title, h1, h2, h3, h4, p, label, .stMarkdown,
    [data-testid="stCaptionContainer"], [data-testid="stMetricLabel"] {
        color: #E5EAF2 !important;
    }
    .sidebar-brand p, .sidebar-heading, .sidebar-footer span,
    .sidebar-footer p, .page-heading p, .muted {
        color: #A7B4C7 !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"],
    .panel, .result-card, [data-testid="stForm"],
    [data-testid="stExpander"] {
        background-color: #1B293D !important;
        border-color: #34445C !important;
        color: #E5EAF2 !important;
    }
    section[data-testid="stSidebar"] button[kind="secondary"] {
        background: #1B293D !important;
        color: #E5EAF2 !important;
        border-color: #34445C !important;
    }
    section[data-testid="stSidebar"] button[kind="secondary"]:hover {
        background: #263A55 !important;
        color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] button[kind="primary"],
    .stButton > button {
        background: #1B4F91 !important;
        color: #FFFFFF !important;
        border-color: #1B4F91 !important;
    }
    div[data-baseweb="input"] input,
    div[data-baseweb="select"] > div,
    div[data-baseweb="textarea"] textarea,
    div[data-baseweb="base-input"] {
        background-color: #26364D !important;
        color: #F1F5F9 !important;
        border-color: #465A75 !important;
    }
    input, textarea {
        color: #F1F5F9 !important;
        -webkit-text-fill-color: #F1F5F9 !important;
    }
    [data-testid="stRadio"] label {
        background: #26364D !important;
        border-color: #465A75 !important;
    }
    [data-testid="stRadio"] label p {
        color: #E5EAF2 !important;
    }
    hr, .sidebar-divider, .section-divider {
        border-color: #34445C !important;
    }
    [data-testid="stAlert"] {
        background-color: #1B293D !important;
        color: #E5EAF2 !important;
    }
    </style>
    """, unsafe_allow_html=True)

# --------------------------------------------------
# FORM HELPER FUNCTIONS
# --------------------------------------------------

def number_field(label, key, min_value=0.0, max_value=100000000.0, step=1.0):
    """Render a numeric input linked to the matching session-state field."""
    st.number_input(
        label,
        min_value=float(min_value),
        max_value=float(max_value),
        step=float(step),
        key=key,
        format="%.2f"
    )


def text_field(label, key):
    """Render a text input linked to the matching session-state field."""
    st.text_input(label, key=key)


# --------------------------------------------------
# AUTHENTICATION: LOGIN AND REGISTRATION
# --------------------------------------------------

def clear_user_session():
    st.session_state.data_cache = {}
    st.session_state.data_inflight = {}
    st.session_state.data_warmed = False
    st.session_state.profile_edit_mode = False
    st.session_state.access_token = None
    st.session_state.current_user = None
    st.session_state.authenticated = False
    st.session_state.auth_validated = False
    st.session_state.prediction_result = None
    st.session_state.prediction_history = []
    st.session_state.active_page = "Credit Prediction"



def render_auth_page():
    st.markdown(
        """
        <div class="auth-wrap">
            <div class="auth-brand">CreditScore AI</div>
            <div class="auth-subtitle">Credit Intelligence Platform</div>
        </div>
        """,
        unsafe_allow_html=True
    )

    _, center, _ = st.columns([1, 1.35, 1])

    with center:
        with st.container(border=True):

            st.markdown(
                f'<div class="auth-card-title">{st.session_state.auth_mode}</div>',
                unsafe_allow_html=True
            )

            st.caption(
                "Login to access your credit score dashboard."
                if st.session_state.auth_mode == "Login"
                else "Create an account to get started."
            )

            # ==========================================
            # LOGIN SECTION
            # ==========================================

            if st.session_state.auth_mode == "Login":

                with st.form("login_form"):

                    email = st.text_input(
                        "Email Address",
                        placeholder="you@example.com"
                    )

                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password"
                    )

                    submitted = st.form_submit_button(
                        "Login",
                        use_container_width=True,
                        type="primary"
                    )

                if st.session_state.pop("registration_success", False):
                    st.success(
                        "Account created successfully! Please login."
                    )

                if submitted:

                    if not email.strip() or not password:
                        st.error("Please enter your email and password.")

                    else:
                        try:
                            response = api_session.post(
                                f"{API_URL}/auth/login-json",
                                json={
                                    "email": email.strip(),
                                    "password": password
                                },
                                timeout=20
                            )

                            if response.status_code == 200:

                                data = response.json()
                                token = data["access_token"]

                                # The cookie is written after the login screen
                                # has been removed (see "AFTER LOGIN" below).
                                if REMEMBER_LOGIN:
                                    st.session_state.pending_cookie_set = token
                                st.session_state.logout_in_progress = False

                                st.session_state.access_token = token
                                st.session_state.current_user = data["user"]
                                st.session_state.authenticated = True
                                st.session_state.auth_validated = True
                                st.session_state.active_page = "Credit Prediction"
                                st.session_state.prediction_result = None
                                st.session_state.prediction_history = []

                                # Authentication is now complete.
                                # The login placeholder will be cleared and the
                                # dashboard rendered in this same script run.

                            elif response.status_code == 401:
                                st.error("Invalid email or password.")

                            else:
                                try:
                                    detail = response.json().get(
                                        "detail",
                                        "Login failed."
                                    )
                                except ValueError:
                                    detail = "Login failed. Please try again."

                                st.error(str(detail))

                        except requests.exceptions.ConnectionError:
                            st.error(
                                "Backend connection failed. Please start the FastAPI server."
                            )

                        except requests.exceptions.RequestException as error:
                            st.error(f"Login request failed: {error}")

                if st.button(
                    "Create a new account",
                    use_container_width=True
                ):
                    st.session_state.auth_mode = "Register"
                    st.rerun()

            # ==========================================
            # REGISTRATION SECTION
            # ==========================================

            else:

                with st.form("registration_form"):

                    full_name = st.text_input(
                        "Full Name",
                        placeholder="Your full name"
                    )

                    email = st.text_input(
                        "Email Address",
                        placeholder="you@example.com"
                    )

                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="At least 8 characters"
                    )

                    confirm_password = st.text_input(
                        "Confirm Password",
                        type="password",
                        placeholder="Re-enter your password"
                    )

                    submitted = st.form_submit_button(
                        "Create Account",
                        use_container_width=True,
                        type="primary"
                    )

                if submitted:

                    if not full_name.strip() or not email.strip() or not password:
                        st.error("Please complete all fields.")

                    elif len(password) < 8:
                        st.error(
                            "Password must contain at least 8 characters."
                        )

                    elif len(password) > 72:
                        st.error(
                            "Password must not exceed 72 characters."
                        )

                    elif password != confirm_password:
                        st.error("Passwords do not match.")

                    else:
                        try:
                            response = api_session.post(
                                f"{API_URL}/auth/register",
                                json={
                                    "full_name": full_name.strip(),
                                    "email": email.strip(),
                                    "password": password
                                },
                                timeout=20
                            )

                            if response.status_code in (200, 201):

                                st.session_state.registration_success = True
                                st.session_state.auth_mode = "Login"
                                st.rerun()

                            else:
                                try:
                                    detail = response.json().get(
                                        "detail",
                                        "Registration failed."
                                    )
                                except ValueError:
                                    detail = "Registration failed. Please try again."

                                st.error(str(detail))

                        except requests.exceptions.ConnectionError:
                            st.error(
                                "Backend connection failed. Please start the FastAPI server."
                            )

                        except requests.exceptions.RequestException as error:
                            st.error(
                                f"Registration request failed: {error}"
                            )

                if st.button(
                    "Back to Login",
                    use_container_width=True
                ):
                    st.session_state.auth_mode = "Login"
                    st.rerun()

    st.markdown(
        '<p class="auth-note">Secure access to your CreditScore AI account</p>',
        unsafe_allow_html=True
    )




# --------------------------------------------------
# INITIALIZE AUTH MODE
# --------------------------------------------------

if "auth_mode" not in st.session_state:
    st.session_state.auth_mode = "Login"


# --------------------------------------------------
# RESTORE LOGIN TOKEN FROM COOKIE
# --------------------------------------------------



if REMEMBER_LOGIN and not st.session_state.logout_in_progress:
    if not st.session_state.access_token:
        cookie_manager = get_cookie_manager()
        saved_token = cookie_manager.get(
            cookie="creditscore_token"
        )

        if saved_token:
            st.session_state.access_token = saved_token


# --------------------------------------------------
# VALIDATE AUTHENTICATION TOKEN
# --------------------------------------------------

# --------------------------------------------------
# VALIDATE AUTHENTICATION TOKEN
# --------------------------------------------------

if st.session_state.access_token and not st.session_state.auth_validated:

    try:
        auth_check = api_session.get(
            f"{API_URL}/auth/me",
            headers={
                "Authorization": f"Bearer {st.session_state.access_token}"
            },
            timeout=10
        )

        if auth_check.status_code == 200:
            st.session_state.current_user = auth_check.json().get("user")
            st.session_state.authenticated = True
            st.session_state.auth_validated = True

        else:
            clear_user_session()
            st.session_state.auth_validated = False
            st.session_state.pending_cookie_delete = True

    except requests.exceptions.RequestException:
        st.session_state.auth_validated = bool(
            st.session_state.current_user
        )

# --------------------------------------------------
# SHOW LOGIN PAGE IF NOT AUTHENTICATED
# --------------------------------------------------

if not st.session_state.authenticated:
    # Remove any login cookie left in the browser (once per browser session).
    if st.session_state.pending_cookie_delete or (
        not REMEMBER_LOGIN and not st.session_state.get("old_cookie_cleared")
    ):
        delete_session_auth_cookie()
        st.session_state.pending_cookie_delete = False
        st.session_state.old_cookie_cleared = True

    auth_placeholder = st.empty()

    with auth_placeholder.container():
        render_auth_page()

    # Stop only when the user is still unauthenticated.
    # On successful login, remove the login screen and continue rendering
    # the dashboard without triggering another full st.rerun().
    if not st.session_state.authenticated:
        st.stop()
    else:
        auth_placeholder.empty()





# --------------------------------------------------
# AFTER LOGIN: SAVE COOKIE AND PRELOAD PAGE DATA
# --------------------------------------------------

if st.session_state.pending_cookie_set:
    set_session_auth_cookie(st.session_state.pending_cookie_set)
    st.session_state.pending_cookie_set = None

if not st.session_state.data_warmed:
    with st.spinner("Loading your dashboard..."):
        warm_up_data()
        st.session_state.data_warmed = True


# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

def set_active_page(page):
    """Update the selected page before Streamlit reruns the script."""
    st.session_state.active_page = page


with st.sidebar:
    st.markdown("""
        <div class="sidebar-brand">
            <h2>CreditScore AI</h2>
            <p>Credit Intelligence Platform</p>
        </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<p class="sidebar-heading">MAIN MENU</p>', unsafe_allow_html=True)
    if st.session_state.current_user:
        st.caption(f"Signed in as {st.session_state.current_user.get('full_name', 'User')}")

    pages = {
        "Profile": "",
        "Credit Prediction": "",
        "Prediction History": "",
        "About / Model Info": "",
        "Settings": ""
    }

    

    for page, page_icon in pages.items():
        active = st.session_state.active_page == page

        st.button(
            page,
            key=f"nav_{page}",
            use_container_width=True,
            type="primary" if active else "secondary",
            on_click=set_active_page,
            args=(page,)
        )

    st.markdown(
        '<div class="sidebar-divider"></div>',
        unsafe_allow_html=True
    )

    st.markdown("""
        <div class="sidebar-footer">
            <p>CREDITSCORE AI</p>
            <span>Machine Learning Project</span>
        </div>
    """, unsafe_allow_html=True)

    if st.button(
        "↪ Logout",
        key="logout_button",
        use_container_width=True,
        type="primary"
    ):
        st.session_state.logout_in_progress = True
        clear_user_session()
        # The browser cookie is removed on the login screen (next run).
        st.session_state.pending_cookie_delete = True
        st.session_state.auth_mode = "Login"
        st.rerun()


# --------------------------------------------------
# REUSABLE PAGE HEADING
# --------------------------------------------------

def page_heading(title, subtitle):
    st.markdown(
        f"""
        <div class="page-heading">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True
    )


# --------------------------------------------------
# CREDIT PREDICTION PAGE
# --------------------------------------------------

def prediction_page():
    page_heading(
        "Credit Score Prediction",
        "Find out whether a customer's credit score is Good, Standard, or Poor using a machine learning model."
    )

    left, right = st.columns([1.65, 1], gap="large")

    with left:
        with st.container(border=True):
            st.markdown(
                '<div class="panel-title">Customer Information</div>',
                unsafe_allow_html=True
            )
            st.caption("Select a section to enter the customer's details.")

            sections = [
                "Personal Info",
                "Financial Info",
                "Credit History",
                "Payment Info"
            ]

            # Keep the section navigation in one horizontal row above the form.
            selected_section = st.radio(
                "Information",
                sections,
                horizontal=True,
                label_visibility="collapsed",
                key="active_section"
            )

            st.markdown(
                '<div class="section-divider"></div>',
                unsafe_allow_html=True
            )

            if selected_section == "Personal Info":
                st.markdown("#### Personal Information")
                c1, c2 = st.columns(2)

                with c1:
                    st.selectbox(
                        "Month",
                        [
                            "January", "February", "March", "April",
                            "May", "June", "July", "August",
                            "September", "October", "November", "December"
                        ],
                        key="Month"
                    )
                    st.selectbox(
                        "Occupation",
                        [
                            "Engineer", "Scientist", "Teacher", "Doctor",
                            "Lawyer", "Architect", "Accountant", "Developer",
                            "Journalist", "Manager", "Mechanic", "Media_Manager",
                            "Entrepreneur", "Musician", "Writer", "_______"
                        ],
                        key="Occupation"
                    )

                with c2:
                    number_field("Age", "Age", 1, 100)
                    number_field("Annual Income", "Annual_Income", 0, 100000000, 1000)

                number_field("Monthly Inhand Salary", "Monthly_Inhand_Salary", 0, 10000000, 100)

            elif selected_section == "Financial Info":
                st.markdown("#### Financial Information")
                c1, c2 = st.columns(2)

                with c1:
                    number_field("Number of Bank Accounts", "Num_Bank_Accounts", 0, 100)
                    number_field("Number of Credit Cards", "Num_Credit_Card", 0, 100)
                    number_field("Interest Rate", "Interest_Rate", 0, 100)

                with c2:
                    number_field("Number of Loans", "Num_of_Loan", 0, 100)
                    number_field("Changed Credit Limit", "Changed_Credit_Limit", 0, 100000, 0.1)
                    number_field("Outstanding Debt", "Outstanding_Debt", 0, 100000000, 10)

                text_field("Type of Loan", "Type_of_Loan")
                st.caption("Example: Auto Loan, Personal Loan, Student Loan")

            elif selected_section == "Credit History":
                st.markdown("#### Credit History")
                c1, c2 = st.columns(2)

                with c1:
                    st.selectbox(
                        "Credit Mix",
                        ["Good", "Standard", "Bad", "_"],
                        key="Credit_Mix"
                    )
                    number_field("Credit Inquiries", "Num_Credit_Inquiries", 0, 100)

                with c2:
                    number_field("Credit Utilization Ratio", "Credit_Utilization_Ratio", 0, 100, 0.1)
                    text_field("Credit History Age", "Credit_History_Age")

                number_field("Delay from Due Date (Days)", "Delay_from_due_date", 0, 1000)
                number_field("Number of Delayed Payments", "Num_of_Delayed_Payment", 0, 1000)

            elif selected_section == "Payment Info":
                st.markdown("#### Payment Information")
                c1, c2 = st.columns(2)

                with c1:
                    st.selectbox(
                        "Payment of Minimum Amount",
                        ["Yes", "No", "NM"],
                        key="Payment_of_Min_Amount"
                    )
                    number_field("Total EMI per Month", "Total_EMI_per_month", 0, 10000000, 10)

                with c2:
                    st.selectbox(
                        "Payment Behaviour",
                        [
                            "Low_spent_Small_value_payments",
                            "Low_spent_Medium_value_payments",
                            "Low_spent_Large_value_payments",
                            "High_spent_Small_value_payments",
                            "High_spent_Medium_value_payments",
                            "High_spent_Large_value_payments"
                        ],
                        key="Payment_Behaviour"
                    )
                    number_field("Amount Invested Monthly", "Amount_invested_monthly", 0, 10000000, 10)

                number_field("Monthly Balance", "Monthly_Balance", 0, 10000000, 10)

            st.markdown("---")
            if st.button("Predict Credit Score", key="predict_button", use_container_width=True, type="primary"):
                # Send only the 23 model input fields; never send UI/session keys.
                input_data = {
                    key: st.session_state[key]
                    for key in INPUT_DEFAULTS
                }

                try:
                    with st.spinner("Analyzing customer information..."):
                        response = api_session.post(
    f"{API_URL}/predict",
    json=input_data,
    headers={
        "Authorization": f"Bearer {st.session_state.access_token}"
    },
    timeout=60
)
                        response.raise_for_status()
                        result = response.json()

                        if result.get("success"):
                            # Refresh history now so the History page opens instantly.
                            invalidate_data("history")
                            try:
                                get_data("history")
                            except requests.exceptions.RequestException:
                                pass

                    if result.get("success"):
                        st.session_state.prediction_result = result
                        st.session_state.prediction_history.insert(
                            0,
                            {
                                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "score": result["predicted_credit_score"],
                                "probabilities": result["probabilities"]
                            }
                        )
                        st.success("Prediction completed successfully!")
                    else:
                        st.error(result.get("message", "Prediction was unsuccessful."))

                except requests.exceptions.ConnectionError:
                    st.error("Backend connection failed. Please start the FastAPI server first.")
                except requests.exceptions.HTTPError as error:
                    detail = ""
                    try:
                        detail = response.json().get("detail", "")
                    except Exception:
                        pass
                    st.error(f"API Error: {detail or error}")
                except requests.exceptions.RequestException as error:
                    st.error(f"API connection error: {error}")
                except (KeyError, ValueError) as error:
                    st.error(f"Unexpected API response: {error}")

    # Prediction result panel
    with right:
        with st.container(border=True):
            st.markdown('<div class="result-title">Prediction Result</div>', unsafe_allow_html=True)
            result = st.session_state.prediction_result

            if result:
                score = result.get("predicted_credit_score", "Unknown")
                probabilities = result.get("probabilities", {})

                if score == "Good":
                    background, color = "#E9F7EC", "#16743A"
                elif score == "Poor":
                    background, color = "#FCEAEA", "#B83232"
                else:
                    background, color = "#FFF5DB", "#9A6B12"

                st.markdown(
                    f"""
                    <div class="score-box" style="background:{background};">
                        <div class="score-label" style="color:{color};">Predicted Credit Score</div>
                        <div class="score-value" style="color:{color};">{score}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

                for name, css_class in [
                    ("Good", "good-row"),
                    ("Standard", "standard-row"),
                    ("Poor", "poor-row")
                ]:
                    value = probabilities.get(name, 0)
                    st.markdown(
                        f"""
                        <div class="probability-row {css_class}">
                            <span>{name}</span>
                            <strong>{value}%</strong>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
            else:
                st.markdown("""
                    <div class="score-box" style="background:#F0F3F8;">
                        <div class="score-label" style="color:#718096;">Predicted Credit Score</div>
                        <div class="score-value" style="font-size:23px;color:#8A98AA;">
                            Awaiting Prediction
                        </div>
                    </div>
                """, unsafe_allow_html=True)
                st.info("Enter customer information and click 'Predict Credit Score' to see the result.")


# --------------------------------------------------
# PROFILE PAGE
# --------------------------------------------------

def profile_page():

    token = st.session_state.access_token

    if not token:
        page_heading("My Profile", "View and manage your account information.")
        st.warning("Please login to view your profile.")
        return

    # Load the user's profile from a short-lived, token-keyed cache.
    try:
        profile = get_data("profile")
    except requests.exceptions.HTTPError as error:
        if error.response is not None and error.response.status_code == 401:
            page_heading("My Profile", "View and manage your account information.")
            st.error("Your session has expired. Please login again.")
        else:
            page_heading("My Profile", "View and manage your account information.")
            st.error("Unable to load profile information.")
        return
    except requests.exceptions.RequestException:
        page_heading("My Profile", "View and manage your account information.")
        st.error("Unable to load profile information.")
        return

    # Render the new page only after its required data is ready.
    page_heading("My Profile", "View and manage your account information.")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    # Edit mode state
    if "profile_edit_mode" not in st.session_state:
        st.session_state.profile_edit_mode = False

    # Edit button
    if not st.session_state.profile_edit_mode:

        st.text_input(
            "Full Name",
            value=profile.get("full_name") or "",
            disabled=True
        )

        st.text_input(
            "Email Address",
            value=profile.get("email") or "",
            disabled=True
        )

        st.text_input(
            "Phone Number",
            value=profile.get("phone") or "",
            disabled=True
        )

        st.text_input(
            "Date of Birth",
            value=profile.get("date_of_birth") or "",
            disabled=True
        )

        st.text_input(
            "Occupation",
            value=profile.get("occupation") or "",
            disabled=True
        )

        st.text_input(
            "Annual Income",
            value=str(profile.get("annual_income") or ""),
            disabled=True
        )

        st.text_input(
            "Monthly Salary",
            value=str(profile.get("monthly_salary") or ""),
            disabled=True
        )

        st.text_area(
            "Address",
            value=profile.get("address") or "",
            disabled=True
        )

        if st.button("✏️ Edit Profile", use_container_width=True):
            st.session_state.profile_edit_mode = True
            st.rerun()

    else:

        st.subheader("Edit Your Information")

        with st.form("profile_update_form"):

            phone = st.text_input(
                "Phone Number",
                value=profile.get("phone") or ""
            )

            dob = st.date_input(
                "Date of Birth",
                value=(
                    __import__("datetime").date.fromisoformat(
                        profile["date_of_birth"]
                    )
                    if profile.get("date_of_birth")
                    else __import__("datetime").date(2000, 1, 1)
                )
            )

            occupation = st.text_input(
                "Occupation",
                value=profile.get("occupation") or ""
            )

            annual_income = st.number_input(
                "Annual Income",
                min_value=0.0,
                value=float(profile.get("annual_income") or 0)
            )

            monthly_salary = st.number_input(
                "Monthly Salary",
                min_value=0.0,
                value=float(profile.get("monthly_salary") or 0)
            )

            address = st.text_area(
                "Address",
                value=profile.get("address") or ""
            )

            col1, col2 = st.columns(2)

            with col1:
                save_button = st.form_submit_button(
                    "💾 Save Changes",
                    use_container_width=True
                )

            with col2:
                cancel_button = st.form_submit_button(
                    "Cancel",
                    use_container_width=True
                )

            if save_button:

                update_data = {
                    "phone": phone,
                    "date_of_birth": dob.isoformat(),
                    "occupation": occupation,
                    "annual_income": annual_income,
                    "monthly_salary": monthly_salary,
                    "address": address
                }

                try:
                    update_response = api_session.put(
                        f"{API_URL}/auth/profile",
                        headers=headers,
                        json=update_data,
                        timeout=20
                    )

                    if update_response.status_code == 200:

                        invalidate_data("profile")
                        st.session_state.profile_edit_mode = False

                        st.success("Profile updated successfully!")

                        st.rerun()

                    else:
                        st.error(
                            f"Update failed: {update_response.text}"
                        )

                except requests.exceptions.RequestException:
                    st.error("Unable to update profile.")

            if cancel_button:
                st.session_state.profile_edit_mode = False
                st.rerun()


# --------------------------------------------------
# PREDICTION HISTORY PAGE
# --------------------------------------------------


def history_page():

    token = st.session_state.access_token

    if not token:
        page_heading(
            "Prediction History",
            "Review the predictions made during this application session."
        )
        st.warning("Please login to view your prediction history.")
        return

    # Load saved history from a short-lived cache keyed by the user's token.
    try:
        history = get_data("history")

    except requests.exceptions.HTTPError as error:
        page_heading(
            "Prediction History",
            "Review the predictions made during this application session."
        )
        if error.response is not None and error.response.status_code == 401:
            st.error("Your session has expired. Please login again.")
        else:
            st.error(f"Unable to load prediction history: {error}")
        return

    except requests.exceptions.RequestException as error:
        page_heading(
            "Prediction History",
            "Review the predictions made during this application session."
        )
        st.error(f"Backend connection failed: {error}")
        return

    page_heading(
        "Prediction History",
        "Review the predictions made during this application session."
    )

    # Show empty history message
    if not history:
        st.info(
            "No prediction records yet. Complete a prediction to see it here."
        )
        return

    # Display history using the existing card design
    for index, item in enumerate(history):

        with st.container(border=True):

            c1, c2, c3 = st.columns([2, 1, 1])

            with c1:
                st.markdown(
                    f"**Prediction #{len(history) - index}**"
                )
                st.caption(item["date"])

            with c2:
                st.markdown("**Credit Score**")
                st.write(item["score"])

            with c3:
                st.markdown("**Highest Probability**")

                highest_probability = max(
                    item["probabilities"].values()
                )

                st.write(f"{highest_probability:.1f}%")



# --------------------------------------------------
# ABOUT / MODEL INFO PAGE
# --------------------------------------------------

def about_page():
    try:
        info = get_data("model_info")
    except requests.exceptions.RequestException:
        page_heading("About CreditScore AI", "Understand the application and its machine learning model.")
        st.warning("Start the Backend server to view model information.")
        return

    page_heading("About CreditScore AI", "Understand the application and its machine learning model.")
    st.markdown("""
        <div class="panel">
            <div class="panel-title">Project Overview</div>
            CreditScore AI is a machine learning based application designed to predict
            a customer's credit score using financial and credit-related information.
        </div>
    """, unsafe_allow_html=True)

    st.markdown("### Machine Learning Model")

    c1, c2 = st.columns(2)
    with c1:
        st.metric("Model", info.get("model_name", "Not available"))
    with c2:
        st.metric("Total Features", info.get("total_features", "Not available"))

    st.markdown("### Credit Score Categories")
    st.write("**Good:** Positive credit score category.")
    st.write("**Standard:** Moderate credit score category.")
    st.write("**Poor:** Lower credit score category.")

    loan_types = info.get("loan_types", [])
    if loan_types:
        st.markdown("### Loan Categories")
        st.write(", ".join(loan_types))



# --------------------------------------------------
# SETTINGS PAGE
# --------------------------------------------------

def settings_page():
    page_heading("Settings", "Manage application preferences.")

    st.markdown(
        '<div class="panel-title">Appearance</div>',
        unsafe_allow_html=True
    )

    st.selectbox(
        "Interface Theme",
        ["Light", "Dark"],
        key="interface_theme"
    )

    st.markdown("---")
    st.markdown("### Data Management")

    if st.button("🗑 Clear Prediction History", use_container_width=True):

        token = st.session_state.access_token

        if not token:
            st.error("Please login again to clear prediction history.")
            return

        try:
            delete_response = api_session.delete(
                f"{API_URL}/predictions/history",
                headers={
                    "Authorization": f"Bearer {token}"
                },
                timeout=20
            )

            if delete_response.status_code == 401:
                st.error("Your session has expired. Please login again.")
                return

            delete_response.raise_for_status()

            result = delete_response.json()

            if result.get("success"):
                set_cached_data("history", [])
                st.session_state.prediction_history = []
                st.session_state.prediction_result = None

                deleted_count = result.get("deleted_records", 0)

                st.success(
                    f"Prediction history cleared successfully! "
                    f"{deleted_count} records deleted."
                )

            else:
                st.error("Unable to clear prediction history.")

        except requests.exceptions.HTTPError as error:
            st.error(f"Unable to clear prediction history: {error}")

        except requests.exceptions.RequestException as error:
            st.error(f"Backend connection failed: {error}")

        except ValueError:
            st.error("Invalid response received from Backend.")



# --------------------------------------------------
# TOP APPLICATION HEADER
# --------------------------------------------------

st.markdown("""
    <div class="top-header">
        <div>
            <div class="top-header-brand">▥ CreditScore AI</div>
            <div class="top-header-subtitle">Credit Intelligence Platform</div>
        </div>
        <div class="top-header-tag">CREDIT INTELLIGENCE</div>
    </div>
""", unsafe_allow_html=True)


# --------------------------------------------------
# PAGE ROUTING
# --------------------------------------------------

if st.session_state.active_page == "Credit Prediction":
    prediction_page()

elif st.session_state.active_page == "Profile":
    profile_page()

elif st.session_state.active_page == "Prediction History":
    history_page()

elif st.session_state.active_page == "About / Model Info":
    about_page()

elif st.session_state.active_page == "Settings":
    settings_page()
