import streamlit as st
import PyPDF2
import re
import random
import pandas as pd

st.set_page_config(page_title="Pro Quiz Gen", layout="wide")

# Initialize session state for accuracy tracking
if 'accuracy_history' not in st.session_state:
    st.session_state.accuracy_history = []
if 'current_quiz_answers' not in st.session_state:
    st.session_state.current_quiz_answers = {}
if 'generated_questions' not in st.session_state:
    st.session_state.generated_questions = []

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
        raw_text = ""  # Initialize raw_text for PDF mode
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

            # Store questions and correct answers in session state
            st.session_state.generated_questions = []
            st.session_state.current_quiz_answers = {}
            
            for i, sentence in enumerate(selected_set):
                st.write(f"**Question {i+1}:**")
                
                # Logic to hide a keyword for the question
                words = sentence.split()
                target_word = max(words, key=len).strip(".,")
                masked_sentence = sentence.replace(target_word, "_______")
                
                st.info(masked_sentence)
                
                # Store the correct answer
                st.session_state.generated_questions.append({
                    'question_num': i + 1,
                    'correct_answer': target_word,
                    'difficulty': difficulty
                })
                
                if mode == "Multiple Choice (MCQ)":
                    # Generate fake options
                    distractors = ["Unknown", "Alternative", "General Concept", "Variable"]
                    options = [target_word] + random.sample(distractors, 3)
                    random.shuffle(options)
                    st.session_state.current_quiz_answers[i] = st.radio(
                        "Select the correct term:", options, key=f"q_{i}"
                    )
                else:
                    st.session_state.current_quiz_answers[i] = st.text_input(
                        "Type your answer:", key=f"q_short_{i}"
                    )

    elif not raw_text:
        st.write("Waiting for input...")

# --- Submit Answers and Show Accuracy Graph ---
if st.session_state.generated_questions and st.button("✅ Submit Answers", use_container_width=True):
    correct_count = 0
    total_questions = len(st.session_state.generated_questions)
    
    # Calculate accuracy
    for i, q_info in enumerate(st.session_state.generated_questions):
        user_answer = st.session_state.current_quiz_answers.get(i, "")
        correct_answer = q_info['correct_answer']
        
        # Check if answer is correct (case-insensitive for text input)
        if isinstance(user_answer, str):
            if user_answer.strip().lower() == correct_answer.lower():
                correct_count += 1
        elif user_answer == correct_answer:
            correct_count += 1
    
    accuracy_percentage = (correct_count / total_questions) * 100 if total_questions > 0 else 0
    
    # Save to accuracy history
    st.session_state.accuracy_history.append({
        'session': len(st.session_state.accuracy_history) + 1,
        'accuracy': accuracy_percentage,
        'difficulty': difficulty,
        'total_questions': total_questions,
        'correct': correct_count
    })
    
    # Display results
    st.success(f"🎉 You got {correct_count} out of {total_questions} correct! Accuracy: {accuracy_percentage:.1f}%")
    st.balloons()

# --- Accuracy Graph Section ---
if st.session_state.accuracy_history:
    st.markdown("---")
    st.subheader("📊 Your Accuracy Levels")
    
    # Create dataframe for visualization
    df = pd.DataFrame(st.session_state.accuracy_history)
    
    # Display metrics
    col_m1, col_m2, col_m3 = st.columns(3)
    with col_m1:
        avg_accuracy = df['accuracy'].mean()
        st.metric("Average Accuracy", f"{avg_accuracy:.1f}%")
    with col_m2:
        total_quizzes = len(df)
        st.metric("Quizzes Taken", total_quizzes)
    with col_m3:
        best_accuracy = df['accuracy'].max()
        st.metric("Best Accuracy", f"{best_accuracy:.1f}%")
    
    # Bar chart for accuracy over sessions
    st.bar_chart(data=df.set_index('session')['accuracy'], use_container_width=True)
    
    # Show detailed breakdown by difficulty
    if len(df) > 0:
        st.write("**Accuracy by Difficulty Level:**")
        difficulty_avg = df.groupby('difficulty')['accuracy'].mean()
        st.bar_chart(difficulty_avg, use_container_width=True)
    
    # Show historical data table
    with st.expander("📋 View History Details"):
        st.dataframe(df, use_container_width=True)
    
    # Option to clear history
    if st.button("🗑️ Clear Accuracy History"):
        st.session_state.accuracy_history = []
        st.session_state.generated_questions = []
        st.session_state.current_quiz_answers = {}
        st.rerun()
