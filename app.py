import os
import tempfile
import streamlit as st
import nest_asyncio
from dotenv import load_dotenv

from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, Settings, PromptTemplate
from llama_index.llms.google_genai import GoogleGenAI
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

# Allow nested event loops
nest_asyncio.apply()

# Load environment variables
load_dotenv()

st.set_page_config(
    page_title="PDF Question Answering",
    page_icon="📄",
    layout="wide"
)

st.title("📄 PDF Question Answering with Gemini")
st.markdown("Ask questions about your uploaded documents using **Google Gemini** and local embeddings.")

# Sidebar: Configuration
st.sidebar.header("⚙️ Configuration")

# Check environment for API key first
env_api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

if not env_api_key:
    api_key = st.sidebar.text_input(
        "🔑 Gemini API Key:",
        type="password",
        placeholder="Paste your Gemini API key here",
        help="Get your free API key at https://aistudio.google.com"
    )
else:
    api_key = env_api_key

model_choice = st.sidebar.selectbox(
    "Choose Gemini Model:",
    (
        "gemini-3.5-flash-lite (Fast & High Availability)",
        "gemini-3.5-flash (Standard)"
    ),
    index=0
)
model_id = "gemini-3.5-flash-lite" if "flash-lite" in model_choice else "gemini-3.5-flash"

# Answering Mode (Strict vs Hybrid)
answering_mode = st.sidebar.radio(
    "Answering Mode:",
    (
        "Hybrid (Document + General Knowledge)",
        "Strict (Only from Document)"
    ),
    index=0,
    help="Hybrid mode answers from the document first, but will also answer general questions (like 'Virat Kohli') using Gemini's world knowledge."
)

if not api_key:
    st.info("👋 Please enter your **Gemini API Key** in the left sidebar to get started.")
    st.stop()

# Configure LLM & Embeddings (cached to avoid reloading models on every interaction)
@st.cache_resource(show_spinner="Initializing AI models...")
def setup_models(current_model: str, key: str):
    Settings.llm = GoogleGenAI(model=current_model, api_key=key)
    Settings.embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-small-en-v1.5")
    return True

setup_models(model_id, api_key)

st.sidebar.header("📁 Document Source")
source_option = st.sidebar.radio(
    "Choose document input:",
    ("Use sample document (Attention.pdf)", "Upload custom PDF")
)

@st.cache_resource(show_spinner="Reading and indexing document...")
def load_and_index_documents(source_type, uploaded_file_bytes=None, file_name=None):
    if source_type == "sample":
        data_dir = "data"
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
        documents = SimpleDirectoryReader(data_dir).load_data()
    else:
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_file_path = os.path.join(tmp_dir, file_name)
            with open(temp_file_path, "wb") as f:
                f.write(uploaded_file_bytes)
            documents = SimpleDirectoryReader(tmp_dir).load_data()

    if not documents:
        return None

    index = VectorStoreIndex.from_documents(documents)
    return index

index = None

if source_option == "Use sample document (Attention.pdf)":
    if os.path.exists("data"):
        index = load_and_index_documents("sample")
        st.sidebar.success("Loaded 'data/Attention.pdf'")
    else:
        st.sidebar.warning("No files found in data/ directory.")
else:
    uploaded_file = st.sidebar.file_uploader("Upload a PDF", type=["pdf"])
    if uploaded_file is not None:
        index = load_and_index_documents(
            "upload",
            uploaded_file_bytes=uploaded_file.getvalue(),
            file_name=uploaded_file.name
        )
        st.sidebar.success(f"Indexed '{uploaded_file.name}'")

# Helper to create query engine with selected mode
def get_query_engine(current_index, mode):
    if mode.startswith("Hybrid"):
        hybrid_tmpl = (
            "Context information from the uploaded document is below:\n"
            "---------------------\n"
            "{context_str}\n"
            "---------------------\n"
            "Instructions:\n"
            "1. If the answer is found in the document context above, provide a comprehensive, accurate answer based on the document.\n"
            "2. If the answer is NOT in the document context (e.g., questions about other topics, people, history, general facts), "
            "answer the question using your general world knowledge, but clearly state at the beginning: "
            "'(Note: Not mentioned in the document; answering using general knowledge.)\\n\\n'\n\n"
            "Query: {query_str}\n"
            "Answer: "
        )
        return current_index.as_query_engine(similarity_top_k=3, text_qa_template=PromptTemplate(hybrid_tmpl))
    else:
        return current_index.as_query_engine(similarity_top_k=3)

# Chat Interface
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display conversation history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User question input
if prompt := st.chat_input("Ask a question about the document..."):
    if index is None:
        st.warning("Please ensure a document is selected or uploaded first.")
    else:
        # Display user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Analyzing document..."):
                query_engine = get_query_engine(index, answering_mode)
                answer = ""
                try:
                    response = query_engine.query(prompt)
                    answer = str(response)
                except Exception as e:
                    err_text = str(e)
                    if "503" in err_text or "UNAVAILABLE" in err_text:
                        # Attempt automatic fallback if using standard flash
                        if model_id != "gemini-3.5-flash-lite":
                            st.info("⚠️ Gemini 3.5 Flash is experiencing high demand. Automatically falling back to Gemini 3.5 Flash-Lite...")
                            Settings.llm = GoogleGenAI(model="gemini-3.5-flash-lite", api_key=api_key)
                            query_engine = get_query_engine(index, answering_mode)
                            try:
                                response = query_engine.query(prompt)
                                answer = str(response)
                            except Exception as fallback_err:
                                answer = "Google's Gemini servers are experiencing temporary high demand (503). Please wait a few seconds and ask again."
                        else:
                            answer = "Google's Gemini servers are experiencing temporary high demand (503). Please wait a few seconds and try again."
                    else:
                        answer = f"Error processing query: {err_text}"

                st.markdown(answer)

        # Save assistant message
        st.session_state.messages.append({"role": "assistant", "content": answer})
