"""
OpenAI GPT-4 client with retry logic and token usage tracking.
"""
import json
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.config import settings
from app.utils.exceptions import LLMException

logger = logging.getLogger(__name__)


class LLMClient:
    """OpenAI GPT-4 client with retry logic and usage tracking."""
    
    def __init__(self):
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.max_tokens = settings.openai_max_tokens
        self.temperature = settings.openai_temperature
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True
    )
    async def chat_completion(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Create a chat completion with retry logic.
        
        Args:
            messages: List of message dictionaries
            system_prompt: Optional system prompt to prepend
            temperature: Override default temperature
            max_tokens: Override default max tokens
            
        Returns:
            Dictionary containing response and usage info
        """
        try:
            # Prepare messages
            formatted_messages = []
            
            if system_prompt:
                formatted_messages.append({"role": "system", "content": system_prompt})
            
            formatted_messages.extend(messages)
            
            # Log request (without full content for privacy)
            logger.info(f"OpenAI request: model={self.model}, messages_count={len(formatted_messages)}")
            
            # Make API call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=formatted_messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
            )
            
            # Extract response data
            result = {
                "content": response.choices[0].message.content,
                "role": response.choices[0].message.role,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens,
                },
                "model": response.model,
                "created": datetime.fromtimestamp(response.created),
            }
            
            # Log token usage
            usage = result["usage"]
            logger.info(
                f"OpenAI response: tokens_used={usage['total_tokens']} "
                f"(prompt={usage['prompt_tokens']}, completion={usage['completion_tokens']})"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise LLMException(f"Failed to get LLM response: {e}")
    
    async def generate_analysis_plan(
        self, 
        user_message: str, 
        dataset_info: Dict[str, Any],
        conversation_history: List[Dict[str, str]] = None
    ) -> str:
        """
        Generate a brief analysis plan based on user request.
        
        Args:
            user_message: User's analysis request
            dataset_info: Dataset metadata and sample data
            conversation_history: Previous conversation messages
            
        Returns:
            Brief analysis plan in plain English
        """
        system_prompt = self._get_analysis_system_prompt()
        
        # Build context message
        context_msg = self._build_context_message(user_message, dataset_info)
        
        messages = []
        if conversation_history:
            messages.extend(conversation_history[-6:])  # Include recent history
        
        messages.append({"role": "user", "content": context_msg})
        
        response = await self.chat_completion(
            messages=messages,
            system_prompt=system_prompt,
            temperature=0.1,
            max_tokens=200
        )
        
        return response["content"].strip()
    
    async def generate_code(
        self, 
        analysis_plan: str,
        dataset_info: Dict[str, Any],
        user_message: str,
        conversation_history: List[Dict[str, str]] = None
    ) -> str:
        """
        Generate Python code to execute the analysis plan.
        
        Args:
            analysis_plan: The analysis plan to implement
            dataset_info: Dataset metadata
            user_message: Original user message
            conversation_history: Previous conversation
            
        Returns:
            Python code string
        """
        system_prompt = self._get_code_generation_system_prompt()
        
        # Build code generation message
        code_msg = self._build_code_generation_message(
            analysis_plan, dataset_info, user_message
        )
        
        messages = []
        if conversation_history:
            # Include relevant code from history
            code_history = [msg for msg in conversation_history[-4:] 
                          if "```python" in msg.get("content", "")]
            messages.extend(code_history)
        
        messages.append({"role": "user", "content": code_msg})
        
        response = await self.chat_completion(
            messages=messages,
            system_prompt=system_prompt,
            temperature=0.1,
            max_tokens=1500
        )
        
        # Extract code from response
        code = self._extract_code_from_response(response["content"])
        return code
    
    def _get_analysis_system_prompt(self) -> str:
        """Get system prompt for analysis planning."""
        return """You are an expert data analyst. When a user asks for data analysis:

1. Return a brief 1-3 line plan in plain English describing what analysis you'll perform
2. Focus on the specific request and dataset context
3. Be concise and actionable
4. Don't include code or technical details in the plan

Example: "I'll compute summary statistics for numerical columns, check for missing values, and create distribution plots for the key variables."
"""
    
    def _get_code_generation_system_prompt(self) -> str:
        """Get system prompt for code generation."""
        return """You are a Python code generator for data analysis. Follow these rules:

1. Generate ONLY Python code - no markdown, no explanations, no text outside code
2. Use ONLY these safe imports: pandas, numpy, matplotlib.pyplot, seaborn, plotly, sklearn
3. Assume the dataset is loaded as 'df' (pandas DataFrame)
4. Return Plotly figures as JSON using fig.to_json() for interactive plots
5. For matplotlib, save to '/tmp/plot.png' and return the path
6. Handle missing data appropriately
7. Include basic error handling
8. Never use: open(), os.system(), subprocess, requests, file operations outside /tmp
9. Keep memory usage reasonable for large datasets
10. Return results in a dictionary format when appropriate

The code will be executed in a sandboxed environment with limited resources.
"""
    
    def _build_context_message(self, user_message: str, dataset_info: Dict[str, Any]) -> str:
        """Build context message for analysis planning."""
        return f"""Dataset Info:
- Shape: {dataset_info.get('rows', 'unknown')} rows × {dataset_info.get('columns', 'unknown')} columns
- Columns: {', '.join(dataset_info.get('column_names', []))}
- Data Types: {json.dumps(dataset_info.get('data_types', {}), indent=2)}

Sample Data:
{dataset_info.get('sample_preview', 'No sample available')}

User Request: {user_message}

Provide a brief analysis plan."""
    
    def _build_code_generation_message(
        self, 
        analysis_plan: str, 
        dataset_info: Dict[str, Any],
        user_message: str
    ) -> str:
        """Build message for code generation."""
        return f"""Dataset Info:
- Shape: {dataset_info.get('rows', 'unknown')} rows × {dataset_info.get('columns', 'unknown')} columns  
- Columns: {', '.join(dataset_info.get('column_names', []))}
- Data Types: {json.dumps(dataset_info.get('data_types', {}), indent=2)}

Analysis Plan: {analysis_plan}

Original Request: {user_message}

Generate Python code to implement this plan. Return ONLY code, no explanations."""
    
    def _extract_code_from_response(self, response: str) -> str:
        """Extract Python code from LLM response."""
        # Remove markdown code blocks if present
        if "```python" in response:
            start = response.find("```python") + 9
            end = response.find("```", start)
            if end != -1:
                return response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            if end != -1:
                return response[start:end].strip()
        
        return response.strip()