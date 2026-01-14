"""
Image Generation Queue System
Manages queue of image generation requests with priority and status tracking.
"""

import asyncio
import uuid
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional, List, Callable
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class RequestStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RequestPriority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


@dataclass
class ImageRequest:
    """Represents an image generation request"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    prompt: str = ""
    status: str = RequestStatus.PENDING.value
    priority: int = RequestPriority.NORMAL.value
    account_id: Optional[str] = None
    result_urls: List[str] = field(default_factory=list)
    error_message: str = ""
    retries: int = 0
    max_retries: int = 3
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ImageRequest":
        return cls(**data)
    
    def can_retry(self) -> bool:
        return self.retries < self.max_retries


class ImageQueue:
    """
    In-memory priority queue for image generation requests.
    Thread-safe with asyncio locks.
    """
    
    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self._queue: List[ImageRequest] = []
        self._processing: Dict[str, ImageRequest] = {}
        self._completed: List[ImageRequest] = []
        self._lock = asyncio.Lock()
        self._event = asyncio.Event()
        self._on_status_change: Optional[Callable] = None
    
    def set_status_callback(self, callback: Callable):
        """Set callback for status changes (for WebSocket updates)"""
        self._on_status_change = callback
    
    async def add_request(
        self, 
        prompt: str, 
        priority: RequestPriority = RequestPriority.NORMAL,
        metadata: Dict[str, Any] = None
    ) -> ImageRequest:
        """Add a new request to the queue"""
        async with self._lock:
            if len(self._queue) >= self.max_size:
                raise ValueError(f"Queue is full (max {self.max_size})")
            
            request = ImageRequest(
                prompt=prompt,
                priority=priority.value,
                metadata=metadata or {}
            )
            
            # Insert based on priority (higher priority first)
            insert_idx = 0
            for i, req in enumerate(self._queue):
                if req.priority < request.priority:
                    insert_idx = i
                    break
                insert_idx = i + 1
            
            self._queue.insert(insert_idx, request)
            self._event.set()  # Signal workers
            
            logger.info(f"Added request {request.id}: {prompt[:50]}...")
            self._notify_change("added", request)
            return request
    
    async def add_batch(
        self, 
        prompts: List[str], 
        priority: RequestPriority = RequestPriority.NORMAL
    ) -> List[ImageRequest]:
        """Add multiple requests at once"""
        requests = []
        for prompt in prompts:
            request = await self.add_request(prompt, priority)
            requests.append(request)
        return requests
    
    async def get_pending(self) -> Optional[ImageRequest]:
        """Get next pending request (blocks if queue is empty)"""
        while True:
            async with self._lock:
                for request in self._queue:
                    if request.status == RequestStatus.PENDING.value:
                        request.status = RequestStatus.PROCESSING.value
                        request.started_at = datetime.now().isoformat()
                        self._processing[request.id] = request
                        self._queue.remove(request)
                        
                        logger.info(f"Dequeued request {request.id}")
                        self._notify_change("processing", request)
                        return request
            
            # Wait for new items
            self._event.clear()
            try:
                await asyncio.wait_for(self._event.wait(), timeout=1.0)
            except asyncio.TimeoutError:
                pass
    
    async def get_pending_nowait(self) -> Optional[ImageRequest]:
        """Get next pending request without blocking"""
        async with self._lock:
            for request in self._queue:
                if request.status == RequestStatus.PENDING.value:
                    request.status = RequestStatus.PROCESSING.value
                    request.started_at = datetime.now().isoformat()
                    self._processing[request.id] = request
                    self._queue.remove(request)
                    
                    self._notify_change("processing", request)
                    return request
        return None
    
    async def complete_request(
        self, 
        request_id: str, 
        result_urls: List[str]
    ):
        """Mark request as completed with results"""
        async with self._lock:
            if request_id in self._processing:
                request = self._processing.pop(request_id)
                request.status = RequestStatus.COMPLETED.value
                request.result_urls = result_urls
                request.completed_at = datetime.now().isoformat()
                self._completed.append(request)
                
                # Keep only last 100 completed
                if len(self._completed) > 100:
                    self._completed = self._completed[-100:]
                
                logger.info(f"Completed request {request_id}: {len(result_urls)} images")
                self._notify_change("completed", request)
    
    async def fail_request(
        self, 
        request_id: str, 
        error_message: str,
        should_retry: bool = True
    ):
        """Mark request as failed, optionally retry"""
        async with self._lock:
            if request_id in self._processing:
                request = self._processing.pop(request_id)
                request.retries += 1
                request.error_message = error_message
                
                if should_retry and request.can_retry():
                    # Re-queue for retry
                    request.status = RequestStatus.PENDING.value
                    request.started_at = None
                    self._queue.insert(0, request)  # Add to front
                    logger.warning(f"Retrying request {request_id} (attempt {request.retries})")
                    self._notify_change("retry", request)
                else:
                    request.status = RequestStatus.FAILED.value
                    request.completed_at = datetime.now().isoformat()
                    self._completed.append(request)
                    logger.error(f"Failed request {request_id}: {error_message}")
                    self._notify_change("failed", request)
    
    async def cancel_request(self, request_id: str) -> bool:
        """Cancel a pending request"""
        async with self._lock:
            # Check queue
            for request in self._queue:
                if request.id == request_id:
                    request.status = RequestStatus.CANCELLED.value
                    self._queue.remove(request)
                    self._completed.append(request)
                    logger.info(f"Cancelled request {request_id}")
                    self._notify_change("cancelled", request)
                    return True
            
            # Check processing (can't cancel, but mark for cancel)
            if request_id in self._processing:
                request = self._processing[request_id]
                request.metadata["should_cancel"] = True
                return True
        
        return False
    
    def get_request(self, request_id: str) -> Optional[ImageRequest]:
        """Get request by ID"""
        # Check processing
        if request_id in self._processing:
            return self._processing[request_id]
        
        # Check queue
        for request in self._queue:
            if request.id == request_id:
                return request
        
        # Check completed
        for request in self._completed:
            if request.id == request_id:
                return request
        
        return None
    
    def get_queue_status(self) -> Dict[str, Any]:
        """Get overall queue statistics"""
        return {
            "pending": len([r for r in self._queue if r.status == RequestStatus.PENDING.value]),
            "processing": len(self._processing),
            "completed": len([r for r in self._completed if r.status == RequestStatus.COMPLETED.value]),
            "failed": len([r for r in self._completed if r.status == RequestStatus.FAILED.value]),
            "queue_size": len(self._queue),
            "max_size": self.max_size
        }
    
    def get_pending_requests(self) -> List[ImageRequest]:
        """Get all pending requests"""
        return [r for r in self._queue if r.status == RequestStatus.PENDING.value]
    
    def get_processing_requests(self) -> List[ImageRequest]:
        """Get all processing requests"""
        return list(self._processing.values())
    
    def get_completed_requests(self, limit: int = 50) -> List[ImageRequest]:
        """Get recently completed requests"""
        return list(reversed(self._completed[-limit:]))
    
    def get_all_requests(self) -> List[ImageRequest]:
        """Get all requests in order"""
        all_requests = []
        all_requests.extend(self.get_processing_requests())
        all_requests.extend(self._queue)
        all_requests.extend(self._completed)
        return all_requests
    
    async def clear_queue(self):
        """Clear all pending requests"""
        async with self._lock:
            for request in self._queue:
                request.status = RequestStatus.CANCELLED.value
                self._completed.append(request)
            self._queue.clear()
            logger.info("Queue cleared")
    
    def _notify_change(self, action: str, request: ImageRequest):
        """Notify status change callback"""
        if self._on_status_change:
            try:
                self._on_status_change(action, request.to_dict())
            except Exception as e:
                logger.error(f"Status callback error: {e}")


# Global queue instance
_global_queue: Optional[ImageQueue] = None


def get_queue() -> ImageQueue:
    """Get or create global queue instance"""
    global _global_queue
    if _global_queue is None:
        _global_queue = ImageQueue()
    return _global_queue
