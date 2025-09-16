"""
Dataset processing and analysis service.
"""
import io
import json
import logging
import hashlib
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np
from datetime import datetime

from app.utils.exceptions import DataProcessingException

logger = logging.getLogger(__name__)


class DatasetProcessor:
    """Service for processing and analyzing uploaded datasets."""
    
    def __init__(self):
        self.supported_formats = {'.csv', '.xlsx', '.json', '.tsv'}
        self.max_preview_rows = 5
        self.max_categorical_unique = 50
    
    async def process_uploaded_file(
        self, 
        file_content: bytes, 
        filename: str
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Process uploaded file and extract dataset information.
        
        Args:
            file_content: Raw file bytes
            filename: Original filename
            
        Returns:
            Tuple of (DataFrame, metadata_dict)
        """
        try:
            # Determine file format
            file_ext = self._get_file_extension(filename)
            
            # Load DataFrame based on file type
            df = await self._load_dataframe(file_content, file_ext, filename)
            
            # Generate metadata
            metadata = await self._generate_metadata(df, filename, len(file_content))
            
            logger.info(
                f"Processed dataset: {filename}, shape={df.shape}, "
                f"hash={metadata['content_hash'][:8]}"
            )
            
            return df, metadata
            
        except Exception as e:
            logger.error(f"Failed to process file {filename}: {e}")
            raise DataProcessingException(f"Failed to process file: {e}")
    
    async def _load_dataframe(
        self, 
        file_content: bytes, 
        file_ext: str, 
        filename: str
    ) -> pd.DataFrame:
        """Load DataFrame from file content based on extension."""
        
        if file_ext == '.csv':
            return await self._load_csv(file_content)
        elif file_ext == '.xlsx':
            return await self._load_excel(file_content)
        elif file_ext == '.json':
            return await self._load_json(file_content)
        elif file_ext == '.tsv':
            return await self._load_tsv(file_content)
        else:
            raise DataProcessingException(f"Unsupported file format: {file_ext}")
    
    async def _load_csv(self, file_content: bytes) -> pd.DataFrame:
        """Load CSV file with encoding detection."""
        # Try common encodings
        encodings = ['utf-8', 'latin1', 'cp1252', 'iso-8859-1']
        
        for encoding in encodings:
            try:
                content_str = file_content.decode(encoding)
                df = pd.read_csv(io.StringIO(content_str))
                logger.debug(f"Successfully loaded CSV with {encoding} encoding")
                return df
            except (UnicodeDecodeError, pd.errors.EmptyDataError):
                continue
        
        raise DataProcessingException("Could not decode CSV file with any supported encoding")
    
    async def _load_excel(self, file_content: bytes) -> pd.DataFrame:
        """Load Excel file."""
        try:
            df = pd.read_excel(io.BytesIO(file_content), engine='openpyxl')
            return df
        except Exception as e:
            raise DataProcessingException(f"Failed to load Excel file: {e}")
    
    async def _load_json(self, file_content: bytes) -> pd.DataFrame:
        """Load JSON file."""
        try:
            content_str = file_content.decode('utf-8')
            data = json.loads(content_str)
            
            # Handle different JSON structures
            if isinstance(data, list):
                df = pd.DataFrame(data)
            elif isinstance(data, dict):
                # Try to find the main data array
                if 'data' in data:
                    df = pd.DataFrame(data['data'])
                elif 'records' in data:
                    df = pd.DataFrame(data['records'])
                else:
                    # Assume it's a single record
                    df = pd.DataFrame([data])
            else:
                raise DataProcessingException("Unsupported JSON structure")
            
            return df
        except Exception as e:
            raise DataProcessingException(f"Failed to load JSON file: {e}")
    
    async def _load_tsv(self, file_content: bytes) -> pd.DataFrame:
        """Load TSV (tab-separated values) file."""
        try:
            content_str = file_content.decode('utf-8')
            df = pd.read_csv(io.StringIO(content_str), sep='\t')
            return df
        except Exception as e:
            raise DataProcessingException(f"Failed to load TSV file: {e}")
    
    async def _generate_metadata(
        self, 
        df: pd.DataFrame, 
        filename: str, 
        file_size: int
    ) -> Dict[str, Any]:
        """Generate comprehensive metadata for the dataset."""
        
        # Basic info
        metadata = {
            'filename': filename,
            'file_size': file_size,
            'rows': len(df),
            'columns': len(df.columns),
            'column_names': df.columns.tolist(),
            'content_hash': self._calculate_content_hash(df),
        }
        
        # Data types analysis
        metadata['data_types'] = await self._analyze_data_types(df)
        
        # Column information
        metadata['column_info'] = await self._analyze_columns(df)
        
        # Summary statistics
        metadata['summary_stats'] = await self._generate_summary_stats(df)
        
        # Sample preview
        metadata['sample_preview'] = self._generate_sample_preview(df)
        
        # Data quality metrics
        metadata['data_quality'] = await self._analyze_data_quality(df)
        
        return metadata
    
    async def _analyze_data_types(self, df: pd.DataFrame) -> Dict[str, str]:
        """Analyze and improve data type detection."""
        data_types = {}
        
        for col in df.columns:
            # Get pandas dtype
            pandas_dtype = str(df[col].dtype)
            
            # Enhanced type detection
            if df[col].dtype == 'object':
                # Check if it's datetime
                if self._is_datetime_column(df[col]):
                    data_types[col] = 'datetime'
                # Check if it's categorical
                elif self._is_categorical_column(df[col]):
                    data_types[col] = 'categorical'
                # Check if it's numeric stored as string
                elif self._is_numeric_string(df[col]):
                    data_types[col] = 'numeric_string'
                else:
                    data_types[col] = 'text'
            elif 'int' in pandas_dtype or 'float' in pandas_dtype:
                data_types[col] = 'numeric'
            elif 'bool' in pandas_dtype:
                data_types[col] = 'boolean'
            elif 'datetime' in pandas_dtype:
                data_types[col] = 'datetime'
            else:
                data_types[col] = pandas_dtype
        
        return data_types
    
    async def _analyze_columns(self, df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """Analyze individual columns for detailed information."""
        column_info = {}
        
        for col in df.columns:
            col_data = df[col]
            
            info = {
                'dtype': str(col_data.dtype),
                'non_null_count': int(col_data.count()),
                'null_count': int(col_data.isnull().sum()),
                'null_percentage': float(col_data.isnull().sum() / len(col_data) * 100),
                'unique_count': int(col_data.nunique()),
            }
            
            # Add type-specific analysis
            if col_data.dtype in ['int64', 'float64']:
                info.update({
                    'min': float(col_data.min()) if pd.notna(col_data.min()) else None,
                    'max': float(col_data.max()) if pd.notna(col_data.max()) else None,
                    'mean': float(col_data.mean()) if pd.notna(col_data.mean()) else None,
                    'std': float(col_data.std()) if pd.notna(col_data.std()) else None,
                })
            elif col_data.dtype == 'object':
                # String/categorical analysis
                value_counts = col_data.value_counts().head(10)
                info['top_values'] = value_counts.to_dict()
                
                if info['unique_count'] <= self.max_categorical_unique:
                    info['all_values'] = col_data.unique().tolist()
            
            column_info[col] = info
        
        return column_info
    
    async def _generate_summary_stats(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Generate summary statistics for the dataset."""
        
        stats = {
            'shape': list(df.shape),
            'memory_usage_mb': float(df.memory_usage(deep=True).sum() / 1024 / 1024),
        }
        
        # Numeric columns summary
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            numeric_stats = df[numeric_cols].describe()
            stats['numeric_summary'] = numeric_stats.to_dict()
        
        # Categorical columns summary
        categorical_cols = df.select_dtypes(include=['object']).columns
        if len(categorical_cols) > 0:
            cat_stats = {}
            for col in categorical_cols:
                if df[col].nunique() <= self.max_categorical_unique:
                    cat_stats[col] = df[col].value_counts().head(10).to_dict()
            stats['categorical_summary'] = cat_stats
        
        # Missing data analysis
        missing_data = df.isnull().sum()
        if missing_data.sum() > 0:
            stats['missing_data'] = missing_data[missing_data > 0].to_dict()
        
        return stats
    
    def _generate_sample_preview(self, df: pd.DataFrame) -> str:
        """Generate a sample preview of the dataset."""
        try:
            # Get sample rows
            sample_size = min(self.max_preview_rows, len(df))
            sample = df.head(sample_size)
            
            # Convert to string representation
            return sample.to_string(max_cols=10, max_colwidth=50)
        except Exception as e:
            logger.warning(f"Failed to generate sample preview: {e}")
            return "Sample preview not available"
    
    async def _analyze_data_quality(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze data quality metrics."""
        
        total_cells = df.shape[0] * df.shape[1]
        missing_cells = df.isnull().sum().sum()
        
        quality_metrics = {
            'completeness': float((total_cells - missing_cells) / total_cells * 100),
            'duplicate_rows': int(df.duplicated().sum()),
            'duplicate_percentage': float(df.duplicated().sum() / len(df) * 100),
        }
        
        # Check for potential issues
        issues = []
        
        if quality_metrics['completeness'] < 90:
            issues.append("High missing data rate")
        
        if quality_metrics['duplicate_percentage'] > 5:
            issues.append("High duplicate rate")
        
        # Check for columns with high cardinality
        for col in df.columns:
            if df[col].nunique() == len(df) and len(df) > 100:
                issues.append(f"Column '{col}' has unique values (possible ID column)")
        
        quality_metrics['potential_issues'] = issues
        
        return quality_metrics
    
    def _calculate_content_hash(self, df: pd.DataFrame) -> str:
        """Calculate hash of dataset content for change detection."""
        # Create a hash based on shape and sample of data
        content_str = f"{df.shape}_{df.columns.tolist()}_{df.head().to_string()}"
        return hashlib.md5(content_str.encode()).hexdigest()
    
    def _get_file_extension(self, filename: str) -> str:
        """Get file extension in lowercase."""
        return '.' + filename.lower().split('.')[-1] if '.' in filename else ''
    
    def _is_datetime_column(self, series: pd.Series) -> bool:
        """Check if a string column contains datetime values."""
        try:
            # Try to parse a sample of non-null values
            sample = series.dropna().head(100)
            if len(sample) == 0:
                return False
            
            parsed_count = 0
            for value in sample:
                try:
                    pd.to_datetime(value)
                    parsed_count += 1
                except:
                    pass
            
            # If more than 80% can be parsed as datetime
            return parsed_count / len(sample) > 0.8
        except:
            return False
    
    def _is_categorical_column(self, series: pd.Series) -> bool:
        """Check if a column should be treated as categorical."""
        unique_ratio = series.nunique() / len(series)
        return unique_ratio < 0.5 and series.nunique() <= self.max_categorical_unique
    
    def _is_numeric_string(self, series: pd.Series) -> bool:
        """Check if string column contains numeric values."""
        try:
            sample = series.dropna().head(100)
            if len(sample) == 0:
                return False
            
            numeric_count = 0
            for value in sample:
                try:
                    float(str(value).replace(',', ''))
                    numeric_count += 1
                except:
                    pass
            
            return numeric_count / len(sample) > 0.8
        except:
            return False