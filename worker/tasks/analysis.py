"""
Analysis tasks for code execution.
"""
import json
import logging
import tempfile
import subprocess
import time
import os
import signal
from typing import Dict, Any, Optional

from celery import current_task
from worker.worker import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True)
def execute_code_task(
    self,
    code: str,
    dataset_path: Optional[str] = None,
    timeout: int = 30,
    memory_limit: str = "512M"
) -> Dict[str, Any]:
    """
    Execute Python code in a sandboxed Docker container.
    
    Args:
        code: Python code to execute
        dataset_path: Path to dataset file
        timeout: Execution timeout in seconds
        memory_limit: Memory limit for container
        
    Returns:
        Execution result dictionary
    """
    try:
        logger.info(f"Starting code execution task: {self.request.id}")
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'status': 'Starting execution'})
        
        # Create execution environment
        execution_result = _execute_in_sandbox(
            code=code,
            dataset_path=dataset_path,
            timeout=timeout,
            memory_limit=memory_limit,
            task_id=self.request.id
        )
        
        logger.info(f"Code execution completed: {self.request.id}")
        return execution_result
        
    except Exception as e:
        logger.error(f"Code execution failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "execution_time": 0
        }


def _execute_in_sandbox(
    code: str,
    dataset_path: Optional[str] = None,
    timeout: int = 30,
    memory_limit: str = "512M",
    task_id: str = "unknown"
) -> Dict[str, Any]:
    """Execute code in Docker sandbox."""
    
    import docker
    
    try:
        start_time = time.time()
        
        # Prepare code execution script
        execution_script = _prepare_execution_script(code, dataset_path)
        
        # Create Docker client
        client = docker.from_env()
        
        # Create temporary directory for execution
        with tempfile.TemporaryDirectory() as temp_dir:
            # Write script to temporary file
            script_path = os.path.join(temp_dir, "execute.py")
            with open(script_path, 'w') as f:
                f.write(execution_script)
            
            # Copy dataset if provided
            dataset_mount = ""
            if dataset_path and os.path.exists(dataset_path):
                dataset_mount = f"-v {dataset_path}:/data/dataset.csv"
            
            # Run container
            container = client.containers.run(
                image="data-analyst-sandbox",
                command=f"python /app/execute.py",
                volumes={
                    temp_dir: {'bind': '/app', 'mode': 'rw'},
                    '/tmp/sandbox': {'bind': '/tmp', 'mode': 'rw'}
                },
                mem_limit=memory_limit,
                cpu_quota=100000,  # 1 CPU
                network_mode="none",  # No network access
                detach=True,
                remove=True,
                user="1000:1000"  # Non-root user
            )
            
            try:
                # Wait for completion with timeout
                result = container.wait(timeout=timeout)
                logs = container.logs().decode('utf-8')
                
                execution_time = time.time() - start_time
                
                # Parse result
                if result['StatusCode'] == 0:
                    return _parse_execution_output(logs, execution_time)
                else:
                    return {
                        "success": False,
                        "error": logs,
                        "execution_time": execution_time
                    }
                    
            except docker.errors.APIError as e:
                if "timeout" in str(e).lower():
                    container.kill()
                    return {
                        "success": False,
                        "error": f"Execution timeout ({timeout}s)",
                        "execution_time": timeout
                    }
                else:
                    raise
                    
    except Exception as e:
        return {
            "success": False,
            "error": f"Sandbox execution error: {e}",
            "execution_time": time.time() - start_time if 'start_time' in locals() else 0
        }


def _prepare_execution_script(code: str, dataset_path: Optional[str] = None) -> str:
    """Prepare the complete execution script."""
    
    script = """
import sys
import json
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, mean_squared_error, classification_report
from sklearn.preprocessing import StandardScaler, LabelEncoder
import warnings
warnings.filterwarnings('ignore')

# Execution result storage
execution_result = {
    "output": "",
    "plots": None,
    "result": None,
    "dataframes": {}
}

# Capture stdout
import io
from contextlib import redirect_stdout

output_buffer = io.StringIO()

try:
    # Load dataset if provided
    """
    
    if dataset_path:
        script += """
    df = pd.read_csv('/data/dataset.csv')
    execution_result["dataset_loaded"] = True
    """
    else:
        script += """
    # Create sample dataframe for testing
    df = pd.DataFrame({
        'A': [1, 2, 3, 4, 5],
        'B': [2, 4, 6, 8, 10],
        'C': ['a', 'b', 'c', 'd', 'e']
    })
    execution_result["dataset_loaded"] = False
    """
    
    script += f"""
    
    # Execute user code with stdout capture
    with redirect_stdout(output_buffer):
{chr(10).join('        ' + line for line in code.split(chr(10)))}
    
    # Capture output
    execution_result["output"] = output_buffer.getvalue()
    
    # Capture any plots
    if plt.get_fignums():
        plt.savefig('/tmp/plot.png', dpi=100, bbox_inches='tight')
        execution_result["plots"] = "matplotlib_plot_saved"
        plt.close('all')
    
    # Capture Plotly figures
    if 'fig' in locals() and hasattr(locals()['fig'], 'to_json'):
        execution_result["plots"] = locals()['fig'].to_json()
    
    # Capture result variables
    result_vars = ['result', 'output', 'summary', 'model_results']
    for var_name in result_vars:
        if var_name in locals():
            var = locals()[var_name]
            if hasattr(var, 'to_dict'):
                execution_result["result"] = var.to_dict()
            elif isinstance(var, (dict, list, str, int, float)):
                execution_result["result"] = var
            else:
                execution_result["result"] = str(var)
            break
    
    # Success
    execution_result["success"] = True
    
except Exception as e:
    execution_result["success"] = False
    execution_result["error"] = str(e)
    execution_result["output"] = output_buffer.getvalue()

# Output result as JSON
print("=== EXECUTION_RESULT ===")
print(json.dumps(execution_result))
"""
    
    return script


def _parse_execution_output(logs: str, execution_time: float) -> Dict[str, Any]:
    """Parse execution output and extract results."""
    
    try:
        # Find the JSON result in logs
        if "=== EXECUTION_RESULT ===" in logs:
            result_start = logs.find("=== EXECUTION_RESULT ===") + len("=== EXECUTION_RESULT ===")
            json_str = logs[result_start:].strip()
            
            result = json.loads(json_str)
            result["execution_time"] = execution_time
            
            return result
        else:
            # Fallback: treat all output as success
            return {
                "success": True,
                "output": logs,
                "execution_time": execution_time
            }
            
    except json.JSONDecodeError:
        return {
            "success": False,
            "error": "Failed to parse execution result",
            "output": logs,
            "execution_time": execution_time
        }