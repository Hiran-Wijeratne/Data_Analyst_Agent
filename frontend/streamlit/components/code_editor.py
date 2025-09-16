"""
Code editor component for manual code execution.
"""
import streamlit as st
import requests
from typing import Optional


class CodeEditor:
    """Code editor component for manual code execution."""
    
    def __init__(self, dataset_id: str):
        self.dataset_id = dataset_id
        self.backend_url = "http://localhost:8000/api"
    
    def render(self):
        """Render the code editor interface."""
        
        st.header("💻 Code Playground")
        
        # Code input
        code_input = st.text_area(
            "Python Code",
            placeholder="""# Example: Basic analysis
print(f"Dataset shape: {df.shape}")
print(f"Columns: {df.columns.tolist()}")
print(df.describe())""",
            height=200,
            help="Write Python code to analyze your dataset. The dataset is available as 'df'."
        )
        
        # Execution controls
        col1, col2, col3 = st.columns([2, 1, 1])
        
        with col1:
            execute_btn = st.button("▶️ Run Code", use_container_width=True)
        
        with col2:
            timeout = st.number_input("Timeout (s)", min_value=5, max_value=60, value=30)
        
        with col3:
            if st.button("🗑️ Clear", use_container_width=True):
                st.rerun()
        
        # Execute code
        if execute_btn and code_input.strip():
            self._execute_code(code_input, timeout)
        
        # Show recent executions
        self._show_recent_executions()
    
    def _execute_code(self, code: str, timeout: int):
        """Execute the provided code."""
        
        try:
            payload = {
                "code": code,
                "dataset_id": self.dataset_id,
                "timeout": timeout
            }
            
            with st.spinner("🔄 Executing code..."):
                response = requests.post(f"{self.backend_url}/execute", json=payload)
            
            if response.status_code == 200:
                result = response.json()
                
                # Store execution result
                if 'manual_executions' not in st.session_state:
                    st.session_state['manual_executions'] = []
                
                st.session_state['manual_executions'].append({
                    'code': code,
                    'result': result,
                    'timestamp': pd.Timestamp.now().isoformat()
                })
                
                # Show result
                self._display_execution_result(result)
                
            else:
                st.error(f"❌ Execution failed: {response.text}")
                
        except Exception as e:
            st.error(f"❌ Error: {e}")
            if st.session_state.get('debug_mode'):
                st.exception(e)
    
    def _display_execution_result(self, result: dict):
        """Display execution result."""
        
        if result['success']:
            st.success("✅ Execution completed!")
            
            # Show output
            if result.get('output'):
                st.subheader("📤 Output")
                st.code(result['output'])
            
            # Show plots
            if result.get('plots'):
                st.subheader("📊 Plots")
                import json
                import plotly.graph_objects as go
                
                try:
                    plot_data = json.loads(result['plots'])
                    fig = go.Figure(plot_data)
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"Error displaying plot: {e}")
            
            # Show result data
            if result.get('result'):
                st.subheader("📋 Result Data")
                st.json(result['result'])
            
            # Execution time
            if result.get('execution_time'):
                st.info(f"⏱️ Execution time: {result['execution_time']:.2f}s")
        
        else:
            st.error("❌ Execution failed!")
            if result.get('error'):
                st.code(result['error'], language='text')
    
    def _show_recent_executions(self):
        """Show recent manual executions."""
        
        if st.session_state.get('manual_executions'):
            with st.expander("📜 Recent Executions"):
                
                executions = st.session_state['manual_executions'][-5:]  # Last 5
                
                for i, execution in enumerate(reversed(executions)):
                    st.markdown(f"**Execution {len(executions) - i}**")
                    st.code(execution['code'][:100] + '...' if len(execution['code']) > 100 else execution['code'])
                    
                    if execution['result']['success']:
                        st.success("✅ Success")
                    else:
                        st.error("❌ Failed")
                    
                    st.markdown("---")