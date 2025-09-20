#!/usr/bin/env python3
"""
Simple test script to verify database migration functionality
"""

import logging
from database_manager import DatabaseManager
from migration_engine import MigrationEngine

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def test_database_connections():
    """Test database connections"""
    print("🔍 Testing Database Connections...")
    
    db_manager = DatabaseManager()
    
    # Test Oracle connection
    print("\n📘 Testing Oracle Connection...")
    oracle_success, oracle_msg = db_manager.test_oracle_connection(
        host="localhost",
        port=1521,
        service_name="XE",
        username="psp",
        password="psp"
    )
    print(f"Oracle: {'✅' if oracle_success else '❌'} {oracle_msg}")
    
    # Test MySQL connection  
    print("\n📗 Testing MySQL Connection...")
    mysql_success, mysql_msg = db_manager.test_mysql_connection(
        host="localhost",
        port=3306,
        database="db_psp",
        username="root",
        password=""
    )
    print(f"MySQL: {'✅' if mysql_success else '❌'} {mysql_msg}")
    
    return oracle_success and mysql_success

def test_table_discovery():
    """Test table discovery"""
    print("\n🔍 Testing Table Discovery...")
    
    db_manager = DatabaseManager()
    
    oracle_config = {
        'type': 'oracle',
        'host': 'localhost',
        'port': 1521,
        'service_name': 'XE',
        'username': 'psp',
        'password': 'psp'
    }
    
    mysql_config = {
        'type': 'mysql',
        'host': 'localhost',
        'port': 3306,
        'database': 'db_psp',
        'username': 'root',
        'password': ''
    }
    
    try:
        oracle_tables = db_manager.get_tables(oracle_config)
        mysql_tables = db_manager.get_tables(mysql_config)
        
        print(f"\n📘 Oracle Tables ({len(oracle_tables)}):")
        for table in oracle_tables[:5]:  # Show first 5
            count = db_manager.get_table_count(oracle_config, table)
            print(f"  • {table} ({count} rows)")
        
        print(f"\n📗 MySQL Tables ({len(mysql_tables)}):")
        for table in mysql_tables[:5]:  # Show first 5
            count = db_manager.get_table_count(mysql_config, table)
            print(f"  • {table} ({count} rows)")
            
        return len(oracle_tables) > 0 and len(mysql_tables) > 0
        
    except Exception as e:
        print(f"❌ Table discovery failed: {e}")
        return False

def test_simple_migration():
    """Test simple migration with debugging"""
    print("\n🔍 Testing Simple Migration...")
    
    # This is a basic test - you'll need to adjust table names based on your actual schema
    oracle_config = {
        'type': 'oracle',
        'host': 'localhost',
        'port': 1521,
        'service_name': 'XE',
        'username': 'psp',
        'password': 'psp'
    }
    
    mysql_config = {
        'type': 'mysql',
        'host': 'localhost',
        'port': 3306,
        'database': 'db_psp',
        'username': 'root',
        'password': ''
    }
    
    migration_config = {
        'batch_size': 100,
        'enable_logging': True,
        'truncate_target': False,
        'date_format': '%Y-%m-%d',
        'error_strategy': 'Stop on Error'
    }
    
    try:
        db_manager = DatabaseManager()
        migration_engine = MigrationEngine()
        
        # Get available tables
        oracle_tables = db_manager.get_tables(oracle_config)
        mysql_tables = db_manager.get_tables(mysql_config)
        
        if not oracle_tables or not mysql_tables:
            print("❌ No tables found for testing")
            return False
        
        # Find a small table for testing
        test_table = None
        for table in oracle_tables:
            count = db_manager.get_table_count(oracle_config, table)
            if 0 < count < 1000:  # Small table for testing
                test_table = table
                break
        
        if not test_table:
            print("❌ No suitable test table found")
            return False
        
        print(f"\n🧪 Testing migration of table: {test_table}")
        
        # Get column info
        oracle_columns = db_manager.get_table_columns(oracle_config, test_table)
        print(f"Oracle columns: {[col['name'] for col in oracle_columns]}")
        
        # Simple column mapping (map to itself for testing)
        column_mappings = {col['name']: col['name'] for col in oracle_columns[:3]}  # Test first 3 columns
        
        print(f"Column mappings: {column_mappings}")
        
        # Find a matching MySQL table or use the same name
        target_table = test_table if test_table in mysql_tables else mysql_tables[0]
        
        print(f"Target table: {target_table}")
        
        # Run migration
        success, message = migration_engine.migrate_table(
            oracle_config,
            mysql_config,
            test_table,
            target_table,
            column_mappings,
            migration_config
        )
        
        print(f"Migration result: {'✅' if success else '❌'} {message}")
        
        return success
        
    except Exception as e:
        print(f"❌ Migration test failed: {e}")
        import traceback
        print(f"Full error: {traceback.format_exc()}")
        return False

def main():
    """Main test function"""
    print("🚀 Database Migration Test Suite")
    print("=" * 50)
    
    tests = [
        ("Database Connections", test_database_connections),
        ("Table Discovery", test_table_discovery),
        ("Simple Migration", test_simple_migration),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n📋 Running: {test_name}")
        try:
            if test_func():
                print(f"✅ {test_name} PASSED")
                passed += 1
            else:
                print(f"❌ {test_name} FAILED")
        except Exception as e:
            print(f"❌ {test_name} ERROR: {e}")
    
    print(f"\n📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! The migration fixes are working.")
    else:
        print("⚠️  Some tests failed. Check the error messages above.")

if __name__ == "__main__":
    main() 