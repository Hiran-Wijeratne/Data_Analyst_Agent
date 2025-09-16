"""
Streamlit frontend for Data Analyst Agent.
"""
import os
import json
import logging
import requests
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from io import StringIO
from typing import Optional, Dict, Any

from components.chat import ChatInterface
from components.dataset_viewer import DatasetViewer
from components.code_editor import CodeEditor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
API_BASE = f"{BACKEND_URL}/api"

# Page config
st.set_page_config(
    page_title="Data Analyst Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
.main-header {
    padding: 1rem 0;
    background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
    color: white;
    border-radius: 10px;
    margin-bottom: 1rem;
    text-align: center;
}

.chat-message {
    padding: 1rem;
    margin: 0.5rem 0;
    border-radius: 10px;
    border-left: 4px solid #667eea;
    background-color: #f8f9fa;
}

.assistant-message {
    border-left-color: #28a745;
    background-color: #e8f5e8;
}

.code-block {
    background-color: #f8f9fa;
    border: 1px solid #e9ecef;
    border-radius: 5px;
    padding: 1rem;
    font-family: 'Courier New', monospace;
}

.metric-card {
    background-color: white;
    padding: 1rem;
    border-radius: 8px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    margin: 0.5rem 0;
}
</style>
""", unsafe_allow_html=True)


def main():
    """Main Streamlit application."""
    
    # Header
    st.markdown("""
    <div class="main-header">
        <h1>📊 Data Analyst Agent</h1>
        <p>AI-Powered Conversational Data Analysis</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Sidebar
    setup_sidebar()
    
    # Main content
    if st.session_state.get('current_dataset'):
        show_analysis_interface()
    else:
        show_welcome_screen()


def setup_sidebar():
    """Setup sidebar with controls and dataset upload."""
    
    with st.sidebar:
        st.header("🔧 Controls")
        
        # API Key input
        api_key = st.text_input(
            "OpenAI API Key",
            type="password",
            help="Required for AI analysis features"
        )
        if api_key:
            st.session_state['api_key'] = api_key
        
        # Debug toggle
        debug_mode = st.toggle("Debug Mode", value=False)
        st.session_state['debug_mode'] = debug_mode
        
        st.divider()
        
        # Dataset upload
        st.header("📁 Dataset Upload")
        uploaded_file = st.file_uploader(
            "Choose a file",
            type=['csv', 'xlsx', 'json'],
            help="Upload CSV, Excel, or JSON files"
        )
        
        if uploaded_file and st.button("Process Dataset"):
            upload_dataset(uploaded_file)
        
        # Current dataset info
        if st.session_state.get('current_dataset'):
            st.divider()
            show_dataset_info()
        
        # Quick actions
        if st.session_state.get('current_dataset'):
            st.divider()
            st.header("⚡ Quick Actions")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("📈 EDA", use_container_width=True):
                    send_quick_message("Perform exploratory data analysis on this dataset")
                
                if st.button("🧪 Statistical Tests", use_container_width=True):
                    send_quick_message("Run appropriate statistical tests on this data")
            
            with col2:
                if st.button("🤖 ML Baseline", use_container_width=True):
                    send_quick_message("Build a baseline machine learning model")
                
                if st.button("📊 Visualizations", use_container_width=True):
                    send_quick_message("Create insightful visualizations for this dataset")


def show_welcome_screen():
    """Show welcome screen when no dataset is loaded."""
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.markdown("""
        ## Welcome to Data Analyst Agent! 👋
        
        This AI-powered platform helps you analyze datasets through natural language conversations.
        
        ### 🚀 Getting Started
        1. **Upload a dataset** using the sidebar
        2. **Set your OpenAI API key** in the sidebar  
        3. **Start chatting** about your data analysis needs
        
        ### 💡 What you can do:
        - **Exploratory Data Analysis**: "Analyze this dataset and show key insights"
        - **Statistical Testing**: "Run a t-test comparing these two groups"
        - **Machine Learning**: "Build a predictive model for the target variable"
        - **Custom Analysis**: "Show me correlations between numeric variables"
        
        ### 📊 Sample Queries to Try:
        """)
        
        sample_queries = [
            "What are the key patterns in this dataset?",
            "Create visualizations for the most important relationships",
            "Are there any outliers I should be aware of?",
            "Build a machine learning model to predict [target_column]",
            "Compare the distributions of [column1] vs [column2]",
            "What statistical tests should I run on this data?"
        ]
        
        for query in sample_queries:
            st.markdown(f"- *{query}*")
        
        st.info("💡 **Tip**: Upload the sample dataset from `sample_data/sample.csv` to get started quickly!")


def show_analysis_interface():
    """Show main analysis interface with chat and results."""
    
    # Main layout
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Chat interface
        chat_interface = ChatInterface()
        chat_interface.render()
    
    with col2:
        # Dataset viewer
        dataset_viewer = DatasetViewer(st.session_state['current_dataset'])
        dataset_viewer.render()
        
        # Code editor for manual code execution
        st.divider()
        code_editor = CodeEditor(st.session_state['current_dataset']['id'])
        code_editor.render()


def upload_dataset(uploaded_file):
    """Upload dataset to backend."""
    
    try:
        with st.spinner("Processing dataset..."):
            files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
            
            response = requests.post(f"{API_BASE}/upload", files=files)
            
            if response.status_code == 200:
                result = response.json()
                st.session_state['current_dataset'] = result
                st.session_state['dataset_id'] = result['dataset_id']
                
                # Initialize conversation
                if 'conversation_id' not in st.session_state:
                    import uuid
                    st.session_state['conversation_id'] = str(uuid.uuid4())
                
                st.success(f"✅ Dataset processed successfully!")
                st.rerun()
            else:
                st.error(f"❌ Upload failed: {response.text}")
                
    except Exception as e:
        st.error(f"❌ Upload error: {e}")
        if st.session_state.get('debug_mode'):
            st.exception(e)


def show_dataset_info():
    """Show current dataset information in sidebar."""
    
    dataset = st.session_state['current_dataset']
    
    st.markdown("### 📋 Current Dataset")
    st.markdown(f"**File**: {dataset['filename']}")
    st.markdown(f"**Shape**: {dataset['rows']:,} rows × {dataset['columns']} columns")
    st.markdown(f"**Size**: {dataset['file_size'] / 1024 / 1024:.1f} MB")
    
    # Show column types
    if 'metadata' in dataset and 'data_types' in dataset['metadata']:
        with st.expander("Column Types"):
            for col, dtype in dataset['metadata']['data_types'].items():
                st.text(f"{col}: {dtype}")


def send_quick_message(message: str):
    """Send a quick message to the chat."""
    
    if 'conversation_id' not in st.session_state:
        import uuid
        st.session_state['conversation_id'] = str(uuid.uuid4())
    
    # Add to chat history
    if 'chat_history' not in st.session_state:
        st.session_state['chat_history'] = []
    
    st.session_state['chat_history'].append({
        'role': 'user',
        'content': message,
        'timestamp': pd.Timestamp.now().isoformat()
    })
    
    # Send to backend
    send_chat_message(message)


def send_chat_message(message: str):
    """Send chat message to backend."""
    
    try:
        payload = {
            "message": message,
            "conversation_id": st.session_state.get('conversation_id'),
            "dataset_id": st.session_state.get('dataset_id'),
            "context": {}
        }
        
        with st.spinner("🤔 Analyzing..."):
            response = requests.post(f"{API_BASE}/chat", json=payload)
        
        if response.status_code == 200:
            result = response.json()
            
            # Add assistant response to history
            st.session_state['chat_history'].append({
                'role': 'assistant',
                'content': result['response'],
                'analysis_plan': result.get('analysis_plan'),
                'generated_code': result.get('generated_code'),
                'timestamp': pd.Timestamp.now().isoformat()
            })
            
            # Execute code if generated
            if result.get('generated_code'):
                execute_generated_code(result['generated_code'])
            
            st.rerun()
        else:
            st.error(f"❌ Chat error: {response.text}")
            
    except Exception as e:
        st.error(f"❌ Communication error: {e}")
        if st.session_state.get('debug_mode'):
            st.exception(e)


def execute_generated_code(code: str):
    """Execute generated code and show results."""
    
    try:
        payload = {
            "code": code,
            "dataset_id": st.session_state.get('dataset_id'),
            "timeout": 30
        }
        
        with st.spinner("🔄 Executing analysis..."):
            response = requests.post(f"{API_BASE}/execute", json=payload)
        
        if response.status_code == 200:
            result = response.json()
            
            if result['success']:
                # Store execution result
                if 'execution_results' not in st.session_state:
                    st.session_state['execution_results'] = []
                
                st.session_state['execution_results'].append({
                    'code': code,
                    'result': result,
                    'timestamp': pd.Timestamp.now().isoformat()
                })
                
                st.success("✅ Analysis completed!")
                
                # Show results in expandable section
                with st.expander("📊 Analysis Results", expanded=True):
                    if result.get('plots'):
                        st.plotly_chart(json.loads(result['plots']))
                    
                    if result.get('output'):
                        st.code(result['output'])
                    
                    if result.get('result'):
                        st.json(result['result'])
            else:
                st.error(f"❌ Execution failed: {result.get('error', 'Unknown error')}")
        else:
            st.error(f"❌ Execution request failed: {response.text}")
            
    except Exception as e:
        st.error(f"❌ Execution error: {e}")
        if st.session_state.get('debug_mode'):
            st.exception(e)


if __name__ == "__main__":
    main()