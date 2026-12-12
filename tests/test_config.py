"""Test configuration loading"""
import yaml
import os

def test_config_files_exist():
    """Test that all required config files exist"""
    print("Testing config files exist...")
    required_files = ['config.yaml', 'config.dev.yaml', 'config.prod.yaml']
    
    for file in required_files:
        if os.path.exists(file):
            print(f"  ✅ {file} found")
        else:
            print(f"  ❌ {file} NOT FOUND")
            return False
    return True

def test_config_loads():
    """Test that config files load without errors"""
    print("\nTesting config loading...")
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        assert config is not None
        assert 'platform' in config
        assert 'database' in config
        assert 'application' in config
        print("  ✅ Config loads successfully")
        return True
    except Exception as e:
        print(f"  ❌ Config load failed: {e}")
        return False

def test_nidata_branding():
    """Test that NiData branding is correct"""
    print("\nTesting NiData branding...")
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        app_name = config['application']['name']
        catalog = config['database']['catalog']
        
        assert app_name == 'NiData', f"Expected 'NiData', got '{app_name}'"
        assert catalog == 'nidata', f"Expected 'nidata', got '{catalog}'"
        
        print(f"  ✅ Application name: {app_name}")
        print(f"  ✅ Catalog name: {catalog}")
        return True
    except Exception as e:
        print(f"  ❌ Branding check failed: {e}")
        return False

def test_config_structure():
    """Test that config has all required keys"""
    print("\nTesting config structure...")
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        # Check platform config
        assert 'type' in config['platform']
        print("  ✅ Platform config OK")
        
        # Check database config
        assert 'catalog' in config['database']
        assert 'schemas' in config['database']
        print("  ✅ Database config OK")
        
        # Check application config
        assert 'name' in config['application']
        assert 'page_title' in config['application']
        print("  ✅ Application config OK")
        
        return True
    except Exception as e:
        print(f"  ❌ Structure check failed: {e}")
        return False

def test_dev_config_overrides():
    """Test that dev config properly overrides base config"""
    print("\nTesting dev config overrides...")
    try:
        with open('config.yaml', 'r') as f:
            base_config = yaml.safe_load(f)
        
        with open('config.dev.yaml', 'r') as f:
            dev_config = yaml.safe_load(f)
        
        # Dev catalog should be different
        base_catalog = base_config['database']['catalog']
        dev_catalog = dev_config['database']['catalog']
        
        assert dev_catalog == 'nidata_dev', f"Expected 'nidata_dev', got '{dev_catalog}'"
        assert base_catalog != dev_catalog, "Dev catalog should differ from base"
        
        print(f"  ✅ Base catalog: {base_catalog}")
        print(f"  ✅ Dev catalog: {dev_catalog}")
        return True
    except Exception as e:
        print(f"  ❌ Override check failed: {e}")
        return False

def main():
    """Run all configuration tests"""
    print("="*60)
    print("NiData Configuration Tests")
    print("="*60)
    
    tests = [
        test_config_files_exist,
        test_config_loads,
        test_nidata_branding,
        test_config_structure,
        test_dev_config_overrides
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
        print("🎉 All configuration tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed. Please review the output above.")
        return 1

if __name__ == "__main__":
    exit(main())
