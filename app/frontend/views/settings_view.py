"""Settings — student account information, password and catalog provenance.

The account section edits details that belong to the *account* (name, email,
phone, country, date of birth, display language). They are stored on the `users`
row and returned by every login, so they follow the student to any device.

Academic details and study preferences stay on the My Profile page — this page
shows a read-only summary of them so it is obvious what is already saved.
"""
from __future__ import annotations

import streamlit as st

from app.frontend import session
from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui
#: Countries of *residence* (where the student lives now). Deliberately wider than
#: the study-destination list on the profile page -- a student in Pakistan or
#: Nigeria must be able to pick their own country.
RESIDENCE_COUNTRIES = [
    "Afghanistan", "Albania", "Algeria", "Argentina", "Australia", "Austria",
    "Azerbaijan", "Bahrain", "Bangladesh", "Belarus", "Belgium", "Bolivia",
    "Bosnia and Herzegovina", "Brazil", "Bulgaria", "Cambodia", "Cameroon", "Canada",
    "Chile", "China", "Colombia", "Costa Rica", "Croatia", "Cuba", "Cyprus",
    "Czechia", "Denmark", "Ecuador", "Egypt", "Estonia", "Ethiopia", "Finland",
    "France", "Georgia", "Germany", "Ghana", "Greece", "Guatemala", "Hungary",
    "Iceland", "India", "Indonesia", "Iran", "Iraq", "Ireland", "Israel", "Italy",
    "Jamaica", "Japan", "Jordan", "Kazakhstan", "Kenya", "Kuwait", "Kyrgyzstan",
    "Latvia", "Lebanon", "Libya", "Lithuania", "Luxembourg", "Malaysia", "Maldives",
    "Malta", "Mexico", "Moldova", "Mongolia", "Morocco", "Myanmar", "Nepal",
    "Netherlands", "New Zealand", "Nigeria", "North Macedonia", "Norway", "Oman",
    "Pakistan", "Palestine", "Panama", "Peru", "Philippines", "Poland", "Portugal",
    "Qatar", "Romania", "Russia", "Rwanda", "Saudi Arabia", "Senegal", "Serbia",
    "Singapore", "Slovakia", "Slovenia", "Somalia", "South Africa", "South Korea",
    "Spain", "Sri Lanka", "Sudan", "Sweden", "Switzerland", "Syria", "Taiwan",
    "Tajikistan", "Tanzania", "Thailand", "Tunisia", "Türkiye", "Uganda", "Ukraine",
    "United Arab Emirates", "United Kingdom", "United States", "Uruguay",
    "Uzbekistan", "Venezuela", "Vietnam", "Yemen", "Zambia", "Zimbabwe", "Other",
]

LANGUAGES = ["English", "Urdu", "Arabic", "Turkish", "German", "French", "Spanish",
             "Chinese", "Italian", "Hindi", "Bengali", "Persian", "Russian",
             "Portuguese", "Indonesian", "Malay"]

#: labels for the user row fields shown in the read-only summary
_ACCOUNT_ROWS = (
    ("phone", "Phone"),
    ("country", "Country of residence"),
    ("date_of_birth", "Date of birth"),
    ("preferred_language", "Language"),
)


