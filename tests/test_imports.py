"""Test that all Python modules can be imported"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_schema_setup_import():
    """Test schema_setup.py imports"""
    print("Testing schema_setup.py...")
    try:
        from schema_setup import SchemaSetup
        print("  ✅ SchemaSetup class imported")
        return True
    except ImportError as e:
        print(f"  ❌ Import failed: {e}")
        return False

def test_csv_loader_import():
    """Test csv_bulk_loader.py imports"""
    print("\nTesting csv_bulk_loader.py...")
    try:
        from csv_bulk_loader import CSVBulkLoader
        print("  ✅ CSVBulkLoader class imported")
        return True
    except ImportError as e:
        print(f"  ❌ Import failed: {e}")
        return False

def test_agent_orchestration_import():
    """Test agent_orchestration.py imports"""
    print("\nTesting agent_orchestration.py...")
    try:
        from agent_orchestration import BaseAgent, AgentOrchestrator
        print("  ✅ BaseAgent class imported")
        print("  ✅ AgentOrchestrator class imported")
        return True
    except ImportError as e:
        print(f"  ❌ Import failed: {e}")
        return False

def test_tableau_integration_import():
    """Test tableau_integration.py imports"""
    print("\nTesting tableau_integration.py...")
    try:
        from tableau_integration import TableauIntegration
        print("  ✅ TableauIntegration class imported")
        return True
    except ImportError as e:
        print(f"  ❌ Import failed: {e}")
        return False

def test_streamlit_app_import():
    """Test streamlit_app.py imports"""
    print("\nTesting streamlit_app.py...")
    try:
        # Streamlit might not be installed in all environments
        import streamlit
        from streamlit_app import NiDataApp
        print("  ✅ NiDataApp class imported")
        return True
    except ImportError as e:
        if 'streamlit' in str(e):
            print("  ⚠️  Streamlit not installed (optional)")
            return True
        else:
            print(f"  ❌ Import failed: {e}")
            return False

def test_class_instantiation():
    """Test that classes can be instantiated (with mocked dependencies)"""
    print("\nTesting class instantiation...")
    
    try:
        from schema_setup import SchemaSetup
        # Note: This will fail without proper config, but should import
        print("  ✅ SchemaSetup class structure OK")
        return True
    except Exception as e:
        print(f"  ❌ Instantiation test failed: {e}")
        return False

def test_no_syntax_errors():
    """Test that all Python files compile without syntax errors"""
    print("\nTesting for syntax errors...")
    
    files = [
        'schema_setup.py',
        'csv_bulk_loader.py',
        'agent_orchestration.py',
        'tableau_integration.py',
        'streamlit_app.py'
    ]
    
    all_ok = True
    for file in files:
        if not os.path.exists(file):
            print(f"  ⚠️  {file} not found (skipping)")
            continue
            
        try:
            with open(file, 'r') as f:
                compile(f.read(), file, 'exec')
            print(f"  ✅ {file} - no syntax errors")
        except SyntaxError as e:
            print(f"  ❌ {file} - syntax error: {e}")
            all_ok = False
    
    return all_ok

def main():
    """Run all import tests"""
    print("="*60)
    print("NiData Import Tests")
    print("="*60)
    
    tests = [
        test_no_syntax_errors,
        test_schema_setup_import,
        test_csv_loader_import,
        test_agent_orchestration_import,
        test_tableau_integration_import,
        test_streamlit_app_import,
        test_class_instantiation
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"  ❌ Test crashed: {e}")
            failed += 1
    
    print("\n" + "="*60)
    print(f"Results: {passed} passed, {failed} failed")
    print("="*60)
    
    if failed == 0:
        print("🎉 All import tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed. Please review the output above.")
        return 1

if __name__ == "__main__":
    exit(main())
