"""
Gemini Image Generation Service
Orchestrates workers, queue processing, and account management.
"""

import asyncio
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime
import logging

from .gemini_account_manager import AccountManager, GeminiAccount
from .image_queue import ImageQueue, ImageRequest, RequestStatus, RequestPriority, get_queue
from .gemini_worker import GeminiWorker, WorkerPool
from .prompt_manager import PromptLibrary

logger = logging.getLogger(__name__)


class GeminiService:
    """
    Main service class that orchestrates:
    - Account management
    - Queue processing
    - Worker pool management
    - Progress callbacks for UI updates
    """
    
    def __init__(
        self,
        max_workers: int = 2,
        headless: bool = False,
        db_path: str = None
    ):
        self.account_manager = AccountManager(db_path=db_path)
        self.queue = get_queue()
        self.prompt_library = PromptLibrary()
        self.worker_pool: Optional[WorkerPool] = None
        
        self.max_workers = max_workers
        self.headless = headless
        
        self.is_running = False
        self._tasks: List[asyncio.Task] = []
        
        # Callbacks
        self.on_status_change: Optional[Callable] = None
        self.on_image_complete: Optional[Callable] = None
        self.on_error: Optional[Callable] = None
    
    async def start(self) -> bool:
        """Start the service and worker pool"""
        if self.is_running:
            logger.warning("Service already running")
            return True
        
        try:
            self.worker_pool = WorkerPool(max_workers=self.max_workers)
            initialized = await self.worker_pool.initialize(headless=self.headless)
            
            if initialized == 0:
                logger.error("Failed to initialize any workers")
                return False
            
            logger.info(f"Started {initialized} workers")
            
            self.is_running = True
            for i in range(initialized):
                task = asyncio.create_task(self._process_queue())
                self._tasks.append(task)
            
            self.queue.set_status_callback(self._on_queue_status_change)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to start service: {e}")
            return False
    
    async def stop(self):
        """Stop the service gracefully"""
        self.is_running = False
        
        for task in self._tasks:
            task.cancel()
        
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        
        if self.worker_pool:
            await self.worker_pool.shutdown()
        
        logger.info("Service stopped")
    
    async def _process_queue(self):
        """Worker task that processes queue requests"""
        while self.is_running:
            try:
                worker = await self.worker_pool.get_worker()
                if not worker:
                    await asyncio.sleep(1)
                    continue
                
                try:
                    request = await self.queue.get_pending_nowait()
                    if not request:
                        await self.worker_pool.release_worker(worker)
                        await asyncio.sleep(0.5)
                        continue
                    
                    account = await self.account_manager.get_available_account()
                    if not account:
                        await self.queue.fail_request(
                            request.id, 
                            "No accounts available",
                            should_retry=True
                        )
                        await self.worker_pool.release_worker(worker)
                        await asyncio.sleep(5)
                        continue
                    
                    cookies = self.account_manager.get_decrypted_cookies(account.id)
                    if cookies:
                        await worker.load_cookies(cookies)
                    
                    if not await worker.is_logged_in():
                        self.account_manager.set_account_error(
                            account.id, 
                            "Session expired, needs re-login"
                        )
                        await self.queue.fail_request(
                            request.id,
                            "Account needs re-login",
                            should_retry=True
                        )
                        await self.worker_pool.release_worker(worker)
                        continue
                    
                    worker.current_account_id = account.id
                    result_urls = await worker.generate_image(request.prompt)
                    
                    if result_urls:
                        await self.queue.complete_request(request.id, result_urls)
                        self.account_manager.update_usage(
                            account.id, 
                            request.prompt, 
                            "success"
                        )
                        
                        new_cookies = await worker.get_cookies()
                        self.account_manager.update_cookies(account.id, new_cookies)
                        
                        if self.on_image_complete:
                            self.on_image_complete(request.id, result_urls)
                    else:
                        await self.queue.fail_request(
                            request.id,
                            "No images generated",
                            should_retry=request.can_retry()
                        )
                        self.account_manager.update_usage(
                            account.id,
                            request.prompt,
                            "no_result"
                        )
                    
                except Exception as e:
                    logger.error(f"Processing error: {e}")
                    if request:
                        await self.queue.fail_request(
                            request.id,
                            str(e),
                            should_retry=request.can_retry()
                        )
                    if self.on_error:
                        self.on_error(str(e))
                
                finally:
                    await self.worker_pool.release_worker(worker)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Queue processing error: {e}")
                await asyncio.sleep(1)
    
    def _on_queue_status_change(self, action: str, request_data: Dict):
        """Handle queue status changes"""
        if self.on_status_change:
            self.on_status_change(action, request_data)
    
    # === Account Management API ===
    
    def add_account(self, email: str, cookies: List[Dict] = None) -> GeminiAccount:
        return self.account_manager.add_account(email, cookies)
    
    def get_accounts(self) -> List[Dict]:
        return [acc.to_dict() for acc in self.account_manager.get_all_accounts()]
    
    def delete_account(self, account_id: str) -> bool:
        return self.account_manager.delete_account(account_id)
    
    def get_account_stats(self) -> Dict[str, Any]:
        return self.account_manager.get_stats()
    
    # === Queue API ===
    
    async def submit_prompt(
        self, 
        prompt: str, 
        priority: str = "normal"
    ) -> ImageRequest:
        priority_map = {
            "low": RequestPriority.LOW,
            "normal": RequestPriority.NORMAL,
            "high": RequestPriority.HIGH,
            "urgent": RequestPriority.URGENT
        }
        return await self.queue.add_request(
            prompt, 
            priority_map.get(priority, RequestPriority.NORMAL)
        )
    
    async def submit_batch(self, prompts: List[str]) -> List[ImageRequest]:
        return await self.queue.add_batch(prompts)
    
    def get_queue_status(self) -> Dict[str, Any]:
        return self.queue.get_queue_status()
    
    def get_all_requests(self) -> List[Dict]:
        return [r.to_dict() for r in self.queue.get_all_requests()]
    
    async def cancel_request(self, request_id: str) -> bool:
        return await self.queue.cancel_request(request_id)
    
    # === Prompt Library API ===
    
    def get_prompts(self, category: str = None) -> List[Dict]:
        if category:
            prompts = self.prompt_library.get_by_category(category)
        else:
            prompts = self.prompt_library.get_all_prompts()
        return [p.to_dict() for p in prompts]
    
    def add_prompt(self, text: str, category: str = "custom") -> Dict:
        prompt = self.prompt_library.add_prompt(text, category)
        return prompt.to_dict()
    
    def import_prompts_txt(self, filepath: str) -> int:
        prompts = self.prompt_library.import_from_txt(filepath)
        return len(prompts)
    
    def import_prompts_excel(self, filepath: str, sheet: str = None) -> int:
        prompts = self.prompt_library.import_from_excel(filepath, sheet)
        return len(prompts)
    
    def get_random_prompt(self, category: str = None) -> Optional[Dict]:
        prompt = self.prompt_library.get_random_prompt(category)
        return prompt.to_dict() if prompt else None
    
    def get_prompt_stats(self) -> Dict[str, Any]:
        return self.prompt_library.get_stats()


# Global service instance
_service: Optional[GeminiService] = None


def get_service() -> GeminiService:
    global _service
    if _service is None:
        _service = GeminiService()
    return _service


async def start_service(max_workers: int = 2, headless: bool = False) -> bool:
    service = get_service()
    service.max_workers = max_workers
    service.headless = headless
    return await service.start()


async def stop_service():
    global _service
    if _service:
        await _service.stop()
        _service = None
