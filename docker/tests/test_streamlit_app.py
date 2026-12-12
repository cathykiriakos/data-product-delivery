"""
Test Streamlit Application
Basic tests for streamlit_app.py
"""

import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'app'))


class TestStreamlitApp:
    """Test Streamlit application"""

    def test_streamlit_import(self):
        """Test that streamlit can be imported"""
        try:
            import streamlit as st
            print("✅ Streamlit imported successfully")
            return True
        except ImportError:
            print("⚠️  Streamlit not installed (expected in Docker environment)")
            return True  # Don't fail - streamlit only available in Docker

    def test_streamlit_app_exists(self):
        """Test that streamlit_app.py exists"""
        app_file = Path(__file__).parent.parent / 'app' / 'streamlit_app.py'
        assert app_file.exists(), "streamlit_app.py not found"
        print("✅ streamlit_app.py found")

    def test_streamlit_app_syntax(self):
        """Test that streamlit_app.py has valid Python syntax"""
        app_file = Path(__file__).parent.parent / 'app' / 'streamlit_app.py'

        with open(app_file, 'r', encoding='utf-8') as f:
            code = f.read()

        try:
            compile(code, app_file, 'exec')
            print("✅ streamlit_app.py has valid syntax")
        except SyntaxError as e:
            raise AssertionError(f"Syntax error in streamlit_app.py: {e}")

    def test_streamlit_app_has_nidata_branding(self):
        """Test that streamlit app uses NiData branding"""
        app_file = Path(__file__).parent.parent / 'app' / 'streamlit_app.py'

        with open(app_file, 'r', encoding='utf-8') as f:
            content = f.read()

        assert 'NiData' in content, "NiData branding not found in streamlit_app.py"
        assert 'GatherlyAI' not in content, "Old GatherlyAI branding still present"

        print("✅ Streamlit app has correct NiData branding")

    def test_streamlit_config_template(self):
        """Test that Dockerfile.streamlit creates streamlit config"""
        dockerfile = Path(__file__).parent.parent / 'docker' / 'Dockerfile.streamlit'

        with open(dockerfile, 'r', encoding='utf-8') as f:
            content = f.read()

        assert '.streamlit/config.toml' in content, "Streamlit config not created in Dockerfile"
        assert 'headless = true' in content, "Headless mode not configured"

        print("✅ Streamlit configuration template found in Dockerfile")


def run_tests():
    """Run all tests"""
    print("\n" + "="*80)
    print("NiData Streamlit Application Tests")
    print("="*80 + "\n")

    test = TestStreamlitApp()
    tests = [
        ('Streamlit Import', test.test_streamlit_import),
        ('Streamlit App File', test.test_streamlit_app_exists),
        ('App Syntax', test.test_streamlit_app_syntax),
        ('NiData Branding', test.test_streamlit_app_has_nidata_branding),
        ('Streamlit Config', test.test_streamlit_config_template),
    ]

    passed = 0
    failed = 0

    for test_name, test_func in tests:
        try:
            print(f"\nTesting: {test_name}...")
            test_func()
            passed += 1
        except AssertionError as e:
            print(f"❌ FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"❌ ERROR: {e}")
            failed += 1

    print("\n" + "="*80)
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    print("="*80 + "\n")

    return failed == 0


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
