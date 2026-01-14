"""
Gemini Generator - Flask API Server
Provides REST API endpoints for the Gemini image generation service.
"""

import os
import asyncio
import tempfile
from pathlib import Path
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import Gemini modules
from gemini import GeminiService, get_service

app = Flask(__name__)
CORS(app)

# Global event loop for async operations
loop = asyncio.new_event_loop()


def run_async(coro):
    """Run async coroutine in sync context"""
    return loop.run_until_complete(coro)


def get_gemini() -> GeminiService:
    """Get Gemini service instance"""
    return get_service()


# ============ Account Endpoints ============

@app.route('/api/accounts', methods=['GET'])
def get_accounts():
    """Get all accounts with stats"""
    service = get_gemini()
    return jsonify({
        "accounts": service.get_accounts(),
        "stats": service.get_account_stats()
    })


@app.route('/api/accounts', methods=['POST'])
def add_account():
    """Add a new account"""
    data = request.json or {}
    email = data.get('email')
    cookies = data.get('cookies')
    
    if not email:
        return jsonify({"error": "Email is required"}), 400
    
    service = get_gemini()
    account = service.add_account(email, cookies)
    return jsonify({
        "account": account.to_dict(),
        "message": "Account added successfully"
    })


@app.route('/api/accounts/<account_id>', methods=['DELETE'])
def delete_account(account_id):
    """Delete an account"""
    service = get_gemini()
    if service.delete_account(account_id):
        return jsonify({"message": "Account deleted"})
    return jsonify({"error": "Account not found"}), 404


@app.route('/api/accounts/<account_id>/refresh', methods=['POST'])
def refresh_account(account_id):
    """Refresh account session (placeholder)"""
    return jsonify({"message": "Session refresh initiated"})


# ============ Prompt Endpoints ============

@app.route('/api/prompts', methods=['GET'])
def get_prompts():
    """Get prompts with optional category filter"""
    category = request.args.get('category')
    service = get_gemini()
    
    prompts = service.get_prompts(category)
    categories = list(set(p['category'] for p in prompts))
    
    return jsonify({
        "prompts": prompts,
        "categories": categories,
        "stats": service.get_prompt_stats()
    })


@app.route('/api/prompts', methods=['POST'])
def add_prompt():
    """Add a new prompt"""
    data = request.json or {}
    text = data.get('text')
    category = data.get('category', 'custom')
    
    if not text:
        return jsonify({"error": "Prompt text is required"}), 400
    
    service = get_gemini()
    prompt = service.add_prompt(text, category)
    return jsonify({
        "prompt": prompt,
        "message": "Prompt added"
    })


@app.route('/api/prompts/<prompt_id>', methods=['DELETE'])
def delete_prompt(prompt_id):
    """Delete a prompt"""
    service = get_gemini()
    if service.prompt_library.delete_prompt(prompt_id):
        return jsonify({"message": "Prompt deleted"})
    return jsonify({"error": "Prompt not found"}), 404


@app.route('/api/prompts/random', methods=['GET'])
def random_prompt():
    """Get a random prompt"""
    category = request.args.get('category')
    service = get_gemini()
    prompt = service.get_random_prompt(category)
    
    if prompt:
        return jsonify({"prompt": prompt})
    return jsonify({"error": "No prompts available"}), 404


@app.route('/api/prompts/import', methods=['POST'])
def import_prompts():
    """Import prompts from file"""
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    # Save to temp file
    temp_dir = tempfile.mkdtemp()
    file_path = os.path.join(temp_dir, file.filename)
    file.save(file_path)
    
    try:
        service = get_gemini()
        file_ext = file.filename.rsplit('.', 1)[-1].lower()
        
        if file_ext == 'txt':
            count = service.import_prompts_txt(file_path)
        elif file_ext in ['xlsx', 'xls']:
            count = service.import_prompts_excel(file_path)
        else:
            return jsonify({"error": "Unsupported file type"}), 400
        
        return jsonify({
            "count": count,
            "message": f"Imported {count} prompts"
        })
    finally:
        os.remove(file_path)
        os.rmdir(temp_dir)


# ============ Queue Endpoints ============

@app.route('/api/queue', methods=['GET'])
def get_queue():
    """Get queue status and requests"""
    service = get_gemini()
    return jsonify({
        "requests": service.get_all_requests(),
        "stats": service.get_queue_status(),
        "is_running": service.is_running
    })


@app.route('/api/generate', methods=['POST'])
def generate():
    """Submit a prompt for image generation"""
    data = request.json or {}
    prompt = data.get('prompt')
    priority = data.get('priority', 'normal')
    
    if not prompt:
        return jsonify({"error": "Prompt is required"}), 400
    
    service = get_gemini()
    request_obj = run_async(service.submit_prompt(prompt, priority))
    return jsonify({
        "request": request_obj.to_dict(),
        "message": "Request submitted"
    })


@app.route('/api/queue/<request_id>', methods=['DELETE'])
def cancel_request(request_id):
    """Cancel a pending request"""
    service = get_gemini()
    if run_async(service.cancel_request(request_id)):
        return jsonify({"message": "Request cancelled"})
    return jsonify({"error": "Request not found or cannot be cancelled"}), 404


# ============ Service Control ============

@app.route('/api/start', methods=['POST'])
def start_service():
    """Start the image generation service"""
    service = get_gemini()
    data = request.json or {}
    max_workers = data.get('max_workers', 2)
    headless = data.get('headless', False)
    
    service.max_workers = max_workers
    service.headless = headless
    
    if run_async(service.start()):
        return jsonify({
            "message": "Service started",
            "is_running": True
        })
    return jsonify({"error": "Failed to start service"}), 500


@app.route('/api/stop', methods=['POST'])
def stop_service():
    """Stop the service"""
    service = get_gemini()
    run_async(service.stop())
    return jsonify({
        "message": "Service stopped",
        "is_running": False
    })


@app.route('/api/status', methods=['GET'])
def get_status():
    """Get overall service status"""
    service = get_gemini()
    return jsonify({
        "is_running": service.is_running,
        "accounts": service.get_account_stats(),
        "queue": service.get_queue_status(),
        "prompts": service.get_prompt_stats()
    })


# ============ Image Access ============

@app.route('/api/images/<path:filename>', methods=['GET'])
def get_image(filename):
    """Serve generated images"""
    image_dir = Path.home() / ".gemini-generator" / "images"
    file_path = image_dir / filename
    
    if file_path.exists():
        return send_file(str(file_path))
    return jsonify({"error": "Image not found"}), 404


# ============ Main ============

if __name__ == '__main__':
    print("""
╔═══════════════════════════════════════════════════╗
║       Gemini Multi-Account Image Generator        ║
║                   API Server                      ║
╚═══════════════════════════════════════════════════╝
    """)
    
    # Install playwright browsers on first run
    try:
        from playwright.sync_api import sync_playwright
    except:
        print("Installing Playwright browsers...")
        os.system("playwright install chromium")
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )
