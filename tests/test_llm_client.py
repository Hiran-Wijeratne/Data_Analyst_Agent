"""
Tests for LLM client service.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from app.services.llm_client import LLMClient
from app.utils.exceptions import LLMException


class TestLLMClient:
    """Test cases for LLMClient."""
    
    def setup_method(self):
        """Setup test fixtures."""
        with patch('app.services.llm_client.OpenAI'):
            self.client = LLMClient()
    
    @pytest.mark.asyncio
    async def test_chat_completion_success(self):
        """Test successful chat completion."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "Test response"
        mock_response.choices[0].message.role = "assistant"
        mock_response.usage.prompt_tokens = 10
        mock_response.usage.completion_tokens = 5
        mock_response.usage.total_tokens = 15
        mock_response.model = "gpt-4"
        mock_response.created = 1234567890
        
        self.client.client.chat.completions.create = Mock(return_value=mock_response)
        
        messages = [{"role": "user", "content": "Hello"}]
        result = await self.client.chat_completion(messages)
        
        assert result["content"] == "Test response"
        assert result["role"] == "assistant"
        assert result["usage"]["total_tokens"] == 15
        assert result["model"] == "gpt-4"
    
    @pytest.mark.asyncio
    async def test_chat_completion_with_system_prompt(self):
        """Test chat completion with system prompt."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "System response"
        mock_response.choices[0].message.role = "assistant"
        mock_response.usage.prompt_tokens = 20
        mock_response.usage.completion_tokens = 10
        mock_response.usage.total_tokens = 30
        mock_response.model = "gpt-4"
        mock_response.created = 1234567890
        
        self.client.client.chat.completions.create = Mock(return_value=mock_response)
        
        messages = [{"role": "user", "content": "Hello"}]
        system_prompt = "You are a helpful assistant."
        
        result = await self.client.chat_completion(messages, system_prompt=system_prompt)
        
        # Check that create was called with system message
        call_args = self.client.client.chat.completions.create.call_args
        called_messages = call_args[1]['messages']
        
        assert called_messages[0]["role"] == "system"
        assert called_messages[0]["content"] == system_prompt
        assert called_messages[1]["role"] == "user"
        assert called_messages[1]["content"] == "Hello"
    
    @pytest.mark.asyncio
    async def test_chat_completion_failure(self):
        """Test chat completion failure handling."""
        self.client.client.chat.completions.create = Mock(
            side_effect=Exception("API Error")
        )
        
        messages = [{"role": "user", "content": "Hello"}]
        
        with pytest.raises(LLMException):
            await self.client.chat_completion(messages)
    
    @pytest.mark.asyncio
    async def test_generate_analysis_plan(self):
        """Test analysis plan generation."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "I'll analyze the data and create visualizations."
        mock_response.choices[0].message.role = "assistant"
        mock_response.usage.prompt_tokens = 50
        mock_response.usage.completion_tokens = 15
        mock_response.usage.total_tokens = 65
        mock_response.model = "gpt-4"
        mock_response.created = 1234567890
        
        self.client.client.chat.completions.create = Mock(return_value=mock_response)
        
        dataset_info = {
            'rows': 100,
            'columns': 5,
            'column_names': ['A', 'B', 'C', 'D', 'E'],
            'data_types': {'A': 'numeric', 'B': 'text'},
            'sample_preview': 'Sample data...'
        }
        
        plan = await self.client.generate_analysis_plan(
            "Analyze this dataset", 
            dataset_info
        )
        
        assert plan == "I'll analyze the data and create visualizations."
    
    @pytest.mark.asyncio
    async def test_generate_code(self):
        """Test code generation."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = """```python
import pandas as pd
print(df.describe())
```"""
        mock_response.choices[0].message.role = "assistant"
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 30
        mock_response.usage.total_tokens = 130
        mock_response.model = "gpt-4"
        mock_response.created = 1234567890
        
        self.client.client.chat.completions.create = Mock(return_value=mock_response)
        
        dataset_info = {
            'rows': 100,
            'columns': 5,
            'column_names': ['A', 'B', 'C', 'D', 'E'],
            'data_types': {'A': 'numeric', 'B': 'text'}
        }
        
        code = await self.client.generate_code(
            "Perform basic analysis",
            dataset_info,
            "Show me summary statistics"
        )
        
        assert "import pandas as pd" in code
        assert "print(df.describe())" in code
    
    def test_extract_code_from_response(self):
        """Test code extraction from markdown."""
        # Test with python markdown
        response_with_markdown = """```python
import pandas as pd
df.head()
```"""
        extracted = self.client._extract_code_from_response(response_with_markdown)
        assert "import pandas as pd" in extracted
        assert "df.head()" in extracted
        
        # Test with generic markdown
        response_with_generic = """```
import numpy as np
print("Hello")
```"""
        extracted = self.client._extract_code_from_response(response_with_generic)
        assert "import numpy as np" in extracted
        
        # Test without markdown
        response_plain = "import os\nprint('test')"
        extracted = self.client._extract_code_from_response(response_plain)
        assert "import os" in extracted
    
    def test_build_context_message(self):
        """Test context message building."""
        dataset_info = {
            'rows': 1000,
            'columns': 10,
            'column_names': ['col1', 'col2', 'col3'],
            'data_types': {'col1': 'numeric', 'col2': 'text'},
            'sample_preview': 'Sample data preview...'
        }
        
        context_msg = self.client._build_context_message(
            "Analyze the data", 
            dataset_info
        )
        
        assert "1000 rows" in context_msg
        assert "10 columns" in context_msg
        assert "col1, col2, col3" in context_msg
        assert "Analyze the data" in context_msg
        assert "Sample data preview..." in context_msg
    
    def test_system_prompts(self):
        """Test system prompt generation."""
        analysis_prompt = self.client._get_analysis_system_prompt()
        assert "expert data analyst" in analysis_prompt.lower()
        assert "brief" in analysis_prompt.lower()
        
        code_prompt = self.client._get_code_generation_system_prompt()
        assert "python code" in code_prompt.lower()
        assert "pandas" in code_prompt.lower()
        assert "safe imports" in code_prompt.lower()