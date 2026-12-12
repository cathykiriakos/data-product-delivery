#!/usr/bin/env python
"""
NiData Test Runner
Runs all tests and provides comprehensive report
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run_test_module(module_name):
    """Run a test module and return results"""
    print(f"\n{'='*60}")
    print(f"Running {module_name}")
    print('='*60)
    
    try:
        module = __import__(f'tests.{module_name}', fromlist=['main'])
        result = module.main()
        return result == 0
    except Exception as e:
        print(f"❌ Failed to run {module_name}: {e}")
        return False

def check_environment():
    """Check if environment is properly set up"""
    print("="*60)
    print("Environment Check")
    print("="*60)
    
    # Check Python version
    print(f"Python version: {sys.version}")
    
    # Check working directory
    print(f"Working directory: {os.getcwd()}")
    
    # Check if key files exist
    key_files = [
        'config.yaml',
        'schema_setup.py',
        'streamlit_app.py',
        'requirements.txt'
    ]
    
    all_found = True
    for file in key_files:
        if os.path.exists(file):
            print(f"  ✅ {file}")
        else:
            print(f"  ❌ {file} NOT FOUND")
            all_found = False
    
    if not all_found:
        print("\n⚠️  Warning: Some key files are missing.")
        print("   Make sure you're running this from the repository root.")
    
    return all_found

def check_dependencies():
    """Check if required dependencies are installed"""
    print("\n" + "="*60)
    print("Dependency Check")
    print("="*60)
    
    required = {
        'yaml': 'pyyaml',
        'pandas': 'pandas'
    }
    
    optional = {
        'streamlit': 'streamlit',
        'pytest': 'pytest',
        'black': 'black',
        'flake8': 'flake8'
    }
    
    all_required = True
    
    print("\nRequired dependencies:")
    for module, package in required.items():
        try:
            __import__(module)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ❌ {package} NOT INSTALLED")
            all_required = False
    
    print("\nOptional dependencies:")
    for module, package in optional.items():
        try:
            __import__(module)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ⚠️  {package} not installed (optional)")
    
    if not all_required:
        print("\n⚠️  Missing required dependencies!")
        print("   Run: pip install -r requirements.txt")
    
    return all_required

def main():
    """Run all tests"""
    print("="*60)
    print("NiData Comprehensive Test Suite")
    print("="*60)
    
    # Check environment
    if not check_environment():
        print("\n⚠️  Environment check failed. Fix issues and try again.")
        return 1
    
    # Check dependencies
    if not check_dependencies():
        print("\n⚠️  Dependency check failed. Install requirements and try again.")
        return 1
    
    # Run all test modules
    test_modules = [
        'test_config',
        'test_imports'
    ]
    
    results = {}
    for module in test_modules:
        results[module] = run_test_module(module)
    
    # Print summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    
    passed = sum(1 for v in results.values() if v)
    failed = len(results) - passed
    
    for module, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} - {module}")
    
    print("\n" + "="*60)
    print(f"Total: {passed} passed, {failed} failed out of {len(results)} test suites")
    print("="*60)
    
    if failed == 0:
        print("\n🎉 All tests passed! NiData is ready to go!")
        print("\nNext steps:")
        print("  1. Test Streamlit app: streamlit run streamlit_app.py")
        print("  2. Deploy to Databricks (see TESTING_GUIDE_DATABRICKS.md)")
        print("  3. Run integration tests")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please review the output above.")
        print("\nTroubleshooting:")
        print("  1. Make sure you're in the repository root directory")
        print("  2. Make sure all dependencies are installed: pip install -r requirements.txt")
        print("  3. Check for syntax errors in Python files")
        return 1

if __name__ == "__main__":
    exit(main())
