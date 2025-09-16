"""
Dataset viewer component for Streamlit.
"""
import streamlit as st
import pandas as pd
import plotly.express as px
from typing import Dict, Any


class DatasetViewer:
    """Dataset viewer component."""
    
    def __init__(self, dataset_info: Dict[str, Any]):
        self.dataset_info = dataset_info
    
    def render(self):
        """Render the dataset viewer."""
        
        st.header("📊 Dataset Overview")
        
        # Dataset metrics
        self._render_metrics()
        
        # Column information
        self._render_column_info()
        
        # Data quality metrics
        self._render_data_quality()
    
    def _render_metrics(self):
        """Render dataset metrics."""
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                "Rows",
                f"{self.dataset_info['rows']:,}",
                help="Number of rows in the dataset"
            )
        
        with col2:
            st.metric(
                "Columns", 
                self.dataset_info['columns'],
                help="Number of columns in the dataset"
            )
        
        with col3:
            file_size_mb = self.dataset_info['file_size'] / 1024 / 1024
            st.metric(
                "Size",
                f"{file_size_mb:.1f} MB",
                help="File size in megabytes"
            )
    
    def _render_column_info(self):
        """Render column information."""
        
        with st.expander("📋 Column Details", expanded=True):
            if 'metadata' in self.dataset_info:
                metadata = self.dataset_info['metadata']
                
                if 'data_types' in metadata:
                    # Create DataFrame for column info
                    column_data = []
                    for col, dtype in metadata['data_types'].items():
                        column_data.append({
                            'Column': col,
                            'Type': dtype,
                            'Non-Null Count': 'N/A',  # Would need actual data
                            'Unique Values': 'N/A'    # Would need actual data
                        })
                    
                    df_cols = pd.DataFrame(column_data)
                    st.dataframe(df_cols, use_container_width=True, hide_index=True)
                else:
                    st.info("Column information not available")
            else:
                st.info("No detailed metadata available")
    
    def _render_data_quality(self):
        """Render data quality information."""
        
        with st.expander("🔍 Data Quality"):
            if 'metadata' in self.dataset_info and 'data_quality' in self.dataset_info['metadata']:
                quality = self.dataset_info['metadata']['data_quality']
                
                # Quality metrics
                col1, col2 = st.columns(2)
                
                with col1:
                    completeness = quality.get('completeness', 0)
                    st.metric(
                        "Data Completeness",
                        f"{completeness:.1f}%",
                        help="Percentage of non-missing values"
                    )
                
                with col2:
                    duplicates = quality.get('duplicate_percentage', 0)
                    st.metric(
                        "Duplicate Rows",
                        f"{duplicates:.1f}%",
                        help="Percentage of duplicate rows"
                    )
                
                # Potential issues
                if 'potential_issues' in quality and quality['potential_issues']:
                    st.warning("⚠️ Potential Issues:")
                    for issue in quality['potential_issues']:
                        st.write(f"• {issue}")
                else:
                    st.success("✅ No major data quality issues detected")
            else:
                st.info("Data quality analysis not available")