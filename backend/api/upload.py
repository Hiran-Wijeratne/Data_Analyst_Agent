"""
File upload API endpoints for dataset management.
"""
import logging
import os
import tempfile
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.dataset import Dataset
from app.services.dataset_processor import DatasetProcessor
from app.config import settings
from app.utils.exceptions import DataProcessingException

logger = logging.getLogger(__name__)

router = APIRouter()


class UploadResponse(BaseModel):
    """Upload response model."""
    dataset_id: str
    filename: str
    file_size: int
    rows: int
    columns: int
    status: str
    metadata: dict


class DatasetInfo(BaseModel):
    """Dataset information model."""
    id: str
    filename: str
    rows: int
    columns: int
    column_names: list
    data_types: dict
    summary_stats: dict
    created_at: str


@router.post("/upload", response_model=UploadResponse)
async def upload_dataset(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload and process a dataset file.
    """
    try:
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        
        # Check file size
        file_content = await file.read()
        if len(file_content) > settings.max_file_size:
            raise HTTPException(
                status_code=400, 
                detail=f"File too large. Max size: {settings.max_file_size / 1024 / 1024}MB"
            )
        
        # Reset file pointer
        await file.seek(0)
        
        # Process dataset
        processor = DatasetProcessor()
        df, metadata = await processor.process_uploaded_file(file_content, file.filename)
        
        # Save file to disk
        file_path = await _save_uploaded_file(file_content, file.filename)
        
        # Create dataset record
        dataset = Dataset(
            filename=file.filename,
            original_filename=file.filename,
            file_size=len(file_content),
            file_type=metadata.get('file_type', 'unknown'),
            rows=metadata['rows'],
            columns=metadata['columns'],
            column_info=metadata['column_info'],
            summary_stats=metadata['summary_stats'],
            data_types=metadata['data_types'],
            status="processed",
            file_path=file_path
        )
        
        db.add(dataset)
        await db.commit()
        await db.refresh(dataset)
        
        logger.info(f"Dataset uploaded successfully: {dataset.id}")
        
        return UploadResponse(
            dataset_id=dataset.id,
            filename=dataset.filename,
            file_size=dataset.file_size,
            rows=dataset.rows,
            columns=dataset.columns,
            status=dataset.status,
            metadata={
                "column_names": list(metadata['column_info'].keys()),
                "data_types": metadata['data_types'],
                "content_hash": metadata['content_hash'],
                "data_quality": metadata['data_quality']
            }
        )
        
    except DataProcessingException as e:
        logger.error(f"Data processing error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail="Upload failed")


@router.get("/datasets/{dataset_id}", response_model=DatasetInfo)
async def get_dataset_info(
    dataset_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get detailed information about a dataset."""
    
    result = await db.execute(
        """
        SELECT id, filename, rows, columns, column_info, data_types, 
               summary_stats, created_at
        FROM datasets 
        WHERE id = :dataset_id
        """,
        {"dataset_id": dataset_id}
    )
    
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    return DatasetInfo(
        id=row.id,
        filename=row.filename,
        rows=row.rows,
        columns=row.columns,
        column_names=list(row.column_info.keys()) if row.column_info else [],
        data_types=row.data_types or {},
        summary_stats=row.summary_stats or {},
        created_at=row.created_at.isoformat()
    )


@router.get("/datasets")
async def list_datasets(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """List all uploaded datasets."""
    
    result = await db.execute(
        """
        SELECT id, filename, rows, columns, status, created_at
        FROM datasets 
        ORDER BY created_at DESC
        LIMIT :limit OFFSET :offset
        """,
        {"limit": limit, "offset": offset}
    )
    
    datasets = []
    for row in result.fetchall():
        datasets.append({
            "id": row.id,
            "filename": row.filename,
            "rows": row.rows,
            "columns": row.columns,
            "status": row.status,
            "created_at": row.created_at.isoformat()
        })
    
    return {"datasets": datasets, "total": len(datasets)}


@router.delete("/datasets/{dataset_id}")
async def delete_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a dataset and its associated file."""
    
    # Get dataset info
    result = await db.execute(
        "SELECT file_path FROM datasets WHERE id = :dataset_id",
        {"dataset_id": dataset_id}
    )
    
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    # Delete file
    if row.file_path and os.path.exists(row.file_path):
        try:
            os.unlink(row.file_path)
        except Exception as e:
            logger.warning(f"Failed to delete file {row.file_path}: {e}")
    
    # Delete database record
    await db.execute(
        "DELETE FROM datasets WHERE id = :dataset_id",
        {"dataset_id": dataset_id}
    )
    await db.commit()
    
    return {"message": "Dataset deleted successfully"}


@router.get("/datasets/{dataset_id}/download")
async def download_dataset(
    dataset_id: str,
    format: str = "csv",
    db: AsyncSession = Depends(get_db)
):
    """Download dataset in specified format."""
    
    result = await db.execute(
        "SELECT filename, file_path FROM datasets WHERE id = :dataset_id",
        {"dataset_id": dataset_id}
    )
    
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    if not row.file_path or not os.path.exists(row.file_path):
        raise HTTPException(status_code=404, detail="Dataset file not found")
    
    # For now, just return the original file
    # In production, you might want to convert formats
    from fastapi.responses import FileResponse
    
    return FileResponse(
        path=row.file_path,
        filename=row.filename,
        media_type='application/octet-stream'
    )


async def _save_uploaded_file(file_content: bytes, filename: str) -> str:
    """Save uploaded file to disk and return file path."""
    
    # Ensure upload directory exists
    os.makedirs(settings.upload_dir, exist_ok=True)
    
    # Create unique filename
    import uuid
    unique_filename = f"{uuid.uuid4()}_{filename}"
    file_path = os.path.join(settings.upload_dir, unique_filename)
    
    # Write file
    with open(file_path, 'wb') as f:
        f.write(file_content)
    
    return file_path