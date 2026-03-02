import streamlit as st
import re
import random
import os
import json
import google.generativeai as genai
from collections import defaultdict
from typing import List, Dict, Tuple

# ============================================================================
# CONFIGURATION - GEMINI API
# ============================================================================

def load_api_key():
    """Load Gemini API key from .env file."""
    env_path = os.path.join(os.path.dirname(__file__), 'geminikey.env')
    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            for line in f:
                if line.startswith('GEMINI_API_KEY='):
                    return line.split('=')[1].strip()
    return None


# ============================================================================
# HELPER FUNCTIONS - NLP & TEXT PROCESSING
# ============================================================================

def split_into_sentences(text: str) -> List[str]:
    """Split text into sentences."""
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    return sentences


def remove_stopwords(text: str) -> str:
    """Remove common stopwords from text."""
    stopwords = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
        'of', 'by', 'from', 'as', 'is', 'are', 'was', 'were', 'be', 'been',
        'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
        'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that',
        'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they'
    }
    words = text.lower().split()
    filtered = [w for w in words if w not in stopwords and len(w) > 2]
    return ' '.join(filtered)


def convert_to_question(sentence: str) -> str:
    """Convert a declarative sentence to interrogative format."""
    sentence = sentence.strip()
    if sentence.endswith('.'):
        sentence = sentence[:-1]
    
    # Pattern 1: "X is/are Y" -> "What is X?"
    match = re.match(r'([^i]*?)\s+is\s+(.+)', sentence, re.IGNORECASE)
    if match:
        subject = match.group(1).strip()
        return f"What is {subject}?"
    
    match = re.match(r'([^a]*?)\s+are\s+(.+)', sentence, re.IGNORECASE)
    if match:
        subject = match.group(1).strip()
        return f"What are {subject}?"
    
    # Pattern 2: "X refers to Y" -> "What does X refer to?"
    match = re.match(r'([^r]*?)\s+refers?\s+to\s+(.+)', sentence, re.IGNORECASE)
    if match:
        subject = match.group(1).strip()
        return f"What does {subject} refer to?"
    
    # Pattern 3: "X has Y" -> "What does X have?"
    match = re.match(r'([^h]*?)\s+has\s+(.+)', sentence, re.IGNORECASE)
    if match:
        subject = match.group(1).strip()
        return f"What does {subject} have?"
    
    # Pattern 4: "X was discovered/created by Y" -> "Who discovered/created X?"
    match = re.match(r'([^w]*?)\s+was\s+(discovered|created|invented|founded)\s+by\s+(.+)', sentence, re.IGNORECASE)
    if match:
        subject = match.group(1).strip()
        verb = match.group(2).lower()
        return f"Who {verb} {subject}?"
    
    # Pattern 5: "X can/will do Y" -> "What can/will X do?"
    match = re.match(r'([^c]*?)\s+(can|will)\s+(.+)', sentence, re.IGNORECASE)
    if match:
        subject = match.group(1).strip()
        modal = match.group(2).lower()
        return f"What {modal} {subject} do?"
    
    # Default: "Why/How does X happen?" format
    return f"What about {sentence}?"


def extract_keywords(sentence: str) -> List[str]:
    """Extract important keywords from sentence."""
    # Remove common words and extract meaningful terms
    words = sentence.lower().split()
    keywords = [w.strip('.,!?;:') for w in words if len(w) > 3]
    return keywords


def is_valid_declarative_sentence(sentence: str) -> bool:
    """Check if sentence is suitable for question generation."""
    sentence = sentence.lower()
    min_length = 10
    
    if len(sentence) < min_length:
        return False
    
    # Check for key patterns
    patterns = ['is ', 'are ', 'was ', 'were ', 'has ', 'have ', 'can ', 'will ', 'refers to']
    return any(pattern in sentence for pattern in patterns)


def generate_multiple_choices(correct_answer: str, sentence: str) -> List[str]:
    """Generate 4 multiple choice options."""
    choices = [correct_answer]
    
    # Extract keywords to create distractors
    keywords = extract_keywords(sentence)
    
    # Generate plausible distractors
    distractors = [
        f"A partial truth about {keywords[0] if keywords else 'this'}",
        f"Something unrelated to {keywords[0] if len(keywords) > 1 else 'the topic'}",
        f"An alternative interpretation of the statement"
    ]
    
    # Shuffle and select 3 distractors
    random.shuffle(distractors)
    choices.extend(distractors[:3])
    
    random.shuffle(choices)
    return choices


