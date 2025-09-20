#!/usr/bin/env python3
"""
Test script to demonstrate ID preservation functionality
"""

import pandas as pd
import logging
from database_manager import DatabaseManager

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_id_preservation():
    """Test the ID preservation functionality"""
    
    # Database configurations (adjust as needed)
    mysql_config = {
        'type': 'mysql',
        'host': 'localhost',
        'port': 3306,
        'database': 'db_psp',
        'username': 'root',
        'password': ''
    }
    
    db_manager = DatabaseManager()
    
    # Test table name
    test_table = 'test_id_preservation'
    
    try:
        # Create test table with auto-increment ID
        create_table_query = f"""
        CREATE TABLE IF NOT EXISTS {test_table} (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            description TEXT,
            created_date DATETIME DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB
        """
        
        logger.info("Creating test table...")
        success, message = db_manager.execute_query(mysql_config, create_table_query)
        if not success:
            logger.error(f"Failed to create test table: {message}")
            return
        
        # Clear table
        logger.info("Clearing test table...")
        success, message = db_manager.truncate_table(mysql_config, test_table)
        if not success:
            logger.error(f"Failed to truncate test table: {message}")
            return
        
        # Test data with specific IDs (simulating Oracle data)
        test_data = pd.DataFrame({
            'id': [100, 200, 300, 150, 250],  # Non-sequential IDs like from Oracle
            'name': ['Test User 1', 'Test User 2', 'Test User 3', 'Test User 4', 'Test User 5'],
            'description': ['Description 1', 'Description 2', 'Description 3', 'Description 4', 'Description 5']
        })
        
        logger.info("Test data to insert:")
        logger.info(f"\n{test_data}")
        
        # Test 1: Insert WITHOUT ID preservation (normal auto-increment)
        logger.info("\n=== TEST 1: Normal insertion (auto-increment) ===")
        test_data_no_id = test_data.drop('id', axis=1)  # Remove ID column
        success, message = db_manager.insert_data(mysql_config, test_table, test_data_no_id, preserve_ids=False)
        logger.info(f"Insert result: {success}, {message}")
        
        # Check what IDs were assigned
        result_data = db_manager.get_table_data(mysql_config, test_table, limit=10)
        logger.info("Table contents after normal insertion:")
        logger.info(f"\n{result_data}")
        
        # Clear table for next test
        db_manager.truncate_table(mysql_config, test_table)
        
        # Test 2: Insert WITH ID preservation
        logger.info("\n=== TEST 2: ID preservation insertion ===")
        success, message = db_manager.insert_data(mysql_config, test_table, test_data, preserve_ids=True)
        logger.info(f"Insert result: {success}, {message}")
        
        # Check that original IDs were preserved
        result_data = db_manager.get_table_data(mysql_config, test_table, limit=10)
        logger.info("Table contents after ID preservation insertion:")
        logger.info(f"\n{result_data}")
        
        # Test 3: Insert a new record to verify auto-increment continues correctly
        logger.info("\n=== TEST 3: New record after ID preservation ===")
        new_record = pd.DataFrame({
            'name': ['New Auto Record'],
            'description': ['This should get ID 301 (max_preserved_id + 1)']
        })
        success, message = db_manager.insert_data(mysql_config, test_table, new_record, preserve_ids=False)
        logger.info(f"Insert result: {success}, {message}")
        
        # Check final table state
        result_data = db_manager.get_table_data(mysql_config, test_table, limit=10)
        logger.info("Final table contents:")
        logger.info(f"\n{result_data}")
        
        # Verify auto-increment value
        auto_increment_info = db_manager.execute_query(mysql_config, f"SHOW CREATE TABLE {test_table}")
        logger.info("Table creation info to check AUTO_INCREMENT value:")
        logger.info(f"{auto_increment_info}")
        
        logger.info("\n✅ ID preservation test completed successfully!")
        
    except Exception as e:
        logger.error(f"Test failed: {str(e)}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
    
    finally:
        # Cleanup: Drop test table
        try:
            logger.info(f"Cleaning up test table: {test_table}")
            db_manager.execute_query(mysql_config, f"DROP TABLE IF EXISTS {test_table}")
        except Exception as e:
            logger.warning(f"Could not clean up test table: {str(e)}")
        
        # Close connections
        db_manager.close_connections()

if __name__ == "__main__":
    test_id_preservation() 