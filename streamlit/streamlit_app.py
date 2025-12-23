import streamlit as st
import requests
import json
import websocket
import threading

API_BASE = "http://localhost:8000"
REQUEST_TIMEOUT = 60

st.set_page_config(page_title="Agentic Hiring Ops", layout="wide")

# -------------------- Session State --------------------

if "candidate" not in st.session_state:
    st.session_state.candidate = None

if "messages" not in st.session_state:
    st.session_state.messages = []

if "stream_text" not in st.session_state:
    st.session_state.stream_text = ""


# -------------------- Helper Functions --------------------

def check_backend_connection():
    """Check if backend is accessible."""
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def show_backend_error():
    """Display backend connection error."""
    st.error("""
    ⚠️ **Backend server is not running!**
    
    Please start the backend server:
    
    1. Open a new terminal
    2. Navigate to the backend directory:
       ```
       cd backend
       ```
    3. Activate virtual environment:
       ```
       source .venv/bin/activate
       ```
    4. Start the server:
       ```
       uvicorn app.main:app --reload --port 8000
       ```
    5. Refresh this page
    """)


# -------------------- API Helpers --------------------

def create_candidate(name, email, resume_text):
    payload = {
        "name": name,
        "email": email,
        "resume_text": resume_text
    }
    try:
        r = requests.post(
            f"{API_BASE}/api/v1/hires/candidates",
            json=payload,
            timeout=REQUEST_TIMEOUT
        )
        r.raise_for_status()
        return r.json()
    except requests.exceptions.Timeout:
        st.error("⏱️ Request timed out. The server might be processing a large request.")
        return None
    except requests.exceptions.ConnectionError:
        show_backend_error()
        return None
    except requests.exceptions.HTTPError as e:
        try:
            error_msg = e.response.json().get('detail', str(e))
        except Exception:
            error_msg = f"Status {e.response.status_code}: {e.response.text}"
        st.error(f"❌ Error: {error_msg}")
        return None
    except Exception as e:
        st.error(f"❌ Unexpected error: {str(e)}")
        return None


def upload_resume(file, candidate_name):
    try:
        files = {
            "file": (file.name, file.getvalue(), file.type)
        }
        data = {
            "candidate_name": candidate_name
        }

        r = requests.post(
            f"{API_BASE}/api/v1/hires/upload",
            files=files,
            data=data,
            timeout=REQUEST_TIMEOUT
        )
        r.raise_for_status()
        return r.json()
    except requests.exceptions.Timeout:
        st.error("⏱️ Upload timed out. File might be too large.")
        return None
    except requests.exceptions.ConnectionError:
        show_backend_error()
        return None
    except requests.exceptions.HTTPError as e:
        try:
            error_msg = e.response.json().get('detail', str(e))
        except Exception:
            error_msg = f"Status {e.response.status_code}: {e.response.text}"
        st.error(f"❌ Error: {error_msg}")
        return None
    except Exception as e:
        st.error(f"❌ Unexpected error: {str(e)}")
        return None


def chat_with_agent(candidate_id, message):
    try:
        r = requests.post(
            f"{API_BASE}/api/v1/hires/chat",
            json={
                "message": message,
                "candidate_id": candidate_id
            },
            timeout=REQUEST_TIMEOUT
        )
        r.raise_for_status()
        return r.json()
    except requests.exceptions.Timeout:
        st.error("⏱️ Chat request timed out.")
        return None
    except requests.exceptions.ConnectionError:
        show_backend_error()
        return None
    except requests.exceptions.HTTPError as e:
        try:
            error_msg = e.response.json().get('detail', str(e))
        except Exception:
            error_msg = f"Status {e.response.status_code}: {e.response.text}"
        st.error(f"❌ Error: {error_msg}")
        return None
    except Exception as e:
        st.error(f"❌ Unexpected error: {str(e)}")
        return None


def match_candidates(job_description):
    try:
        r = requests.post(
            f"{API_BASE}/api/v1/hires/match",
            params={"job_description": job_description},
            timeout=REQUEST_TIMEOUT
        )
        r.raise_for_status()
        return r.json()
    except requests.exceptions.Timeout:
        st.error("⏱️ Matching request timed out.")
        return None
    except requests.exceptions.ConnectionError:
        show_backend_error()
        return None
    except requests.exceptions.HTTPError as e:
        try:
            error_msg = e.response.json().get('detail', str(e))
        except Exception:
            error_msg = f"Status {e.response.status_code}: {e.response.text}"
        st.error(f"❌ Error: {error_msg}")
        return None
    except Exception as e:
        st.error(f"❌ Unexpected error: {str(e)}")
        return None


def stream_summary(candidate_id, on_chunk):
    ws_url = f"ws://localhost:8000/api/v1/hires/ws/agent/{candidate_id}"

    def on_message(ws, message):
        data = json.loads(message)
        if "chunk" in data:
            on_chunk(data["chunk"])

    def on_open(ws):
        ws.send(json.dumps({"op": "start"}))

    ws = websocket.WebSocketApp(
        ws_url,
        on_open=on_open,
        on_message=on_message,
    )

    t = threading.Thread(target=ws.run_forever, daemon=True)
    t.start()


