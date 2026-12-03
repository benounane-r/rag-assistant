import streamlit as st
from src.assistant import Assistant
from src.grades import GradeCalc

st.set_page_config(page_title="Study Buddy", page_icon="🦉")

st.markdown("""
<style>
.stApp { background: linear-gradient(160deg, #fff8f0 0%, #f6ecff 55%, #e8f4ff 100%); }
h1 { font-family: Georgia, serif; text-align: center; color: #6b3fa0; }
[data-testid="stSidebar"] { background: #f3e8ff; border-right: 2px dashed #d9b8ff; }
[data-testid="stChatMessage"] { border-radius: 18px; padding: 0.6rem 0.9rem;
    background: rgba(255,255,255,0.75); border: 1px solid #ead7ff;
    box-shadow: 0 2px 8px rgba(155,107,214,0.12); }
.stButton > button { border-radius: 999px; border: 1px solid #d9b8ff; background: #fff; }
.stButton > button:hover { background: #f3e8ff; border-color: #9b6bd6; transform: scale(1.02); }
.tagline { text-align: center; color: #8a6aa8; margin-top: -0.6rem; font-style: italic; }
</style>
""", unsafe_allow_html=True)

st.title("🦉 Study Buddy")
st.markdown('<p class="tagline">✨ your pocket-sized professor, living entirely on this laptop ✨</p>',
            unsafe_allow_html=True)
USER_AVATAR, BOT_AVATAR = "🌸", "🦉"


@st.cache_resource
def get_bot():
    return Assistant()


bot = get_bot()


@st.cache_resource
def get_calc():
    try:
        return GradeCalc.from_index()
    except Exception:
        return None


calc = get_calc()

if "messages" not in st.session_state:
    st.session_state.messages = []

PROMPTS = [
    "Explain firewalls in simple terms",
    "Give me 5 exam questions on cryptography",
    "Summarize the main DoS attack types",
    "What's new?",
    "What do I need in cyber security to get 90 overall?",
]

with st.sidebar:
    st.header("🪄 Try asking")
    for p in PROMPTS:
        if st.button(p):
            st.session_state.pending = p
    st.divider()
    choice = st.radio("🧠 How should I think?", ["Fast (FiE)", "Careful (FiD)"])
    bot.mode = "fid" if choice == "Careful (FiD)" else "fie"
    if st.button("🧹 Fresh start"):
        st.session_state.messages = []
        bot.history = []
        st.rerun()
    st.caption("🔒 Everything stays on this laptop.")

for m in st.session_state.messages:
    with st.chat_message(m["role"], avatar=USER_AVATAR if m["role"] == "user" else BOT_AVATAR):
        st.markdown(m["content"])
        if m.get("sources"):
            with st.expander("📚 Where I found this"):
                for s in m["sources"]:
                    st.write(s)

typed = st.chat_input("Ask me anything about your courses, mail or grades... 🌟")
question = st.session_state.pop("pending", None) or typed

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)
    with st.chat_message("assistant", avatar=BOT_AVATAR):
        with st.spinner("🔍 Rummaging through your notes..."):
            planned = calc.answer(question) if calc else None
            if planned:                      # grade maths done in Python, not by the LLM
                answer, hits = planned
            else:
                answer, hits, standalone = bot.ask(question)
        st.markdown(answer)
        sources = [
            f"[{i}] {c['source']} · {c['title'].split(' - ', 1)[-1]} ({s:.2f})"
            for i, (s, c) in enumerate(hits, 1)
        ]
        with st.expander("📚 Where I found this"):
            for s in sources:
                st.write(s)
    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "sources": sources})