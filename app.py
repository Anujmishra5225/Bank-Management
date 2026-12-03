import json
import os
import random
import string
from datetime import datetime

import pandas as pd
import streamlit as st

DB_FILE = "data.json"
MAX_DEPOSIT = 10000

st.set_page_config(page_title="Smart Bank", page_icon="🏦", layout="centered")

# ---------- Styling ----------
st.markdown(
    """
    <style>
    .hero {
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 50%, #6a11cb 100%);
        padding: 2rem 1.5rem; border-radius: 18px; color: white;
        text-align: center; margin-bottom: 1.5rem;
        box-shadow: 0 8px 24px rgba(0,0,0,.18);
    }
    .hero h1 { margin: 0; font-size: 2.2rem; }
    .hero p { margin: .4rem 0 0; opacity: .9; }
    .card {
        background: linear-gradient(135deg, #0f2027, #203a43, #2c5364);
        color: white; padding: 1.4rem 1.6rem; border-radius: 16px;
        box-shadow: 0 6px 18px rgba(0,0,0,.25); margin-bottom: 1rem;
    }
    .card .label { font-size: .8rem; opacity: .7; letter-spacing: 1px; }
    .card .acc { font-size: 1.4rem; letter-spacing: 3px; font-family: monospace; }
    .card .bal { font-size: 2rem; font-weight: 700; margin-top: .6rem; }
    div.stButton > button, div.stFormSubmitButton > button {
        border-radius: 10px; font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- Data layer ----------
def load_data():
    if not os.path.exists(DB_FILE):
        return []
    try:
        with open(DB_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def save_data(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=2)


def generate_account(existing):
    while True:
        chars = (
            random.choices(string.digits, k=3)
            + random.choices(string.ascii_letters, k=2)
            + random.choices("!@#$%^&*()_", k=1)
        )
        random.shuffle(chars)
        acc = "".join(chars)
        if acc not in existing:
            return acc


def find_user(data, acc, pin):
    for u in data:
        if u["accountNo"] == acc and u["pin"] == pin:
            return u
    return None


def log_txn(user, kind, amount):
    user.setdefault("transactions", []).append(
        {
            "time": datetime.now().strftime("%d %b %Y, %H:%M"),
            "type": kind,
            "amount": amount,
            "balance_after": user["balance"],
        }
    )


def current_user(data):
    acc = st.session_state.get("acc")
    if not acc:
        return None
    for u in data:
        if u["accountNo"] == acc:
            return u
    st.session_state.pop("acc", None)
    return None


# ---------- Pages ----------
def page_create(data):
    st.subheader("🆕 Open a new account")
    with st.form("create"):
        name = st.text_input("Full name")
        c1, c2 = st.columns(2)
        age = c1.number_input("Age", min_value=1, max_value=120, value=18, step=1)
        phone = c2.text_input("Contact number (10 digits)")
        email = st.text_input("Email address")
        pin = st.text_input("Choose a 4-digit PIN", type="password", max_chars=4)
        submit = st.form_submit_button("Create account", use_container_width=True)

    if submit:
        errors = []
        if not name.strip():
            errors.append("Name is required.")
        if age < 18:
            errors.append("You must be at least 18 years old.")
        if not (phone.isdigit() and len(phone) == 10):
            errors.append("Contact number must be 10 digits.")
        if "@" not in email or "." not in email:
            errors.append("Enter a valid email address.")
        if not (pin.isdigit() and len(pin) == 4):
            errors.append("PIN must be exactly 4 digits.")

        if errors:
            for e in errors:
                st.error(e)
            return

        acc = generate_account({u["accountNo"] for u in data})
        data.append(
            {
                "name": name.strip(),
                "age": int(age),
                "Phone": int(phone),
                "email": email.strip(),
                "pin": int(pin),
                "accountNo": acc,
                "balance": 0,
                "transactions": [],
            }
        )
        save_data(data)
        st.success("Account created successfully! 🎉")
        st.balloons()
        st.info(f"Your account number is **{acc}** — save it, you need it to log in.")
        st.code(acc)


def page_dashboard(user):
    st.subheader(f"👋 Welcome, {user['name']}")
    st.markdown(
        f"""
        <div class="card">
            <div class="label">ACCOUNT NUMBER</div>
            <div class="acc">{user['accountNo']}</div>
            <div class="label" style="margin-top:.8rem">AVAILABLE BALANCE</div>
            <div class="bal">₹ {user['balance']:,}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Age", user["age"])
    c2.metric("Phone", user["Phone"])
    c3.metric("Transactions", len(user.get("transactions", [])))
    st.write(f"📧 **Email:** {user['email']}")

    st.markdown("#### 🧾 Recent transactions")
    txns = user.get("transactions", [])
    if txns:
        df = pd.DataFrame(txns[::-1]).rename(
            columns={"time": "Time", "type": "Type", "amount": "Amount (₹)", "balance_after": "Balance (₹)"}
        )
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.caption("No transactions yet. Try making a deposit!")


def page_deposit(data, user):
    st.subheader("💰 Deposit money")
    st.caption(f"Maximum per deposit: ₹{MAX_DEPOSIT:,}")
    with st.form("deposit"):
        amount = st.number_input("Amount (₹)", min_value=0, max_value=MAX_DEPOSIT, step=100)
        ok = st.form_submit_button("Deposit", use_container_width=True)
    if ok:
        if amount <= 0:
            st.error("Enter an amount greater than 0.")
        else:
            user["balance"] += int(amount)
            log_txn(user, "Deposit", int(amount))
            save_data(data)
            st.success(f"₹{amount:,} deposited. New balance: ₹{user['balance']:,}")
            st.toast("Deposit successful", icon="✅")


def page_withdraw(data, user):
    st.subheader("🏧 Withdraw money")
    st.info(f"Available balance: ₹{user['balance']:,}")
    with st.form("withdraw"):
        amount = st.number_input("Amount (₹)", min_value=0, step=100)
        ok = st.form_submit_button("Withdraw", use_container_width=True)
    if ok:
        if amount <= 0:
            st.error("Enter an amount greater than 0.")
        elif amount > user["balance"]:
            st.error("Insufficient funds.")
        else:
            user["balance"] -= int(amount)
            log_txn(user, "Withdrawal", int(amount))
            save_data(data)
            st.success(f"₹{amount:,} withdrawn. New balance: ₹{user['balance']:,}")
            st.toast("Withdrawal successful", icon="✅")


def page_update(data, user):
    st.subheader("✏️ Update details")
    st.caption("Account number and balance cannot be changed.")
    with st.form("update"):
        name = st.text_input("Name", value=user["name"])
        c1, c2 = st.columns(2)
        age = c1.number_input("Age", min_value=18, max_value=120, value=max(18, user["age"]))
        phone = c2.text_input("Contact number", value=str(user["Phone"]))
        email = st.text_input("Email", value=user["email"])
        pin = st.text_input("New PIN (leave empty to keep current)", type="password", max_chars=4)
        ok = st.form_submit_button("Save changes", use_container_width=True)
    if ok:
        if not (phone.isdigit() and len(phone) == 10):
            st.error("Contact number must be 10 digits.")
            return
        if pin and not (pin.isdigit() and len(pin) == 4):
            st.error("PIN must be exactly 4 digits.")
            return
        user.update({"name": name.strip() or user["name"], "age": int(age), "Phone": int(phone), "email": email.strip()})
        if pin:
            user["pin"] = int(pin)
        save_data(data)
        st.success("Details updated successfully.")


def page_delete(data, user):
    st.subheader("🗑️ Delete account")
    st.warning("This permanently deletes your account and cannot be undone.")
    sure = st.checkbox("I understand and want to delete my account")
    if st.button("Delete my account", type="primary", disabled=not sure):
        data.remove(user)
        save_data(data)
        st.session_state.pop("acc", None)
        st.success("Account deleted.")
        st.rerun()


# ---------- Main ----------
st.markdown(
    '<div class="hero"><h1>🏦 Smart Bank</h1><p>Simple, secure & friendly demo banking</p></div>',
    unsafe_allow_html=True,
)

data = load_data()
user = current_user(data)

with st.sidebar:
    st.header("🔐 Account")
    if user:
        st.success(f"Logged in as {user['name']}")
        page = st.radio(
            "Menu",
            ["🏠 Dashboard", "💰 Deposit", "🏧 Withdraw", "✏️ Update details", "🗑️ Delete account"],
        )
        if st.button("Log out", use_container_width=True):
            st.session_state.pop("acc", None)
            st.rerun()
    else:
        with st.form("login"):
            acc_in = st.text_input("Account number")
            pin_in = st.text_input("PIN", type="password", max_chars=4)
            go = st.form_submit_button("Log in", use_container_width=True)
        if go:
            u = find_user(data, acc_in.strip(), int(pin_in) if pin_in.isdigit() else -1)
            if u:
                st.session_state["acc"] = u["accountNo"]
                st.rerun()
            else:
                st.error("Invalid account number or PIN.")
        st.caption("New here? Open an account on the main page.")
    st.divider()
    st.caption("⚠️ Demo app — don't enter real personal or financial information.")

if not user:
    page_create(data)
elif page == "🏠 Dashboard":
    page_dashboard(user)
elif page == "💰 Deposit":
    page_deposit(data, user)
elif page == "🏧 Withdraw":
    page_withdraw(data, user)
elif page == "✏️ Update details":
    page_update(data, user)
else:
    page_delete(data, user)