# -------------------- UI --------------------

st.title("🤖 Agentic Hiring Ops")

# Check backend connection
if not check_backend_connection():
    show_backend_error()
    st.stop()

# Show connection status
st.success("✅ Connected to backend server")

left, right = st.columns([1, 2])

# -------------------- LEFT: Candidate Setup --------------------

with left:
    st.subheader("👤 Candidate Setup")

    name = st.text_input("Name")
    email = st.text_input("Email")

    resume_text = st.text_area(
        "Resume Content",
        value=st.session_state.get("extracted_resume_text", ""),
        height=200,
    )
    
    uploaded_file = st.file_uploader("Upload Resume File", type=["pdf", "txt", "docx"])

    col1, col2 = st.columns(2)

    with col1:
        if st.button("📤 Upload Resume"):
            if not uploaded_file or not name:
                st.warning("Please provide a Name and select a file first.")
            else:
                with st.spinner("Uploading and processing resume..."):
                    res = upload_resume(uploaded_file, name)
                    
                    if res:
                        st.session_state.extracted_resume_text = res["extracted_text"]
                        st.success(f"✅ Uploaded: {res['filename']}")
                        st.info(f"📄 Extracted {len(res['extracted_text'])} characters")
                        st.rerun()

    with col2:
        if st.button("✅ Create Candidate"):
            if not name or not email:
                st.error("Name and Email are required")
            else:
                with st.spinner("Creating candidate..."):
                    candidate = create_candidate(name, email, resume_text)
                    
                    if candidate:
                        st.session_state.candidate = candidate
                        st.session_state.messages = [
                            {
                                "role": "system",
                                "text": f"Candidate created (score: {candidate.get('score', 'pending')})",
                            }
                        ]
                        st.success(f"✅ Active Candidate: {candidate['name']}")
                        st.rerun()

    if st.session_state.candidate:
        st.info(f"🟢 Active: {st.session_state.candidate['name']}")


# -------------------- RIGHT: Chat --------------------

with right:
    st.subheader("📄 Paste Job Description")

    job_description = st.text_area("Job Description", height=250)

    if st.button("🔍 Find Best Candidate"):
        if not job_description:
            st.warning("Please enter a job description")
        else:
            with st.spinner("Matching candidates..."):
                result = match_candidates(job_description)
                
                if result:
                    best = result["best_candidate"]
                    st.success(f"🏆 **Best Candidate:** **{best['name']}**  \n**Score:** **{best['score']:.1f}**")

                    if best.get("reasons"):
                        st.markdown("**Relevance:**")
                        for r in best["reasons"]:
                            st.markdown(f"- {r}")
                    
                    # Show top 3
                    if len(result.get("all_candidates", [])) > 1:
                        with st.expander("View All Top Matches"):
                            for idx, candidate in enumerate(result["all_candidates"][:3], 1):
                                st.markdown(f"**{idx}. {candidate['name']}** - Score: {candidate['score']:.1f}")
                                for reason in candidate.get("reasons", [])[:2]:
                                    st.markdown(f"   - {reason}")

    st.subheader("💬 Agent Chat")

    chat_box = st.container(height=420)

    with chat_box:
        for m in st.session_state.messages:
            if m["role"] == "user":
                st.markdown(f"**🧑 You:** {m['text']}")
            elif m["role"] == "agent":
                st.markdown(f"**🤖 Agent:** {m['text']}")
            else:
                st.markdown(f"_{m['text']}_")

        if st.session_state.stream_text:
            st.markdown("**📡 Streaming:**")
            st.code(st.session_state.stream_text)

    prompt = st.text_input(
        "Ask the agent",
        placeholder="Summarize this candidate or ask a question",
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button("➡️ Ask Agent"):
            if not st.session_state.candidate:
                st.warning("Create a candidate first")
            else:
                msg = prompt or "Summarize the candidate resume and strengths."
                st.session_state.messages.append({"role": "user", "text": msg})

                with st.spinner("Thinking..."):
                    res = chat_with_agent(
                        st.session_state.candidate["id"],
                        msg
                    )
                    
                    if res:
                        st.session_state.messages.append(
                            {"role": "agent", "text": res["agent_response"]}
                        )
                        st.rerun()

    with col2:
        if st.button("📡 Stream Summary"):
            if not st.session_state.candidate:
                st.warning("Create a candidate first")
            else:
                st.session_state.stream_text = ""

                def on_chunk(chunk):
                    st.session_state.stream_text += chunk
                    st.rerun()

                with st.spinner("Starting stream..."):
                    try:
                        stream_summary(
                            st.session_state.candidate["id"],
                            on_chunk,
                        )
                    except Exception as e:
                        st.error(f"Streaming failed: {str(e)}")
