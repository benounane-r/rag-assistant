import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
LLM_NAME = "qwen2.5:7b" 

SYSTEM = (
    "You are a study assistant for a university course. Answer using ONLY "
    "the numbered context passages. Give a complete, well-structured answer: "
    "start with a direct answer or definition, then explain the key points, "
    "how it works, and any examples from the passages, in about 4-8 sentences "
    "or a short list. Put citations like [1] or [2] after the claims they "
    "support. If asked for exam or practice questions, write them strictly "
    "about the topic requested, each based on the context, and do not cover "
    "other topics. If the context does not contain the answer, say you "
    "don't know."
    "Do not mention images, figures or slides; explain the content directly."
)
SYSTEM += (
    " Never guess grades, dates, deadlines or numbers. "
    "A course's exam weight (for example '30%') is NOT the student's grade. "
    "If the exact value is not written in the context, say: "
    "\"I couldn't find that in the data I have.\""
)
SYSTEM += " Write maths in plain text only, never LaTeX."

def build_prompt(question, hits):
    blocks = []
    for i, (score, c) in enumerate(hits, 1):
        blocks.append(f"[{i}] ({c['title']})\n{c['text']}")
    context = "\n\n".join(blocks)
    return f"Context:\n{context}\n\nQuestion: {question}\nAnswer:"

def generate(question, hits):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": build_prompt(question, hits)},
    ]
    r = requests.post(
        OLLAMA_URL,
        json={"model": LLM_NAME, "messages": messages, "stream": False,
              "options": {"temperature": 0.2}},
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]


def chat(messages, temperature=0.2,  max_tokens=700):
    r = requests.post(
        OLLAMA_URL,
        json={
            "model": LLM_NAME,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": 4096,
            },
        },
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]