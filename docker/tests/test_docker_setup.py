"""
Test Docker Setup and Configuration
Tests that all Docker components are properly configured
"""

import os
import sys
import yaml
import subprocess
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'app'))


class TestDockerSetup:
    """Test Docker configuration and setup"""

    def test_docker_compose_exists(self):
        """Test that docker-compose.yml exists"""
        compose_file = Path(__file__).parent.parent / 'docker' / 'docker-compose.yml'
        assert compose_file.exists(), "docker-compose.yml not found"
        print("✅ docker-compose.yml found")

    def test_docker_compose_valid(self):
        """Test that docker-compose.yml is valid YAML"""
        compose_file = Path(__file__).parent.parent / 'docker' / 'docker-compose.yml'
        with open(compose_file, 'r') as f:
            config = yaml.safe_load(f)

        assert config is not None, "docker-compose.yml is empty"
        assert 'services' in config, "No services defined in docker-compose.yml"
        assert 'postgres' in config['services'], "PostgreSQL service not defined"
        assert 'streamlit-app' in config['services'], "Streamlit service not defined"
        print("✅ docker-compose.yml is valid")

    def test_dockerfiles_exist(self):
        """Test that Dockerfiles exist"""
        docker_dir = Path(__file__).parent.parent / 'docker'

        dockerfile = docker_dir / 'Dockerfile'
        assert dockerfile.exists(), "Dockerfile not found"

        dockerfile_streamlit = docker_dir / 'Dockerfile.streamlit'
        assert dockerfile_streamlit.exists(), "Dockerfile.streamlit not found"

        print("✅ All Dockerfiles found")

    def test_schema_sql_exists(self):
        """Test that schema.sql exists"""
        schema_file = Path(__file__).parent.parent / 'docker' / 'schema.sql'
        assert schema_file.exists(), "schema.sql not found"

        # Verify it has content
        with open(schema_file, 'r') as f:
            content = f.read()
        assert len(content) > 100, "schema.sql appears to be empty"
        assert 'CREATE TABLE' in content, "schema.sql doesn't contain CREATE TABLE statements"

        print("✅ schema.sql found and valid")

    def test_config_files_exist(self):
        """Test that configuration files exist"""
        config_dir = Path(__file__).parent.parent / 'config'

        required_files = [
            'config.yaml',
            'config.dev.yaml',
            'config.prod.yaml',
            '.env.example'
        ]

        for file_name in required_files:
            file_path = config_dir / file_name
            assert file_path.exists(), f"{file_name} not found in config directory"

        print("✅ All configuration files found")

    def test_directory_structure(self):
        """Test that required directories exist"""
        base_dir = Path(__file__).parent.parent

        required_dirs = [
            'app',
            'config',
            'docker',
            'prompts',
            'tests',
            'uploads',
            'artifacts',
            'logs'
        ]

        for dir_name in required_dirs:
            dir_path = base_dir / dir_name
            assert dir_path.exists(), f"{dir_name} directory not found"

        print("✅ All required directories exist")

    def test_agent_prompts_exist(self):
        """Test that agent prompt files exist"""
        prompts_dir = Path(__file__).parent.parent / 'prompts'

        expected_prompts = [
            'requirements_analyzer.txt',
            'architecture_designer.txt',
            'code_generator.txt',
            'test_case_generator.txt',
            'documentation_generator.txt',
            'quality_validator.txt',
            'lineage_mapper.txt',
            'impact_analyzer.txt'
        ]

        for prompt_file in expected_prompts:
            prompt_path = prompts_dir / prompt_file
            assert prompt_path.exists(), f"{prompt_file} not found in prompts directory"

        print("✅ All agent prompt files found")

    def test_python_app_files_exist(self):
        """Test that Python application files exist"""
        app_dir = Path(__file__).parent.parent / 'app'

        required_files = [
            'schema_setup.py',
            'csv_bulk_loader.py',
            'agent_orchestration.py',
            'tableau_integration.py',
            'streamlit_app.py'
        ]

        for file_name in required_files:
            file_path = app_dir / file_name
            assert file_path.exists(), f"{file_name} not found in app directory"

        print("✅ All Python application files found")

    def test_requirements_txt_exists(self):
        """Test that requirements.txt exists and has dependencies"""
        req_file = Path(__file__).parent.parent / 'requirements.txt'
        assert req_file.exists(), "requirements.txt not found"

        with open(req_file, 'r') as f:
            lines = f.readlines()

        assert len(lines) > 5, "requirements.txt appears to be incomplete"
        assert any('streamlit' in line.lower() for line in lines), "streamlit not in requirements"
        assert any('pandas' in line.lower() for line in lines), "pandas not in requirements"

        print("✅ requirements.txt found and valid")


def run_tests():
    """Run all tests"""
    print("\n" + "="*80)
    print("NiData Docker Setup Tests")
    print("="*80 + "\n")

    test = TestDockerSetup()
    tests = [
        ('Docker Compose File', test.test_docker_compose_exists),
        ('Docker Compose Validity', test.test_docker_compose_valid),
        ('Dockerfiles', test.test_dockerfiles_exist),
        ('Schema SQL', test.test_schema_sql_exists),
        ('Config Files', test.test_config_files_exist),
        ('Directory Structure', test.test_directory_structure),
        ('Agent Prompts', test.test_agent_prompts_exist),
        ('Python App Files', test.test_python_app_files_exist),
        ('Requirements File', test.test_requirements_txt_exists),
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
