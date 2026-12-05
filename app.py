import streamlit as st

from utils.ai_reviewer import review_lab_results
from views import lab2_ui, lab3_ui, lab5_ui, lab6_ui, lab7_ui

st.set_page_config(page_title="ChemEng Labs", page_icon="⚗️", layout="wide")

st.markdown(
    """
    <style>
    .main-title { font-size: 2.3rem; color: #1E1E1E; font-weight: 800; text-align: center; margin-bottom: 0px; }
    .sub-title { font-size: 1.05rem; color: #666666; text-align: center; margin-bottom: 35px; }
    </style>
""",
    unsafe_allow_html=True,
)

for key, default in [
    ("current_page", "home"),
    ("selected_lab", None),
    ("lab2_out", None),
    ("lab3_out", None),
    ("lab5_out", None),
    ("lab6_out", None),
    ("lab7_out", None),
    ("lab2_ai_review", None),
    ("lab3_ai_review", None),
    ("lab5_ai_review", None),
    ("lab6_ai_review", None),
    ("lab7_ai_review", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default

LAB_VIEWS = {
    "lab2": lab2_ui,
    "lab3": lab3_ui,
    "lab5": lab5_ui,
    "lab6": lab6_ui,
    "lab7": lab7_ui,
}


def navigate_to(page: str, lab_id: str | None = None):
    st.session_state.current_page = page
    if lab_id is not None:
        st.session_state.selected_lab = lab_id
    st.rerun()


def _render_common_actions(res: dict):
    st.divider()
    st.download_button(
        label="📥 Λήψη Word (.docx)",
        data=res["docx_bytes"],
        file_name=res["file_name"],
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        type="primary",
        use_container_width=True,
    )
    lab_key = res["lab_key"]
    if st.button(
        "🤖 Τεχνικός Σχολιασμός Αποτελεσμάτων",
        key=f"{lab_key}_ai_btn",
        use_container_width=True,
    ):
        with st.spinner("Ανάλυση αποτελεσμάτων από Gemini..."):
            st.session_state[f"{lab_key}_ai_review"] = review_lab_results(
                res["lab_title"], res["summary"]
            )
    review_state = st.session_state.get(f"{lab_key}_ai_review")
    if review_state is not None:
        ok, msg = review_state
        (st.info if ok else st.warning)(msg)


if st.session_state.current_page == "home":
    st.markdown(
        '<p class="main-title">Εργαστήρια Χημικής Μηχανικής Ι</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="sub-title">Υπολογισμοί, Διαγράμματα & Εξαγωγή Αναφορών</p>',
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🧪 Άσκηση 3: Ρευστοστερεά Κλίνη", use_container_width=True):
            navigate_to("workspace", "lab3")
    with col2:
        if st.button("⚙️ Άσκηση 5: Εναλλάκτης Θερμότητας", use_container_width=True):
            navigate_to("workspace", "lab5")
    with col3:
        if st.button(
            "🔥 Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας", use_container_width=True
        ):
            navigate_to("workspace", "lab7")

    _, col4, col5, _ = st.columns([1, 2, 2, 1])
    with col4:
        if st.button("🔥 Άσκηση 2: Βρασμός & Συμπύκνωση", use_container_width=True):
            navigate_to("workspace", "lab2")
    with col5:
        if st.button(
            "💧 Άσκηση 6: Μηχανική Ρευστών & Αντλίες", use_container_width=True
        ):
            navigate_to("workspace", "lab6")

    st.divider()
    with st.container(border=True):
        st.markdown("#### ⚖️ Όροι Χρήσης & Νομικό Πλαίσιο")
        st.markdown(
            "- **Εκπαιδευτικός Χαρακτήρας & Αποποίηση Ευθύνης:** Το εργαλείο παρέχεται αποκλειστικά ως βοηθητικό μέσο επαλήθευσης. Ο εκάστοτε φοιτητής φέρει την αποκλειστική ευθύνη για την ορθότητα της τελικής αναφοράς που παραδίδει.\n"
            "- **Πνευματικά Δικαιώματα (Copyright):** Ο πηγαίος κώδικας και η δομή της εφαρμογής προστατεύονται από πνευματικά δικαιώματα· απαγορεύεται η αντιγραφή, αναδιανομή ή εμπορική εκμετάλλευση χωρίς ρητή άδεια του δημιουργού.\n"
            "- **Απόρρητο & Επεξεργασία Δεδομένων (GDPR):** Τα πειραματικά δεδομένα και τα παραγόμενα αρχεία επεξεργάζονται αποκλειστικά στην προσωρινή μνήμη του διακομιστή (server-side RAM, μέσω απομονωμένου `st.session_state` ανά συνεδρία), δεν αποθηκεύονται σε βάση δεδομένων ή δίσκο και διαγράφονται αυτόματα με το κλείσιμο, την ανανέωση ή τη λήξη της συνεδρίας."
        )


elif st.session_state.current_page == "workspace":
    st.button("⬅ Επιστροφή στην Αρχική", on_click=navigate_to, args=("home",))
    view = LAB_VIEWS.get(st.session_state.selected_lab)
    if view is not None:
        res = view.render()
        if res is not None:
            _render_common_actions(res)
