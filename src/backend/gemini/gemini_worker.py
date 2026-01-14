"""
Gemini Worker - Browser Automation for Google Labs Flow
Handles image generation through browser automation with Playwright.
"""

import asyncio
import os
import aiohttp
import base64
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
import logging

logger = logging.getLogger(__name__)

# Google Labs Flow URL
FLOW_URL = "https://labs.google/fx/vi/tools/flow/cu"
GOOGLE_LOGIN_URL = "https://accounts.google.com"


class GeminiWorker:
    """
    Browser automation worker for generating images via Google Labs Flow.
    Uses Playwright with persistent context for session management.
    """
    
    def __init__(
        self, 
        worker_id: str = "worker_0",
        download_dir: str = None,
        headless: bool = False
    ):
        self.worker_id = worker_id
        self.download_dir = download_dir or str(
            Path.home() / ".gemini-generator" / "images"
        )
        self.headless = headless
        
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        
        self.is_running = False
        self.current_account_id = None
        
        # Callbacks
        self.on_log: Optional[Callable] = None
        self.on_progress: Optional[Callable] = None
        
        # Ensure download directory exists
        Path(self.download_dir).mkdir(parents=True, exist_ok=True)
    
    def log(self, message: str, level: str = "info"):
        """Log with optional callback"""
        log_msg = f"[{self.worker_id}] {message}"
        if level == "error":
            logger.error(log_msg)
        elif level == "warning":
            logger.warning(log_msg)
        else:
            logger.info(log_msg)
        
        if self.on_log:
            try:
                self.on_log(log_msg, level)
            except:
                pass
    
    async def start_browser(self, ws_endpoint: str = None) -> bool:
        """Start browser session with persistent context"""
        try:
            from playwright.async_api import async_playwright
            
            self.playwright = await async_playwright().start()
            
            if ws_endpoint:
                # Connect to existing browser via CDP
                self.browser = await self.playwright.chromium.connect_over_cdp(ws_endpoint)
                contexts = self.browser.contexts
                if contexts:
                    self.context = contexts[0]
                    pages = self.context.pages
                    self.page = pages[0] if pages else await self.context.new_page()
                else:
                    self.context = await self.browser.new_context()
                    self.page = await self.context.new_page()
                
                self.log(f"Connected to browser via CDP")
            else:
                # Launch new browser with persistent context
                user_data_dir = Path.home() / ".gemini-generator" / "browser_data" / self.worker_id
                user_data_dir.mkdir(parents=True, exist_ok=True)
                
                self.context = await self.playwright.chromium.launch_persistent_context(
                    str(user_data_dir),
                    headless=self.headless,
                    viewport={"width": 1280, "height": 800},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
                self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
                
                self.log(f"Launched browser (headless={self.headless})")
            
            self.is_running = True
            return True
            
        except Exception as e:
            self.log(f"Failed to start browser: {e}", "error")
            return False
    
    async def stop_browser(self):
        """Close browser and cleanup"""
        try:
            if self.context and not self.browser:  # Persistent context
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            
            self.browser = None
            self.context = None
            self.page = None
            self.is_running = False
            self.log("Browser stopped")
        except Exception as e:
            self.log(f"Error stopping browser: {e}", "warning")
    
    async def load_cookies(self, cookies: List[Dict]):
        """Load session cookies into browser"""
        if self.context and cookies:
            await self.context.add_cookies(cookies)
            self.log(f"Loaded {len(cookies)} cookies")
    
    async def get_cookies(self) -> List[Dict]:
        """Get current session cookies"""
        if self.context:
            return await self.context.cookies()
        return []
    
    async def is_logged_in(self) -> bool:
        """Check if user is logged into Google account"""
        try:
            await self.page.goto("https://myaccount.google.com", wait_until="domcontentloaded")
            await asyncio.sleep(2)
            
            # Check for account page elements
            logged_in = await self.page.locator('[data-email]').count() > 0
            if not logged_in:
                logged_in = "accounts.google.com/signin" not in self.page.url
            
            return logged_in
        except Exception as e:
            self.log(f"Error checking login: {e}", "warning")
            return False
    
    async def wait_for_manual_login(self, timeout: int = 300) -> bool:
        """Navigate to Google login and wait for user to complete login manually."""
        try:
            await self.page.goto(GOOGLE_LOGIN_URL, wait_until="domcontentloaded")
            self.log("Waiting for manual login...")
            
            start_time = asyncio.get_event_loop().time()
            while asyncio.get_event_loop().time() - start_time < timeout:
                if "accounts.google.com" not in self.page.url or "myaccount" in self.page.url:
                    await asyncio.sleep(2)
                    if await self.is_logged_in():
                        self.log("Login successful!")
                        return True
                await asyncio.sleep(1)
            
            self.log("Login timeout", "warning")
            return False
        except Exception as e:
            self.log(f"Login error: {e}", "error")
            return False
    
    async def navigate_to_flow(self) -> bool:
        """Navigate to Google Labs Flow tool"""
        try:
            self.log(f"Navigating to Flow: {FLOW_URL}")
            await self.page.goto(FLOW_URL, wait_until="domcontentloaded")
            await asyncio.sleep(3)
            
            current_url = self.page.url
            if "labs.google" in current_url:
                self.log("Flow page loaded")
                return True
            else:
                self.log(f"Unexpected URL: {current_url}", "warning")
                return False
                
        except Exception as e:
            self.log(f"Navigation failed: {e}", "error")
            return False
    
    async def generate_image(self, prompt: str, timeout: int = 120) -> List[str]:
        """Generate image(s) from prompt using Google Labs Flow."""
        result_urls = []
        
        try:
            # Navigate to Flow if not already there
            if "labs.google" not in self.page.url:
                if not await self.navigate_to_flow():
                    raise Exception("Failed to navigate to Flow")
            
            await asyncio.sleep(2)
            
            # Find prompt input
            input_selectors = [
                'textarea[placeholder*="prompt"]',
                'textarea[placeholder*="Prompt"]',
                '[data-testid="prompt-input"]',
                'textarea.prompt-input',
                'textarea[aria-label*="prompt"]',
                'textarea',
            ]
            
            prompt_input = None
            for selector in input_selectors:
                try:
                    element = self.page.locator(selector).first
                    if await element.is_visible(timeout=2000):
                        prompt_input = element
                        self.log(f"Found input with selector: {selector}")
                        break
                except:
                    continue
            
            if not prompt_input:
                prompt_input = self.page.get_by_role("textbox").first
                if not await prompt_input.is_visible(timeout=3000):
                    raise Exception("Could not find prompt input field")
            
            # Clear and type prompt
            await prompt_input.click()
            await prompt_input.fill("")
            await asyncio.sleep(0.5)
            await prompt_input.fill(prompt)
            self.log(f"Entered prompt: {prompt[:50]}...")
            
            # Find and click generate button
            generate_selectors = [
                'button[data-testid="generate-btn"]',
                'button:has-text("Generate")',
                'button:has-text("Create")',
                'button:has-text("Tạo")',
                '[aria-label*="generate"]',
                'button[type="submit"]',
            ]
            
            generate_btn = None
            for selector in generate_selectors:
                try:
                    element = self.page.locator(selector).first
                    if await element.is_visible(timeout=2000):
                        generate_btn = element
                        break
                except:
                    continue
            
            if not generate_btn:
                await self.page.keyboard.press("Enter")
            else:
                await generate_btn.click()
            
            self.log("Generation started, waiting for results...")
            await asyncio.sleep(5)
            
            # Wait for results
            result_selectors = [
                '[data-testid="result-image"] img',
                '.generated-image img',
                '.result-container img',
                'img[alt*="generated"]',
                'img[src*="blob:"]',
                '.output-image img',
            ]
            
            start_time = asyncio.get_event_loop().time()
            while asyncio.get_event_loop().time() - start_time < timeout:
                for selector in result_selectors:
                    try:
                        images = await self.page.locator(selector).all()
                        if images and len(images) > 0:
                            for img in images:
                                src = await img.get_attribute("src")
                                if src and (src.startswith("blob:") or src.startswith("data:") or src.startswith("http")):
                                    result_urls.append(src)
                            
                            if result_urls:
                                self.log(f"Found {len(result_urls)} images")
                                break
                    except:
                        continue
                
                if result_urls:
                    break
                
                await asyncio.sleep(2)
            
            if not result_urls:
                self.log("No images found after timeout", "warning")
            
            # Download images
            downloaded_paths = []
            for i, url in enumerate(result_urls):
                path = await self._download_image(url, prompt, i)
                if path:
                    downloaded_paths.append(path)
            
            return downloaded_paths if downloaded_paths else result_urls
            
        except Exception as e:
            self.log(f"Generation failed: {e}", "error")
            raise
    
    async def _download_image(self, url: str, prompt: str, index: int) -> Optional[str]:
        """Download image from URL and save to disk"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_prompt = "".join(c for c in prompt[:30] if c.isalnum() or c in " -_").strip()
            filename = f"{timestamp}_{safe_prompt}_{index}.png"
            filepath = Path(self.download_dir) / filename
            
            if url.startswith("blob:"):
                try:
                    image_data = await self.page.evaluate(f"""
                        async () => {{
                            const response = await fetch('{url}');
                            const blob = await response.blob();
                            return new Promise((resolve) => {{
                                const reader = new FileReader();
                                reader.onloadend = () => resolve(reader.result);
                                reader.readAsDataURL(blob);
                            }});
                        }}
                    """)
                    
                    if image_data and image_data.startswith("data:"):
                        header, encoded = image_data.split(",", 1)
                        data = base64.b64decode(encoded)
                        with open(filepath, "wb") as f:
                            f.write(data)
                        self.log(f"Saved image: {filename}")
                        return str(filepath)
                except Exception as e:
                    self.log(f"Blob download failed: {e}", "warning")
                    
            elif url.startswith("data:"):
                header, encoded = url.split(",", 1)
                data = base64.b64decode(encoded)
                with open(filepath, "wb") as f:
                    f.write(data)
                self.log(f"Saved image: {filename}")
                return str(filepath)
                
            elif url.startswith("http"):
                async with aiohttp.ClientSession() as session:
                    async with session.get(url) as response:
                        if response.status == 200:
                            data = await response.read()
                            with open(filepath, "wb") as f:
                                f.write(data)
                            self.log(f"Saved image: {filename}")
                            return str(filepath)
            
            return None
            
        except Exception as e:
            self.log(f"Download failed: {e}", "warning")
            return None
    
    async def take_screenshot(self, name: str = None) -> str:
        """Take screenshot of current page"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{name or self.worker_id}_{timestamp}.png"
        filepath = Path(self.download_dir) / "screenshots" / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        await self.page.screenshot(path=str(filepath))
        return str(filepath)


class WorkerPool:
    """Manages multiple GeminiWorker instances for parallel processing."""
    
    def __init__(self, max_workers: int = 3):
        self.max_workers = max_workers
        self.workers: Dict[str, GeminiWorker] = {}
        self._available: asyncio.Queue = asyncio.Queue()
        self._lock = asyncio.Lock()
    
    async def initialize(self, headless: bool = False) -> int:
        """Initialize worker pool"""
        async with self._lock:
            for i in range(self.max_workers):
                worker_id = f"worker_{i}"
                worker = GeminiWorker(worker_id=worker_id, headless=headless)
                if await worker.start_browser():
                    self.workers[worker_id] = worker
                    await self._available.put(worker_id)
            
            return len(self.workers)
    
    async def get_worker(self) -> Optional[GeminiWorker]:
        """Get an available worker (blocks until one is available)"""
        worker_id = await self._available.get()
        return self.workers.get(worker_id)
    
    async def release_worker(self, worker: GeminiWorker):
        """Return worker to available pool"""
        await self._available.put(worker.worker_id)
    
    async def shutdown(self):
        """Shutdown all workers"""
        for worker in self.workers.values():
            await worker.stop_browser()
        self.workers.clear()
