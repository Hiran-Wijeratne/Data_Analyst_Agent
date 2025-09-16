"""
Chat interface component for Streamlit.
"""
import streamlit as st
import pandas as pd
from typing import List, Dict, Any


class ChatInterface:
    """Chat interface component."""
    
    def __init__(self):
        if 'chat_history' not in st.session_state:
            st.session_state['chat_history'] = []
    
    def render(self):
        """Render the chat interface."""
        
        st.header("💬 Chat with Your Data")
        
        # Chat history
        self._render_chat_history()
        
        # Chat input
        self._render_chat_input()
    
    def _render_chat_history(self):
        """Render chat message history."""
        
        # Create chat container
        chat_container = st.container()
        
        with chat_container:
            for message in st.session_state['chat_history']:
                self._render_message(message)
    
    def _render_message(self, message: Dict[str, Any]):
        """Render a single chat message."""
        
        if message['role'] == 'user':
            # User message
            st.markdown(f"""
            <div class="chat-message">
                <strong>You:</strong> {message['content']}
            </div>
            """, unsafe_allow_html=True)
        
        elif message['role'] == 'assistant':
            # Assistant message
            st.markdown(f"""
            <div class="chat-message assistant-message">
                <strong>🤖 Assistant:</strong> {message['content']}
            </div>
            """, unsafe_allow_html=True)
            
            # Show analysis plan if available
            if message.get('analysis_plan'):
                with st.expander("📋 Analysis Plan"):
                    st.write(message['analysis_plan'])
            
            # Show generated code if available
            if message.get('generated_code'):
                with st.expander("💻 Generated Code"):
                    st.code(message['generated_code'], language='python')
    
    def _render_chat_input(self):
        """Render chat input field."""
        
        # Chat input form
        with st.form("chat_form", clear_on_submit=True):
            col1, col2 = st.columns([4, 1])
            
            with col1:
                user_input = st.text_input(
                    "Ask about your data...",
                    placeholder="e.g., 'Show me the correlation between sales and price'",
                    label_visibility="collapsed"
                )
            
            with col2:
                submitted = st.form_submit_button("Send", use_container_width=True)
            
            if submitted and user_input:
                self._handle_user_input(user_input)
    
    def _handle_user_input(self, user_input: str):
        """Handle user input and send to backend."""
        
        # Add user message to history
        st.session_state['chat_history'].append({
            'role': 'user',
            'content': user_input,
            'timestamp': pd.Timestamp.now().isoformat()
        })
        
        # Send to backend (this will be handled by the main app)
        st.session_state['pending_message'] = user_input
        st.rerun()