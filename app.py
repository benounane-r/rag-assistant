import streamlit as st
from src.assistant import Assistant

st.set_page_config(page_title="Private Study Assistant", page_icon="🎓")
st.title("Private Study Assistant")

@st.cache_resource
def get_bot():
    return Assistant()

bot = get_bot()

if "messages" not in st.session_state:
    st.session_state.messages = []

PROMPTS = [
    "Explain firewalls in simple terms",
    "Give me 5 exam questions on cryptography",
    "Summarize the main DoS attack types",
]

with st.sidebar:
    st.header("Prompts")
    for p in PROMPTS:
        if st.button(p):
            st.session_state.pending = p
    st.divider()
    if st.button("New chat"):
        st.session_state.messages = []
        bot.history = []
        st.rerun()
    st.caption("Runs fully on this laptop. No data leaves it.")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            with st.expander("Sources"):
                for s in m["sources"]:
                    st.write(s)

typed = st.chat_input("Ask about your courses...")
question = st.session_state.pop("pending", None) or typed

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching your material..."):
            answer, hits, standalone = bot.ask(question)
        st.markdown(answer)
        sources = [
            f"[{i}] {c['source']} · {c['title'].split(' - ', 1)[-1]} ({s:.2f})"
            for i, (s, c) in enumerate(hits, 1)
        ]
        with st.expander("Sources"):
            for s in sources:
                st.write(s)
    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "sources": sources})