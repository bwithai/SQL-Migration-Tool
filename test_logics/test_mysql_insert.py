#!/usr/bin/env python3
"""
Simple test to verify MySQL autocommit insertion works
"""

import pandas as pd
import logging
from database_manager import DatabaseManager

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def test_mysql_autocommit_insert():
    """Test MySQL insertion with autocommit"""
    print("🧪 Testing MySQL Autocommit Insert")
    
    # MySQL config
    mysql_config = {
        'type': 'mysql',
        'host': 'localhost',
        'port': 3306,
        'database': 'db_psp',
        'username': 'root',
        'password': ''
    }
    
    db_manager = DatabaseManager()
    
    # Test connection first
    print("\n📗 Testing MySQL Connection...")
    success, message = db_manager.test_mysql_connection(
        mysql_config['host'],
        mysql_config['port'],
        mysql_config['database'],
        mysql_config['username'],
        mysql_config['password']
    )
    
    if not success:
        print(f"❌ MySQL connection failed: {message}")
        return False
    
    print(f"✅ MySQL connection successful")
    
    # Get list of tables
    tables = db_manager.get_tables(mysql_config)
    if not tables:
        print("❌ No MySQL tables found")
        return False
    
    print(f"📋 Found {len(tables)} MySQL tables: {tables[:5]}...")
    
    # Use the first table for testing
    test_table = tables[0]
    print(f"🎯 Testing with table: {test_table}")
    
    # Get current row count
    initial_count = db_manager.get_table_count(mysql_config, test_table)
    print(f"📊 Initial row count: {initial_count}")
    
    # Create simple test data
    test_data = pd.DataFrame({
        'test_col1': ['test_value_1', 'test_value_2'],
        'test_col2': [123, 456],
        'test_col3': ['A', 'B']
    })
    
    print(f"🧪 Attempting to insert {len(test_data)} test rows...")
    
    # Try to insert test data
    success, message = db_manager.insert_data(mysql_config, test_table, test_data, batch_size=100)
    
    print(f"📝 Insert result: {message}")
    
    # Check final row count
    final_count = db_manager.get_table_count(mysql_config, test_table)
    print(f"📊 Final row count: {final_count}")
    
    rows_added = final_count - initial_count
    print(f"📈 Rows actually added: {rows_added}")
    
    if rows_added > 0:
        print(f"✅ SUCCESS: {rows_added} rows were added to {test_table}")
        return True
    else:
        print(f"❌ FAILURE: No rows were added despite success message")
        return False

def test_direct_sql_insert():
    """Test direct SQL insert to MySQL"""
    print("\n🔧 Testing Direct SQL Insert")
    
    mysql_config = {
        'type': 'mysql',
        'host': 'localhost',
        'port': 3306,
        'database': 'db_psp',
        'username': 'root',
        'password': ''
    }
    
    db_manager = DatabaseManager()
    
    # Get tables
    tables = db_manager.get_tables(mysql_config)
    if not tables:
        print("❌ No tables found")
        return False
    
    test_table = tables[0]
    
    # Get table columns
    columns = db_manager.get_table_columns(mysql_config, test_table)
    if not columns:
        print(f"❌ No columns found for {test_table}")
        return False
    
    print(f"📋 Table {test_table} columns: {[col['name'] for col in columns]}")
    
    # Try a simple INSERT statement
    first_col = columns[0]['name']
    if columns[0]['type'].upper() in ['VARCHAR', 'TEXT', 'CHAR']:
        sql = f"INSERT INTO {test_table} ({first_col}) VALUES ('test_direct_insert')"
    else:
        sql = f"INSERT INTO {test_table} ({first_col}) VALUES (999)"
    
    print(f"🧪 Executing: {sql}")
    
    initial_count = db_manager.get_table_count(mysql_config, test_table)
    
    success, message = db_manager.execute_query(mysql_config, sql)
    
    final_count = db_manager.get_table_count(mysql_config, test_table)
    
    print(f"📝 Query result: {message}")
    print(f"📊 Rows before: {initial_count}, after: {final_count}")
    
    if final_count > initial_count:
        print("✅ Direct SQL insert worked!")
        return True
    else:
        print("❌ Direct SQL insert failed")
        return False

def main():
    """Main test runner"""
    print("🚀 MySQL Autocommit Test Suite")
    print("=" * 50)
    
    tests = [
        ("MySQL Autocommit Insert", test_mysql_autocommit_insert),
        ("Direct SQL Insert", test_direct_sql_insert),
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
            print(f"💥 {test_name} ERROR: {e}")
            import traceback
            print(f"🔍 Traceback: {traceback.format_exc()}")
    
    print(f"\n📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! MySQL autocommit is working.")
    else:
        print("⚠️  Some tests failed. The MySQL autocommit fix needs more work.")

if __name__ == "__main__":
    main() 