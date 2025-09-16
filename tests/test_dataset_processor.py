"""
Tests for dataset processor service.
"""
import pytest
import pandas as pd
import io
from unittest.mock import Mock, patch

from app.services.dataset_processor import DatasetProcessor
from app.utils.exceptions import DataProcessingException


class TestDatasetProcessor:
    """Test cases for DatasetProcessor."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.processor = DatasetProcessor()
    
    def test_process_csv_file(self):
        """Test processing a CSV file."""
        csv_content = """name,age,city
Alice,25,New York
Bob,30,London
Carol,35,Tokyo"""
        
        csv_bytes = csv_content.encode('utf-8')
        
        # Test processing
        df, metadata = await self.processor.process_uploaded_file(csv_bytes, "test.csv")
        
        # Assertions
        assert len(df) == 3
        assert len(df.columns) == 3
        assert list(df.columns) == ['name', 'age', 'city']
        assert metadata['rows'] == 3
        assert metadata['columns'] == 3
        assert 'data_types' in metadata
        assert 'summary_stats' in metadata
    
    def test_process_invalid_csv(self):
        """Test processing invalid CSV file."""
        invalid_content = b"invalid,csv,content\x00\x01\x02"
        
        with pytest.raises(DataProcessingException):
            await self.processor.process_uploaded_file(invalid_content, "invalid.csv")
    
    def test_analyze_data_types(self):
        """Test data type analysis."""
        df = pd.DataFrame({
            'numeric': [1, 2, 3, 4, 5],
            'text': ['a', 'b', 'c', 'd', 'e'],
            'date_string': ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05'],
            'categorical': ['red', 'blue', 'red', 'green', 'blue']
        })
        
        data_types = await self.processor._analyze_data_types(df)
        
        assert data_types['numeric'] == 'numeric'
        assert data_types['text'] == 'text'
        assert data_types['categorical'] == 'categorical'
    
    def test_data_quality_analysis(self):
        """Test data quality analysis."""
        df = pd.DataFrame({
            'col1': [1, 2, None, 4, 5],
            'col2': ['a', 'b', 'c', 'd', 'e'],
            'col3': [1, 1, 2, 2, 2]  # Some duplicates
        })
        
        quality_metrics = await self.processor._analyze_data_quality(df)
        
        assert 'completeness' in quality_metrics
        assert 'duplicate_rows' in quality_metrics
        assert quality_metrics['completeness'] < 100  # Due to missing value
        assert isinstance(quality_metrics['potential_issues'], list)
    
    def test_sample_preview_generation(self):
        """Test sample preview generation."""
        df = pd.DataFrame({
            'A': range(100),
            'B': range(100, 200),
            'C': [f"item_{i}" for i in range(100)]
        })
        
        preview = self.processor._generate_sample_preview(df)
        
        assert isinstance(preview, str)
        assert len(preview) > 0
        assert 'A' in preview  # Column name should be in preview
    
    @pytest.mark.asyncio
    async def test_process_excel_file(self):
        """Test processing Excel file."""
        # Create a simple Excel file in memory
        df_original = pd.DataFrame({
            'name': ['Alice', 'Bob', 'Carol'],
            'score': [85, 92, 78],
            'grade': ['B', 'A', 'C']
        })
        
        excel_buffer = io.BytesIO()
        df_original.to_excel(excel_buffer, index=False, engine='openpyxl')
        excel_bytes = excel_buffer.getvalue()
        
        # Test processing
        df, metadata = await self.processor.process_uploaded_file(excel_bytes, "test.xlsx")
        
        # Assertions
        assert len(df) == 3
        assert len(df.columns) == 3
        assert list(df.columns) == ['name', 'score', 'grade']
        assert metadata['rows'] == 3
        assert metadata['columns'] == 3
    
    def test_is_datetime_column(self):
        """Test datetime column detection."""
        # DateTime-like strings
        datetime_series = pd.Series([
            '2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04'
        ])
        assert self.processor._is_datetime_column(datetime_series) == True
        
        # Regular strings
        text_series = pd.Series(['apple', 'banana', 'cherry', 'date'])
        assert self.processor._is_datetime_column(text_series) == False
    
    def test_is_categorical_column(self):
        """Test categorical column detection."""
        # Low cardinality - should be categorical
        categorical_series = pd.Series(['red', 'blue', 'red', 'green', 'blue'] * 10)
        assert self.processor._is_categorical_column(categorical_series) == True
        
        # High cardinality - should not be categorical
        high_cardinality_series = pd.Series([f"item_{i}" for i in range(100)])
        assert self.processor._is_categorical_column(high_cardinality_series) == False
    
    def test_content_hash_consistency(self):
        """Test that content hash is consistent for same data."""
        df1 = pd.DataFrame({'A': [1, 2, 3], 'B': [4, 5, 6]})
        df2 = pd.DataFrame({'A': [1, 2, 3], 'B': [4, 5, 6]})
        
        hash1 = self.processor._calculate_content_hash(df1)
        hash2 = self.processor._calculate_content_hash(df2)
        
        assert hash1 == hash2
        
        # Different data should have different hash
        df3 = pd.DataFrame({'A': [1, 2, 4], 'B': [4, 5, 6]})
        hash3 = self.processor._calculate_content_hash(df3)
        
        assert hash1 != hash3