# ============================================================================
# QUESTION GENERATION BY DIFFICULTY
# ============================================================================

def categorize_question_difficulty(sentence: str, question: str) -> str:
    """Categorize question as Easy, Medium, or Hard."""
    word_count = len(sentence.split())
    keyword_count = len(extract_keywords(sentence))
    
    # Simple heuristic based on complexity
    if word_count <= 15 and keyword_count <= 3:
        return "Easy"
    elif word_count <= 25 and keyword_count <= 5:
        return "Medium"
    else:
        return "Hard"


def generate_quiz_questions(text: str, num_per_level: int = 5, warn_callback=None) -> Dict[str, List[Dict]]:
    """Generate quiz questions categorized by difficulty level."""
    sentences = split_into_sentences(text)
    
    # Filter valid sentences
    valid_sentences = [s for s in sentences if is_valid_declarative_sentence(s)]
    
    if len(valid_sentences) < num_per_level * 3:
        if warn_callback:
            warn_callback(f"Only found {len(valid_sentences)} valid sentences. Generating fewer questions.")
        num_per_level = max(1, len(valid_sentences) // 3)
    
    # Categorize sentences
    easy_sentences = []
    medium_sentences = []
    hard_sentences = []
    
    for sentence in valid_sentences:
        question = convert_to_question(sentence)
        difficulty = categorize_question_difficulty(sentence, question)
        
        if difficulty == "Easy":
            easy_sentences.append((sentence, question))
        elif difficulty == "Medium":
            medium_sentences.append((sentence, question))
        else:
            hard_sentences.append((sentence, question))
    
    # Balance the distribution
    all_questions = {
        "Easy": [],
        "Medium": [],
        "Hard": []
    }
    
    # Ensure minimum questions per level
    for level, sentences_list in [("Easy", easy_sentences), ("Medium", medium_sentences), ("Hard", hard_sentences)]:
        for sentence, question in sentences_list[:num_per_level]:
            correct_answer = sentence[:50] + "..." if len(sentence) > 50 else sentence
            choices = generate_multiple_choices(correct_answer, sentence)
            
            all_questions[level].append({
                "question": question,
                "choices": choices,
                "correct_answer": correct_answer,
                "explanation": f"This statement explains that: {sentence}",
                "original_sentence": sentence,
                "keywords": extract_keywords(sentence)
            })
    
    return all_questions


def generate_quiz_questions_with_gemini(text: str, num_questions: int = 20, warn_callback=None) -> List[Dict]:
    """Generate quiz questions using Gemini AI API."""
    api_key = load_api_key()
    
    if not api_key:
        if warn_callback:
            warn_callback("Gemini API key not found. Please check geminikey.env file.")
        return []
    
    try:
        # Configure Gemini API
        genai.configure(api_key=api_key)
        
        # Use gemini-pro model
        model = genai.GenerativeModel('gemini-pro')
        
        # Create prompt for question generation
        prompt = f"""Based on the following study material, generate {num_questions} multiple choice quiz questions. 
For each question, provide:
1. The question text
2. 4 options (A, B, C, D)
3. The correct answer
4. A brief explanation
5. Difficulty level (Easy, Medium, or Hard)

Format the output as a JSON list with this structure:
[{{"question": "...", "options": ["A: ...", "B: ...", "C: ...", "D: ..."], "correct_answer": "A: ...", "explanation": "...", "difficulty": "Easy"}}]

Study Material:
{text}

Generate exactly {num_questions} questions now:"""
        
        # Generate response
        response = model.generate_content(prompt)
        
        # Parse the response
        questions = []
        try:
            # Find JSON array in response
            response_text = response.text
            # Extract JSON array from response
            start_idx = response_text.find('[')
            end_idx = response_text.rfind(']') + 1
            
            if start_idx != -1 and end_idx != 0:
                json_str = response_text[start_idx:end_idx]
                questions = json.loads(json_str)
        except (json.JSONDecodeError, AttributeError):
            # If JSON parsing fails, try to parse manually
            if warn_callback:
                warn_callback("Failed to parse Gemini response. Using fallback generation.")
            return []
        
        return questions
        
    except Exception as e:
        if warn_callback:
            warn_callback(f"Error using Gemini API: {str(e)}")
        return []


# ============================================================================
# STREAMLIT UI & SESSION STATE MANAGEMENT
# ============================================================================

def initialize_session_state():
    """Initialize session state variables."""
    if 'questions' not in st.session_state:
        st.session_state.questions = {}
    if 'current_level' not in st.session_state:
        st.session_state.current_level = "Easy"
    if 'current_question_index' not in st.session_state:
        st.session_state.current_question_index = 0
    if 'scores' not in st.session_state:
        st.session_state.scores = {"Easy": 0, "Medium": 0, "Hard": 0}
    if 'total_attempted' not in st.session_state:
        st.session_state.total_attempted = {"Easy": 0, "Medium": 0, "Hard": 0}
    if 'quiz_started' not in st.session_state:
        st.session_state.quiz_started = False
    if 'quiz_completed' not in st.session_state:
        st.session_state.quiz_completed = False
    if 'wrong_answers' not in st.session_state:
        st.session_state.wrong_answers = []
    if 'selected_answer' not in st.session_state:
        st.session_state.selected_answer = None
    if 'show_result' not in st.session_state:
        st.session_state.show_result = False


def get_weak_topics(wrong_answers: List[Dict]) -> List[str]:
    """Identify weak topics from wrong answers."""
    if not wrong_answers:
        return []
    
    topic_freq = defaultdict(int)
    for answer_data in wrong_answers:
        keywords = answer_data.get("keywords", [])
        for keyword in keywords:
            topic_freq[keyword] += 1
    
    # Sort by frequency and return top keywords
    weak_topics = sorted(topic_freq.items(), key=lambda x: x[1], reverse=True)
    return [topic for topic, _ in weak_topics[:5]]


# ============================================================================
# MAIN STREAMLIT APP
# ============================================================================

def main():
    st.set_page_config(page_title="Grammar Quiz Generator", layout="wide")
    
    st.title("🎓 Adaptive Grammar Quiz Generator")
    st.markdown("---")
    
    initialize_session_state()
    
    # ========================================================================
    # INPUT SECTION
    # ========================================================================
    
    if not st.session_state.quiz_started:
        st.header("📝 Input Your Study Material")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Option 1: Upload File")
            uploaded_file = st.file_uploader("Upload a .txt file", type=["txt"])
            
            input_text = ""
            if uploaded_file is not None:
                input_text = uploaded_file.read().decode("utf-8")
                st.success("File uploaded successfully!")
        
        with col2:
            st.subheader("Option 2: Paste Text")
            pasted_text = st.text_area("Paste your study notes here", height=200)
            if pasted_text:
                input_text = pasted_text
        
        if input_text:
            st.info(f"📊 Input text loaded: {len(input_text)} characters")
            
            if st.button("🎯 Generate Quiz", use_container_width=True, type="primary"):
                with st.spinner("Generating quiz questions..."):
                    st.session_state.questions = generate_quiz_questions(input_text)
                    st.session_state.quiz_started = True
                    st.session_state.current_level = "Easy"
                    st.session_state.current_question_index = 0
                    st.rerun()
        else:
            st.warning("Please upload a file or paste text to generate a quiz.")
    
    # ========================================================================
    # QUIZ SECTION
    # ========================================================================
    
    elif st.session_state.quiz_started and not st.session_state.quiz_completed:
        st.header(f"📚 Quiz - {st.session_state.current_level} Level")
        
        # Get current question
        questions = st.session_state.questions[st.session_state.current_level]
        
        if st.session_state.current_question_index >= len(questions):
            # Move to next level
            levels = ["Easy", "Medium", "Hard"]
            current_idx = levels.index(st.session_state.current_level)
            
            if current_idx < len(levels) - 1:
                st.session_state.current_level = levels[current_idx + 1]
                st.session_state.current_question_index = 0
                st.rerun()
            else:
                st.session_state.quiz_completed = True
                st.rerun()
        
        if st.session_state.current_question_index < len(questions):
            current_q = questions[st.session_state.current_question_index]
            progress = st.session_state.current_question_index + 1
            total = len(questions)
            
            # Progress bar
            st.progress(progress / total)
            st.caption(f"Question {progress} of {total}")
            
            st.markdown("---")
            
            # Display question
            st.subheader(current_q["question"])
            
            # Display choices
            st.write("**Select your answer:**")
            selected = st.radio(
                "Options:",
                options=current_q["choices"],
                key=f"question_{st.session_state.current_level}_{st.session_state.current_question_index}",
                label_visibility="collapsed"
            )
            
            # Submit button
            col1, col2, col3 = st.columns([1, 1, 1])
            
            with col2:
                if st.button("✓ Submit Answer", use_container_width=True, type="primary"):
                    st.session_state.selected_answer = selected
                    st.session_state.show_result = True
            
            # Show result if submitted
            if st.session_state.show_result:
                st.markdown("---")
                is_correct = selected == current_q["correct_answer"]
                
                if is_correct:
                    st.success("✅ Correct Answer!")
                    st.session_state.scores[st.session_state.current_level] += 1
                else:
                    st.error("❌ Wrong Answer!")
                    st.session_state.wrong_answers.append({
                        "question": current_q["question"],
                        "selected": selected,
                        "correct": current_q["correct_answer"],
                        "keywords": current_q["keywords"],
                        "level": st.session_state.current_level
                    })
                
                st.session_state.total_attempted[st.session_state.current_level] += 1
                
                st.info(f"**Correct Answer:** {current_q['correct_answer']}")
                st.write(f"**Explanation:** {current_q['explanation']}")
                
                # Next button
                if st.button("→ Next Question", use_container_width=True):
                    st.session_state.current_question_index += 1
                    st.session_state.show_result = False
                    st.session_state.selected_answer = None
                    st.rerun()
        
        # Score summary
        st.markdown("---")
        st.subheader("📊 Current Score")
        score_cols = st.columns(3)
        with score_cols[0]:
            st.metric("Easy", f"{st.session_state.scores['Easy']}/{st.session_state.total_attempted['Easy']}")
        with score_cols[1]:
            st.metric("Medium", f"{st.session_state.scores['Medium']}/{st.session_state.total_attempted['Medium']}")
        with score_cols[2]:
            st.metric("Hard", f"{st.session_state.scores['Hard']}/{st.session_state.total_attempted['Hard']}")
    
    # ========================================================================
    # RESULTS SECTION
    # ========================================================================
    
    elif st.session_state.quiz_completed:
        st.header("🏆 Quiz Completed!")
        
        st.markdown("---")
        
        # Final scores
        st.subheader("📈 Your Performance")
        
        total_correct = sum(st.session_state.scores.values())
        total_questions = sum(st.session_state.total_attempted.values())
        percentage = (total_correct / total_questions * 100) if total_questions > 0 else 0
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Score", f"{total_correct}/{total_questions}")
        with col2:
            st.metric("Accuracy", f"{percentage:.1f}%")
        with col3:
            if percentage >= 80:
                grade = "A"
            elif percentage >= 70:
                grade = "B"
            elif percentage >= 60:
                grade = "C"
            else:
                grade = "D"
            st.metric("Grade", grade)
        
        # Performance by level
        st.markdown("---")
        st.subheader("Performance by Level")
        
        perf_data = []
        for level in ["Easy", "Medium", "Hard"]:
            attempted = st.session_state.total_attempted[level]
            correct = st.session_state.scores[level]
            level_percentage = (correct / attempted * 100) if attempted > 0 else 0
            perf_data.append({
                "Level": level,
                "Correct": correct,
                "Attempted": attempted,
                "Accuracy": f"{level_percentage:.1f}%"
            })
        
        st.table(perf_data)
        
        # Weak topics
        st.markdown("---")
        st.subheader("🔍 Areas for Improvement")
        
        weak_topics = get_weak_topics(st.session_state.wrong_answers)
        
        if weak_topics:
            st.warning(f"**You need to focus on these topics:** {', '.join(weak_topics).title()}")
            
            st.markdown("**Wrong Answers Summary:**")
            for i, wrong_answer in enumerate(st.session_state.wrong_answers, 1):
                with st.expander(f"{i}. {wrong_answer['question']} ({wrong_answer['level']})"):
                    st.write(f"**Your answer:** {wrong_answer['selected']}")
                    st.write(f"**Correct answer:** {wrong_answer['correct']}")
        else:
            st.success("🎉 Perfect! No weak topics detected. Excellent performance!")
        
        # Restart button
        st.markdown("---")
        if st.button("🔄 Restart Quiz", use_container_width=True, type="primary"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            initialize_session_state()
            st.rerun()


if __name__ == "__main__":
    main()
            
