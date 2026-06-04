#!/usr/bin/env python3
"""
Quick start script for AI Workflow Automation System
Run this to get started quickly!
"""

import subprocess
import sys
import os

def run_command(cmd, description):
    """Run a command and report status."""
    print(f"\n{'='*60}")
    print(f"📋 {description}")
    print(f"{'='*60}")
    result = subprocess.run(cmd, shell=True)
    return result.returncode == 0

def main():
    print("\n" + "="*60)
    print("🚀 AI WORKFLOW AUTOMATION - QUICK START")
    print("="*60)
    
    # Check Python version
    if sys.version_info < (3, 10):
        print("❌ Python 3.10+ required!")
        sys.exit(1)
    
    print(f"✅ Python {sys.version_info.major}.{sys.version_info.minor} detected")
    
    # Install dependencies
    if not run_command(
        "pip install -q fastapi uvicorn pydantic pydantic-settings python-dotenv pytest pytest-cov httpx",
        "Installing dependencies"
    ):
        print("❌ Failed to install dependencies")
        sys.exit(1)
    
    # Run tests
    if not run_command(
        "python -m pytest tests/ -v --tb=short",
        "Running test suite"
    ):
        print("❌ Tests failed")
        sys.exit(1)
    
    # Summary
    print("\n" + "="*60)
    print("✅ SETUP COMPLETE!")
    print("="*60)
    print("""
Next steps:

1. Start the API server:
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

2. Check health:
   curl http://localhost:8000/health

3. Execute workflow:
   curl -X POST http://localhost:8000/api/v1/workflows/execute \\
     -H "Content-Type: application/json" \\
     -d '{"workflow_id": "test", "input_data": {"text": "hello"}}'

4. View documentation:
   - README.md - Project overview
   - API.md - API endpoints
   - GITHUB_UPLOAD.md - How to push to GitHub

5. Run with Docker:
   docker-compose up --build

Ready to develop! 🎉
""")

if __name__ == "__main__":
    main()
