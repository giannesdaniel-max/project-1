import streamlit as st

from utils.ai_reviewer import review_lab_results
from views import lab2_ui, lab3_ui, lab5_ui, lab6_ui, lab7_ui

st.set_page_config(page_title="ChemEng Labs", page_icon=None, layout="wide")

st.markdown(
    """
    <style>
    .main-title { font-size: 2.3rem; font-weight: 800; text-align: center; margin-bottom: 0px; }
    .sub-title { font-size: 1.05rem; text-align: center; margin-bottom: 35px; opacity: 0.72; }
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

LAB_CARDS = [
    (
        "lab2",
        "2",
        "Βρασμός και συμπύκνωση",
        "Καμπύλη βρασμού R-141b, κρίσιμη θερμική ροή και συμπύκνωση στη σπείρα.",
    ),
    (
        "lab3",
        "3",
        "Ρευστοστερεά κλίνη",
        "Κοσκίνιση, πτώση πίεσης και ελάχιστη ταχύτητα ρευστοποίησης.",
    ),
    (
        "lab5",
        "5",
        "Εναλλάκτης θερμότητας",
        "Μεταβατική κατάσταση και συντελεστές μεταφοράς σε εναλλάκτη κελύφους-αυλών.",
    ),
    (
        "lab6",
        "6",
        "Μηχανική ρευστών και αντλίες",
        "Βαθμονόμηση ροομέτρων, απώλειες, φυγοκεντρικές αντλίες και αντλίες θετικής εκτόπισης.",
    ),
    (
        "lab7",
        "7",
        "Συντελεστής μεταφοράς θερμότητας",
        "Πειραματικός και θεωρητικός συντελεστής σε κύλινδρο με εγκάρσια ροή αέρα.",
    ),
]


def navigate_to(page: str, lab_id: str | None = None):
    st.session_state.current_page = page
    if lab_id is not None:
        st.session_state.selected_lab = lab_id
    st.rerun()


def _render_common_actions(res: dict):
    with st.container(border=True):
        st.subheader("Εξαγωγή αναφοράς")
        st.download_button(
            label="Λήψη Word (.docx)",
            data=res["docx_bytes"],
            file_name=res["file_name"],
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            type="primary",
            use_container_width=True,
        )
        lab_key = res["lab_key"]
        if st.button(
            "Τεχνικός Σχολιασμός Αποτελεσμάτων",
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


def _render_home_cards():
    for start in range(0, len(LAB_CARDS), 2):
        cols = st.columns(2)
        for col, card in zip(cols, LAB_CARDS[start : start + 2]):
            lab_id, number, title, description = card
            with col:
                with st.container(border=True):
                    st.markdown(f"**Άσκηση {number}**")
                    st.markdown(f"#### {title}")
                    st.caption(description)
                    if st.session_state.get(f"{lab_id}_out") is not None:
                        st.caption("Υπάρχουν υπολογισμένα αποτελέσματα σε αυτή τη συνεδρία.")
                    else:
                        st.caption("Δεν έχουν εκτελεστεί υπολογισμοί σε αυτή τη συνεδρία.")
                    if st.button(
                        "Άνοιγμα",
                        key=f"open_{lab_id}",
                        use_container_width=True,
                    ):
                        navigate_to("workspace", lab_id)


if st.session_state.current_page == "home":
    st.markdown(
        '<p class="main-title">Εργαστήρια Χημικής Μηχανικής Ι</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="sub-title">Υπολογισμοί, Διαγράμματα & Εξαγωγή Αναφορών</p>',
        unsafe_allow_html=True,
    )

    _render_home_cards()

    st.divider()
    with st.container(border=True):
        st.markdown("#### Όροι Χρήσης & Νομικό Πλαίσιο")
        st.markdown(
            "- **Εκπαιδευτικός Χαρακτήρας & Αποποίηση Ευθύνης:** Το εργαλείο παρέχεται αποκλειστικά ως βοηθητικό μέσο επαλήθευσης. Ο εκάστοτε φοιτητής φέρει την αποκλειστική ευθύνη για την ορθότητα της τελικής αναφοράς που παραδίδει.\n"
            "- **Πνευματικά Δικαιώματα (Copyright):** Ο πηγαίος κώδικας και η δομή της εφαρμογής προστατεύονται από πνευματικά δικαιώματα· απαγορεύεται η αντιγραφή, αναδιανομή ή εμπορική εκμετάλλευση χωρίς ρητή άδεια του δημιουργού.\n"
            "- **Απόρρητο & Επεξεργασία Δεδομένων (GDPR):** Τα πειραματικά δεδομένα και τα παραγόμενα αρχεία επεξεργάζονται αποκλειστικά στην προσωρινή μνήμη του διακομιστή (server-side RAM, μέσω απομονωμένου `st.session_state` ανά συνεδρία), δεν αποθηκεύονται σε βάση δεδομένων ή δίσκο και διαγράφονται αυτόματα με το κλείσιμο, την ανανέωση ή τη λήξη της συνεδρίας."
        )


elif st.session_state.current_page == "workspace":
    st.button("Επιστροφή στην αρχική", on_click=navigate_to, args=("home",))
    view = LAB_VIEWS.get(st.session_state.selected_lab)
    if view is not None:
        res = view.render()
        if res is not None:
            _render_common_actions(res)
