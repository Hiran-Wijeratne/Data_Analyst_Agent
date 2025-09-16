"""
Code execution API endpoints for running generated Python code safely.
"""
import asyncio
import json
import logging
import tempfile
import os
from typing import Dict, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.security import CodeSecurityValidator
from app.utils.exceptions import SecurityException, ExecutionException
from worker.tasks.analysis import execute_code_task

logger = logging.getLogger(__name__)

router = APIRouter()


class CodeExecutionRequest(BaseModel):
    """Code execution request model."""
    code: str
    dataset_id: Optional[str] = None
    timeout: Optional[int] = 30
    memory_limit: Optional[str] = "512M"


class CodeExecutionResponse(BaseModel):
    """Code execution response model."""
    success: bool
    result: Optional[Dict[str, Any]] = None
    output: Optional[str] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None
    plots: Optional[Dict[str, Any]] = None


@router.post("/execute", response_model=CodeExecutionResponse)
async def execute_code(
    request: CodeExecutionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Execute Python code safely in a sandboxed environment.
    """
    try:
        # Validate code security
        security_validator = CodeSecurityValidator()
        validated_code = security_validator.validate_code(request.code)
        
        # Get dataset if provided
        dataset_path = None
        if request.dataset_id:
            dataset_path = await _get_dataset_path(db, request.dataset_id)
        
        # Execute code in background task
        task_result = execute_code_task.delay(
            code=validated_code,
            dataset_path=dataset_path,
            timeout=request.timeout,
            memory_limit=request.memory_limit
        )
        
        # Wait for result (with timeout)
        try:
            result = task_result.get(timeout=request.timeout + 10)
            return CodeExecutionResponse(**result)
        except Exception as e:
            task_result.revoke(terminate=True)
            raise ExecutionException(f"Code execution failed: {e}")
        
    except SecurityException as e:
        logger.warning(f"Security violation in code: {e}")
        raise HTTPException(status_code=400, detail=f"Security error: {e}")
    except Exception as e:
        logger.error(f"Code execution error: {e}")
        raise HTTPException(status_code=500, detail="Execution failed")


@router.post("/execute/sync", response_model=CodeExecutionResponse)
async def execute_code_sync(
    request: CodeExecutionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Execute simple code synchronously (for quick operations).
    """
    try:
        # Validate code security
        security_validator = CodeSecurityValidator()
        validated_code = security_validator.validate_code(request.code)
        
        # Get dataset if provided
        dataset_path = None
        if request.dataset_id:
            dataset_path = await _get_dataset_path(db, request.dataset_id)
        
        # Execute code directly for simple operations
        result = await _execute_simple_code(
            code=validated_code,
            dataset_path=dataset_path,
            timeout=min(request.timeout, 10)  # Max 10s for sync
        )
        
        return CodeExecutionResponse(**result)
        
    except SecurityException as e:
        logger.warning(f"Security violation: {e}")
        raise HTTPException(status_code=400, detail=f"Security error: {e}")
    except Exception as e:
        logger.error(f"Sync execution error: {e}")
        raise HTTPException(status_code=500, detail="Execution failed")


async def _get_dataset_path(db: AsyncSession, dataset_id: str) -> Optional[str]:
    """Get dataset file path from database."""
    
    result = await db.execute(
        "SELECT file_path FROM datasets WHERE id = :dataset_id",
        {"dataset_id": dataset_id}
    )
    
    row = result.fetchone()
    return row.file_path if row else None


async def _execute_simple_code(
    code: str,
    dataset_path: Optional[str] = None,
    timeout: int = 10
) -> Dict[str, Any]:
    """
    Execute simple code operations synchronously.
    """
    import subprocess
    import time
    
    try:
        start_time = time.time()
        
        # Create temporary script
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            # Add safe imports
            security_validator = CodeSecurityValidator()
            full_code = security_validator.generate_safe_imports()
            
            # Load dataset if provided
            if dataset_path and os.path.exists(dataset_path):
                full_code += f"\ndf = pd.read_csv('{dataset_path}')\n"
            
            # Add user code
            full_code += f"\n{code}\n"
            
            # Add result capture
            full_code += """
import sys
import json

# Capture any plots or results
result = {}
if 'fig' in locals():
    if hasattr(fig, 'to_json'):
        result['plot'] = fig.to_json()
    else:
        result['plot'] = 'matplotlib_plot'

# Capture any dataframes or variables
for var_name in ['result_df', 'output', 'summary']:
    if var_name in locals():
        var = locals()[var_name]
        if hasattr(var, 'to_dict'):
            result[var_name] = var.to_dict()
        else:
            result[var_name] = str(var)

print(json.dumps(result))
"""
            
            f.write(full_code)
            script_path = f.name
        
        # Execute with timeout
        process = subprocess.Popen(
            [sys.executable, script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            execution_time = time.time() - start_time
            
            # Parse result
            if process.returncode == 0:
                try:
                    result_data = json.loads(stdout.strip().split('\n')[-1])
                except:
                    result_data = {"output": stdout}
                
                return {
                    "success": True,
                    "result": result_data,
                    "output": stdout,
                    "execution_time": execution_time
                }
            else:
                return {
                    "success": False,
                    "error": stderr,
                    "execution_time": execution_time
                }
                
        except subprocess.TimeoutExpired:
            process.kill()
            return {
                "success": False,
                "error": f"Execution timeout ({timeout}s)",
                "execution_time": timeout
            }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Execution error: {e}",
            "execution_time": 0
        }
    finally:
        # Cleanup
        try:
            os.unlink(script_path)
        except:
            pass