def _is_iso_date(text: str) -> bool:
    """True for a YYYY-MM-DD string that is also a real calendar date."""
    from datetime import datetime
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def render(api: Api) -> None:
    ui.page_header("Settings", "Your account, password and the study-abroad catalog.", "Account")

    account = session.account()
    user = account.get("user") or {}
    profile = account.get("profile") or {}
    prefs = account.get("preferences") or {}
    completion = account.get("completion") or {}

    _flash = st.session_state.pop("settings_flash", None)
    if _flash:
        st.success(_flash)

    c1, c2 = st.columns(2, gap="large")

    # ------------------------------------------------------------------ account
    with c1:
        st.markdown('<div class="sp-h2">Account information</div>', unsafe_allow_html=True)
        with st.form("account_form"):
            full_name = st.text_input("Full name", value=user.get("full_name") or "",
                                      key="set_full_name")
            email = st.text_input("Email", value=user.get("email") or "", key="set_email")
            col_a, col_b = st.columns(2)
            with col_a:
                phone = st.text_input(
                    "Phone (optional)", value=user.get("phone") or "",
                    placeholder="+92 300 1234567", key="set_phone",
                )
            with col_b:
                country = st.selectbox(
                    "Country of residence (optional)", ["—"] + RESIDENCE_COUNTRIES,
                    index=RESIDENCE_COUNTRIES.index(user["country"]) + 1
                    if user.get("country") in RESIDENCE_COUNTRIES else 0,
                    key="set_country",
                )
            col_c, col_d = st.columns(2)
            with col_c:
                dob = st.text_input(
                    "Date of birth (optional)", value=user.get("date_of_birth") or "",
                    placeholder="2003-03-14", key="set_dob",
                    help="Saved as YYYY-MM-DD. Leave empty to remove it.",
                )
            with col_d:
                language = st.selectbox(
                    "Preferred language", LANGUAGES,
                    index=LANGUAGES.index(user["preferred_language"])
                    if user.get("preferred_language") in LANGUAGES else 0,
                    key="set_language",
                )

            if st.form_submit_button("Save account details", type="primary"):
                new_dob = dob.strip() or None
                if new_dob is not None and not _is_iso_date(new_dob):
                    st.error("Date of birth must look like 2003-03-14 (YYYY-MM-DD).")
                else:
                    payload: dict[str, object] = {}
                    if full_name.strip() and full_name.strip() != (user.get("full_name") or ""):
                        payload["full_name"] = full_name.strip()
                    if email.strip() and email.strip() != (user.get("email") or ""):
                        payload["email"] = email.strip()
                    new_phone = phone.strip() or None
                    if new_phone != (user.get("phone") or None):
                        payload["phone"] = new_phone
                    new_country = None if country == "—" else country
                    if new_country != (user.get("country") or None):
                        payload["country"] = new_country
                    if new_dob != (user.get("date_of_birth") or None):
                        payload["date_of_birth"] = new_dob
                    if language != (user.get("preferred_language") or "English"):
                        payload["preferred_language"] = language

                    if not payload:
                        st.info("Nothing to change — edit a field first.")
                    else:
                        try:
                            result = api.update_account(payload)
                            session.apply_login_result(result)
                            st.session_state["settings_flash"] = "Account details saved."
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)

        st.caption("Saved to your account and used on every page — sign in on another device "
                   "and these details are already there.")

        # what the account currently holds, straight from the saved rows
        header_rows = (
            f'<div class="sp-row"><div class="grow">Account type</div>'
            f'<b>{ui.esc("Student" if user.get("role") == "student" else user.get("role") or "")}</b></div>'
            f'<div class="sp-row"><div class="grow">Signed in as</div>'
            f'<b>{ui.esc(user.get("email") or "")}</b></div>'
            + "".join(
                f'<div class="sp-row"><div class="grow">{label}</div>'
                f'<b>{ui.esc(user.get(key) or "—")}</b></div>'
                for key, label in _ACCOUNT_ROWS if key != "preferred_language"
            )
        )
        ui.card(header_rows, tight=True)

    # ------------------------------------------------------------------ password
    with c2:
        st.markdown('<div class="sp-h2">Change password</div>', unsafe_allow_html=True)
        with st.form("password_form"):
            current = st.text_input("Current password", type="password", key="set_pw_current")
            new = st.text_input("New password (min 6 characters)", type="password",
                                key="set_pw_new")
            confirm = st.text_input("Confirm new password", type="password", key="set_pw_confirm")
            if st.form_submit_button("Update password", type="primary"):
                if len(new) < 6:
                    st.error("New password must be at least 6 characters.")
                elif new != confirm:
                    st.error("The new password and confirmation do not match.")
                elif new == current:
                    st.error("The new password must be different from the current one.")
                else:
                    try:
                        api.change_password(current, new)
                        st.success("Password updated — use the new one next time you sign in.")
                    except ApiError as exc:
                        st.error(exc.message)
        st.caption("Passwords are stored hashed, never in plain text. Changing your password "
                   "does not sign you out on this device.")

        # ---- what the profile holds (read-only) -----------------------------
        st.markdown('<div class="sp-h2">Study profile on file</div>', unsafe_allow_html=True)
        academic = " · ".join(
            str(v) for v in (profile.get("degree"), profile.get("major")) if v
        ) or "Not added yet"
        cgpa = profile.get("cgpa")
        cgpa_text = (f"{cgpa:g} / {profile.get('cgpa_scale') or 4:g}"
                     if cgpa is not None else "—")
        countries = ", ".join(prefs.get("preferred_countries") or []) or "Any country"
        budget = prefs.get("tuition_budget_annual")
        budget_text = (ui.money(budget, prefs.get("currency") or "EUR") + " / year"
                       if budget else "—")
        percent = int(completion.get("percent") or 0)
        percent_pill = ui.pill(f"{percent}%", "green" if percent >= 80 else "amber")
        ui.card(
            f'<div class="sp-row"><div class="grow">Academic</div><b>{ui.esc(academic)}</b></div>'
            f'<div class="sp-row"><div class="grow">CGPA</div><b>{ui.esc(cgpa_text)}</b></div>'
            f'<div class="sp-row"><div class="grow">Target</div>'
            f'<b>{ui.esc(prefs.get("desired_degree") or "—")} · '
            f'{ui.esc(prefs.get("desired_field") or "any field")}</b></div>'
            f'<div class="sp-row"><div class="grow">Countries</div><b>{ui.esc(countries)}</b></div>'
            f'<div class="sp-row"><div class="grow">Tuition budget</div><b>{ui.esc(budget_text)}</b></div>'
            f'<div class="sp-row"><div class="grow">Profile completion</div>'
            f'{percent_pill}'
            f'</div>',
            tight=True,
        )
        st.caption("Edit these on the My Profile page — they are saved in the same account and "
                   "are what search, matching and application planning read from.")

        st.markdown('<div class="sp-h2">Data & privacy</div>', unsafe_allow_html=True)
        ui.card(
            '<div style="font-size:.84rem;color:var(--sp-ink-2);line-height:1.65">'
            'Your account details, profile, documents and application progress are stored in the '
            'StudyPath database and are associated only with your account. Uploaded files are '
            'kept on the server filesystem under your user id.'
            '<br><br><b>Important:</b> the programme catalog shipped with this project is a '
            '<i>sample dataset</i> compiled for an academic demonstration. Always confirm fees, '
            'deadlines and requirements on the official programme page before applying.'
            '</div>',
            tight=True,
        )

    # ------------------------------------------------------------------ catalog
    st.markdown('<div class="sp-h2">Catalog information</div>', unsafe_allow_html=True)
    try:
        health = api.health()
        catalog = health.get("catalog", {})
        ui.card(
            f'<div class="sp-row"><div class="grow">Service</div>{ui.pill("online", "green")}</div>'
            f'<div class="sp-row"><div class="grow">Programmes in catalog</div>'
            f'<b>{catalog.get("programs")}</b></div>'
            f'<div class="sp-row"><div class="grow">Universities</div>'
            f'<b>{catalog.get("universities")}</b></div>'
            f'<div class="sp-row"><div class="grow">Countries</div>'
            f'<b>{catalog.get("countries")}</b></div>'
            f'<div class="sp-row"><div class="grow">Data last verified</div>'
            f'<b>{ui.esc(catalog.get("last_verified") or "—")}</b></div>',
            tight=True,
        )
    except ApiError as exc:
        st.error(exc.message)
