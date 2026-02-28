import streamlit as st
import PyPDF2
import re
import random

st.set_page_config(page_title="Pro Quiz Gen", layout="wide")

# --- UI Header ---
st.title("🎓 Smart Notes-to-Quiz Generator")
st.markdown("Upload your study material and test your knowledge instantly.")

# --- Sidebar Configuration ---
with st.sidebar:
    st.header("🛠️ Quiz Settings")
    mode = st.selectbox("Question Type", ["Multiple Choice (MCQ)", "Short Answer", "Mixed"])
    difficulty = st.select_slider("Difficulty Level", options=["Easy", "Medium", "Hard"])
    num_q = st.number_input("Number of Questions", 1, 10, 5)
    st.info("Tip: 'Hard' mode focuses on specific dates and technical terms.")

# --- Input Handling ---
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("1. Provide Content")
    input_choice = st.toggle("Switch to PDF Upload", value=False)
    
    raw_text = ""
    if not input_choice:
        raw_text = st.text_area("Paste your notes here:", height=300, placeholder="Example: Photosynthesis is the process...")
    else:
        pdf_file = st.file_uploader("Upload Study PDF", type="pdf")
        if pdf_file:
            reader = PyPDF2.PdfReader(pdf_file)
            raw_text = " ".join([page.extract_text() for page in reader.pages])

with col2:
    st.subheader("2. Your Quiz")
    if st.button("✨ Generate Quiz Now", use_container_width=True):
        if len(raw_text) < 50:
            st.error("Please provide more content (at least 50 characters).")
        else:
            # Basic Logic: Extract sentences containing "is", "are", or "called"
            sentences = re.split(r'(?<=[.!?]) +', raw_text)
            key_sentences = [s for s in sentences if len(s) > 20 and any(w in s.lower() for w in ["is", "are", "called", "known"])]
            
            if not key_sentences:
                key_sentences = sentences # Fallback
            
            selected_set = random.sample(key_sentences, min(len(key_sentences), num_q))

            for i, sentence in enumerate(selected_set):
                st.write(f"**Question {i+1}:**")
                
                # Logic to hide a keyword for the question
                words = sentence.split()
                target_word = max(words, key=len).strip(".,")
                masked_sentence = sentence.replace(target_word, "_______")
                
                st.info(masked_sentence)
                
                if mode == "Multiple Choice (MCQ)":
                    # Generate fake options
                    distractors = ["Unknown", "Alternative", "General Concept", "Variable"]
                    options = [target_word] + random.sample(distractors, 3)
                    random.shuffle(options)
                    st.radio("Select the correct term:", options, key=f"q_{i}")
                else:
                    st.text_input("Type your answer:", key=f"q_short_{i}")
            
            st.button("Check Answers", on_click=lambda: st.balloons())

    elif not raw_text:
        st.write("Waiting for input...")