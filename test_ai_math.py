#!/usr/bin/env python3
"""
Test script to verify AI math functionality works locally.
Run this before starting Flask server to ensure everything is configured correctly.
"""
import os
import sys

# Add the app directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

# Set environment variables for testing
os.environ['LOCAL_LLM_MODEL'] = 'mistralai/Mistral-7B-Instruct-v0.3'
os.environ['LOCAL_LLM_DEVICE'] = 'cpu'
os.environ['HUGGINGFACE_API_URL'] = ''
os.environ['HUGGINGFACE_API_KEY'] = ''

def test_imports():
    """Test that all required imports work."""
    print("Testing imports...")
    try:
        from transformers import pipeline
        print("✓ transformers import successful")
    except Exception as e:
        print(f"✗ transformers import failed: {e}")
        return False
    
    try:
        import torch
        print("✓ torch import successful")
    except Exception as e:
        print(f"✗ torch import failed: {e}")
        return False
    
    return True

def test_local_client():
    """Test LocalMathClient functionality."""
    print("\nTesting LocalMathClient...")
    try:
        from services.hf_client import LocalMathClient
        
        # Test availability
        available = LocalMathClient.available()
        print(f"LocalMathClient.available(): {available}")
        
        if not available:
            print("✗ LocalMathClient not available - check LOCAL_LLM_MODEL environment variable")
            return False
        
        # Test simple math problem
        print("Testing with simple equation: 2x + 5 = 17")
        result = LocalMathClient.solve("2x + 5 = 17", locale="ar")
        
        print(f"Success: {result.get('success')}")
        if result.get('success'):
            print(f"MathJS: {result.get('mathjs')}")
            print(f"Result: {result.get('result')}")
            print(f"Steps: {result.get('steps')}")
            print("✓ LocalMathClient test successful")
            return True
        else:
            print(f"✗ LocalMathClient test failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ LocalMathClient test failed with exception: {e}")
        return False

def main():
    print("=== AI Math Functionality Test ===")
    print(f"Python executable: {sys.executable}")
    print(f"LOCAL_LLM_MODEL: {os.environ.get('LOCAL_LLM_MODEL')}")
    print(f"LOCAL_LLM_DEVICE: {os.environ.get('LOCAL_LLM_DEVICE')}")
    
    # Test imports first
    if not test_imports():
        print("\n❌ Import tests failed. Please install missing packages.")
        return 1
    
    # Test LocalMathClient
    if not test_local_client():
        print("\n❌ LocalMathClient tests failed.")
        return 1
    
    print("\n✅ All tests passed! AI Math functionality should work in Flask.")
    print("\nNext steps:")
    print("1. Restart your Flask server")
    print("2. Go to /admin/tools/science")
    print("3. Try the 'حل بالذكاء الاصطناعي' button")
    return 0

if __name__ == "__main__":
    sys.exit(main())
