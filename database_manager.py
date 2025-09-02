import cx_Oracle
import pymysql
import pandas as pd
from sqlalchemy import create_engine, text, Engine
import streamlit as st
from typing import Dict, List, Tuple, Any, Optional
import logging

class DatabaseManager:
    """Handles database connections and operations for Oracle and MySQL"""
    
    def __init__(self):
        self.oracle_engine: Optional[Engine] = None
        self.mysql_engine: Optional[Engine] = None
        self.logger = logging.getLogger(__name__)
    
    def test_oracle_connection(self, host: str, port: int, service_name: str, 
                             username: str, password: str) -> Tuple[bool, str]:
        """Test Oracle database connection"""
        try:
            # Create connection string
            dsn = cx_Oracle.makedsn(host, port, service_name=service_name)
            connection_string = f"oracle+cx_oracle://{username}:{password}@{dsn}"
            
            # Test connection
            engine = create_engine(connection_string)
            with engine.connect() as conn:
                result = conn.execute(text("SELECT 1 FROM DUAL"))
                result.fetchone()
            
            self.oracle_engine = engine
            return True, "Oracle connection successful!"
            
        except Exception as e:
            self.logger.error(f"Oracle connection failed: {str(e)}")
            return False, f"Oracle connection failed: {str(e)}"
    
    def test_mysql_connection(self, host: str, port: int, database: str, 
                            username: str, password: str) -> Tuple[bool, str]:
        """Test MySQL database connection"""
        try:
            # Create connection string
            password_part = f":{password}" if password else ""
            connection_string = f"mysql+pymysql://{username}{password_part}@{host}:{port}/{database}"
            
            # Test connection
            engine = create_engine(connection_string)
            with engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                result.fetchone()
            
            self.mysql_engine = engine
            return True, "MySQL connection successful!"
            
        except Exception as e:
            self.logger.error(f"MySQL connection failed: {str(e)}")
            return False, f"MySQL connection failed: {str(e)}"
    
    def get_engine(self, config: Dict[str, Any]):
        """Get database engine based on configuration"""
        if config['type'] == 'oracle':
            if not self.oracle_engine:
                # Support both SID and service_name
                if 'sid' in config:
                    dsn = cx_Oracle.makedsn(config['host'], config['port'], 
                                          sid=config['sid'])
                else:
                    dsn = cx_Oracle.makedsn(config['host'], config['port'], 
                                          service_name=config['service_name'])
                connection_string = f"oracle+cx_oracle://{config['username']}:{config['password']}@{dsn}"
                self.oracle_engine = create_engine(connection_string)
            return self.oracle_engine
        
        elif config['type'] == 'mysql':
            if not self.mysql_engine:
                password_part = f":{config['password']}" if config['password'] else ""
                connection_string = f"mysql+pymysql://{config['username']}{password_part}@{config['host']}:{config['port']}/{config['database']}"
                # Add autocommit for MySQL and other optimization parameters
                self.mysql_engine = create_engine(
                    connection_string,
                    isolation_level="AUTOCOMMIT",  # Enable autocommit
                    pool_pre_ping=True,  # Verify connections before use
                    pool_recycle=3600,   # Recycle connections every hour
                    echo=False           # Set to True for SQL debugging
                )
            return self.mysql_engine
    
    def get_tables(self, config: Dict[str, Any]) -> List[str]:
        """Get list of tables from database"""
        try:
            engine = self.get_engine(config)
            
            if config['type'] == 'oracle':
                query = """
                SELECT table_name 
                FROM user_tables 
                ORDER BY table_name
                """
            else:  # MySQL
                query = f"""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = '{config['database']}'
                ORDER BY table_name
                """
            
            with engine.connect() as conn:
                result = conn.execute(text(query))
                tables = [row[0] for row in result.fetchall()]
            
            return tables
            
        except Exception as e:
            self.logger.error(f"Failed to get tables: {str(e)}")
            st.error(f"Failed to get tables: {str(e)}")
            return []
    
    def get_table_columns(self, config: Dict[str, Any], table_name: str) -> List[Dict[str, Any]]:
        """Get column information for a table"""
        try:
            engine = self.get_engine(config)
            
            if config['type'] == 'oracle':
                query = """
                SELECT column_name, data_type, data_length, nullable
                FROM user_tab_columns 
                WHERE table_name = :table_name
                ORDER BY column_id
                """
                params = {'table_name': table_name.upper()}
            else:  # MySQL
                query = """
                SELECT column_name, data_type, 
                       CASE WHEN character_maximum_length IS NOT NULL 
                            THEN character_maximum_length
                            ELSE numeric_precision 
                       END as data_length,
                       is_nullable
                FROM information_schema.columns 
                WHERE table_schema = :schema_name AND table_name = :table_name
                ORDER BY ordinal_position
                """
                params = {'schema_name': config['database'], 'table_name': table_name}
            
            with engine.connect() as conn:
                result = conn.execute(text(query), params)
                columns = []
                for row in result.fetchall():
                    columns.append({
                        'name': row[0],
                        'type': row[1],
                        'length': row[2] if row[2] else 0,
                        'nullable': row[3]
                    })
            
            return columns
            
        except Exception as e:
            self.logger.error(f"Failed to get columns for {table_name}: {str(e)}")
            st.error(f"Failed to get columns for {table_name}: {str(e)}")
            return []
    
    def get_table_count(self, config: Dict[str, Any], table_name: str) -> int:
        """Get row count for a table"""
        try:
            engine = self.get_engine(config)
            query = f"SELECT COUNT(*) FROM {table_name}"
            
            with engine.connect() as conn:
                result = conn.execute(text(query))
                count = result.scalar()
            
            return count
            
        except Exception as e:
            self.logger.error(f"Failed to get count for {table_name}: {str(e)}")
            return 0
    
    def get_table_data(self, config: Dict[str, Any], table_name: str, 
                      columns: Optional[List[str]] = None, limit: Optional[int] = None, 
                      offset: int = 0) -> pd.DataFrame:
        """Get data from a table"""
        try:
            engine = self.get_engine(config)
            
            # Build query
            if columns:
                column_list = ", ".join(columns)
            else:
                column_list = "*"
            
            query = f"SELECT {column_list} FROM {table_name}"
            
            if config['type'] == 'oracle':
                if limit:
                    query += f" OFFSET {offset} ROWS FETCH NEXT {limit} ROWS ONLY"
            else:  # MySQL
                if limit:
                    query += f" LIMIT {limit} OFFSET {offset}"
            
            with engine.connect() as conn:
                df = pd.read_sql(query, conn)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Failed to get data from {table_name}: {str(e)}")
            return pd.DataFrame()
    
    def execute_query(self, config: Dict[str, Any], query: str, 
                     params: Dict[str, Any] = None) -> Tuple[bool, str]:
        """Execute a query"""
        try:
            engine = self.get_engine(config)
            
            with engine.connect() as conn:
                if params:
                    conn.execute(text(query), params)
                else:
                    conn.execute(text(query))
                conn.commit()
            
            return True, "Query executed successfully"
            
        except Exception as e:
            self.logger.error(f"Failed to execute query: {str(e)}")
            return False, str(e)
    
    def insert_data(self, config: Dict[str, Any], table_name: str, 
                   data: pd.DataFrame, batch_size: int = 1000, preserve_ids: bool = False) -> Tuple[bool, str]:
        """Insert data into a table with optional ID preservation for auto-increment columns"""
        try:
            engine = self.get_engine(config)
            
            if data.empty:
                return True, "No data to insert"

            # Debug: Print data info
            self.logger.info(f"Inserting {len(data)} rows into {table_name}")
            self.logger.info(f"Data columns: {list(data.columns)}")
            self.logger.info(f"ID Preservation: {preserve_ids}")

            # -----------------------------------------------------------------
            # Align DataFrame columns with the destination table schema
            # Any columns that do NOT exist in the target table will be ignored
            # -----------------------------------------------------------------
            target_columns_info = self.get_table_columns(config, table_name)
            target_col_names = [col_info['name'] for col_info in target_columns_info]
            target_col_set_lower = {col_name.lower() for col_name in target_col_names}

            # Identify extra columns present in the DataFrame but absent in the table
            extra_cols = [col for col in data.columns if col.lower() not in target_col_set_lower]
            if extra_cols:
                self.logger.warning(
                    f"⚠️ Ignoring columns not present in target table {table_name}: {extra_cols}")
                data = data.drop(columns=extra_cols)
                self.logger.info(f"✅ Data columns after drop: {list(data.columns)}")
            
            # Get auto-increment columns if we're preserving IDs
            auto_increment_cols = []
            if preserve_ids and config['type'] == 'mysql':
                auto_increment_cols = self.get_auto_increment_columns(config, table_name)
                if auto_increment_cols:
                    self.logger.info(f"🔑 Found auto-increment columns to preserve: {auto_increment_cols}")
                    
                    # Disable foreign key checks temporarily for bulk insert
                    if engine is not None:
                        with engine.connect() as conn:
                            conn.execute(text("SET foreign_key_checks = 0"))
                            self.logger.info("🔧 Temporarily disabled foreign key checks for ID preservation")

            # For MySQL, use autocommit mode instead of transactions
            total_rows = len(data)
            inserted_rows = 0
            
            if config['type'] == 'mysql':
                # MySQL - use autocommit, no transactions
                self.logger.info(f"Using MySQL autocommit mode for {table_name}")
                
                for i in range(0, total_rows, batch_size):
                    batch = data.iloc[i:i+batch_size]
                    
                    # Clean the data before insertion
                    batch_clean = batch.copy()
                    
                    # Replace NaN with None for proper NULL handling
                    batch_clean = batch_clean.where(pd.notna(batch_clean), None)
                    
                    # QUICK FIX: Convert Yes/No to 1/0 for MySQL boolean columns
                    for col in batch_clean.columns:
                        if batch_clean[col].dtype == 'object':
                            # Check if this column contains Yes/No values
                            sample_values = batch_clean[col].dropna().astype(str).str.upper().unique()[:10]
                            if any(val in ['YES', 'NO', 'Y', 'N'] for val in sample_values):
                                self.logger.info(f"🔧 QUICK FIX: Converting Y/N → 0/1 for column {col}")
                                batch_clean[col] = batch_clean[col].map(
                                    lambda x: 1 if str(x).upper() in ['YES', 'Y'] else 
                                             0 if str(x).upper() in ['NO', 'N'] else x
                                )
                            # Check if this looks like a datetime column with empty strings
                            elif ('date' in col.lower() or 'time' in col.lower()):
                                # Replace empty strings with NULL for datetime columns
                                batch_clean[col] = batch_clean[col].replace('', None)
                                self.logger.info(f"🔧 QUICK FIX: Replaced empty strings with NULL for datetime column {col}")
                            else:
                                # Convert to string for other object columns
                                batch_clean[col] = batch_clean[col].astype(str)
                        
                        # QUICK FIX: Convert Oracle float IDs to MySQL integers
                        elif batch_clean[col].dtype in ['float64', 'float32']:
                            # Check if this looks like an ID column that should be integer
                            if ('id' in col.lower() or col.lower().endswith('_id') or 
                                'rank' in col.lower() or 'unit' in col.lower() or 'appt' in col.lower() or 'arm' in col.lower()):
                                self.logger.info(f"🔧 QUICK FIX: Converting float → int for ID column {col}")
                                # Convert float to int, handling NaN values
                                batch_clean[col] = batch_clean[col].fillna(0).astype('int64')
                    
                    # Also add sort_order if missing for lookup tables
                    if (table_name.startswith('lookup_') and
                        'sort_order' in target_col_set_lower and
                        'sort_order' not in batch_clean.columns):
                        batch_clean['sort_order'] = range(1, len(batch_clean) + 1)
                        self.logger.info(f"🔢 Added sort_order column with sequence values 1-{len(batch_clean)}")
                    
                    self.logger.info(f"Inserting batch {i//batch_size + 1} of {len(batch_clean)} rows")
                    
                    # Insert batch directly with autocommit
                    try:
                        rows_inserted = batch_clean.to_sql(
                            table_name, 
                            engine, 
                            if_exists='append', 
                            index=False, 
                            method='multi',
                            chunksize=min(batch_size, 500)  # Smaller chunks for MySQL
                        )
                        
                        inserted_rows += len(batch_clean)
                        self.logger.info(f"Successfully inserted batch {i//batch_size + 1}: {len(batch_clean)} rows")
                        
                        # Force a small delay to ensure MySQL processes the insert
                        import time
                        time.sleep(0.1)
                        
                    except Exception as batch_error:
                        self.logger.error(f"Failed to insert batch {i//batch_size + 1}: {str(batch_error)}")
                        
                        # Try inserting row by row for this batch
                        self.logger.info(f"Attempting row-by-row insertion for batch {i//batch_size + 1}")
                        row_by_row_success = 0
                        
                        for idx, row in batch_clean.iterrows():
                            try:
                                single_row_df = pd.DataFrame([row])
                                single_row_df.to_sql(
                                    table_name, 
                                    engine, 
                                    if_exists='append', 
                                    index=False, 
                                    method='multi'
                                )
                                row_by_row_success += 1
                            except Exception as row_error:
                                self.logger.error(f"Failed to insert row {idx}: {str(row_error)}")
                        
                        inserted_rows += row_by_row_success
                        self.logger.info(f"Row-by-row insertion: {row_by_row_success}/{len(batch_clean)} successful")
                
                # Re-enable foreign key checks and update auto-increment if needed
                if preserve_ids and auto_increment_cols and engine is not None:
                    with engine.connect() as conn:
                        # Re-enable foreign key checks
                        conn.execute(text("SET foreign_key_checks = 1"))
                        self.logger.info("🔧 Re-enabled foreign key checks")
                        
                        # Update auto-increment counter for each auto-increment column
                        for auto_col in auto_increment_cols:
                            if auto_col in data.columns:
                                max_id = data[auto_col].max()
                                if pd.notna(max_id) and max_id > 0:
                                    next_id = int(max_id) + 1
                                    alter_query = f"ALTER TABLE {table_name} AUTO_INCREMENT = {next_id}"
                                    conn.execute(text(alter_query))
                                    self.logger.info(f"🔑 Updated AUTO_INCREMENT for {table_name}.{auto_col} to {next_id}")
                        
                        conn.commit()
            
            else:
                # Oracle - use transaction-based approach
                self.logger.info(f"Using transaction mode for Oracle table {table_name}")
                
                with engine.begin() as conn:
                    for i in range(0, total_rows, batch_size):
                        batch = data.iloc[i:i+batch_size]
                        
                        # Clean the data before insertion
                        batch_clean = batch.copy()
                        
                        # Replace NaN with None for proper NULL handling
                        batch_clean = batch_clean.where(pd.notna(batch_clean), None)
                        
                        # Insert batch
                        rows_inserted = batch_clean.to_sql(
                            table_name, 
                            conn, 
                            if_exists='append', 
                            index=False, 
                            method='multi'
                        )
                        
                        inserted_rows += len(batch_clean)
                        self.logger.info(f"Inserted batch {i//batch_size + 1}: {len(batch_clean)} rows")
            
            # Verify insertion by counting rows
            final_count = self.get_table_count(config, table_name)
            self.logger.info(f"Table {table_name} now has {final_count} total rows")
            
            success_msg = f"Successfully inserted {inserted_rows} rows into {table_name}. Table now has {final_count} total rows."
            if preserve_ids and auto_increment_cols:
                success_msg += f" Auto-increment preserved for columns: {auto_increment_cols}"
            
            return True, success_msg
            
        except Exception as e:
            error_msg = f"Failed to insert data into {table_name}: {str(e)}"
            self.logger.error(error_msg)
            # Also log the full traceback for debugging
            import traceback
            self.logger.error(f"Full traceback: {traceback.format_exc()}")
            return False, error_msg
    
    def truncate_table(self, config: Dict[str, Any], table_name: str) -> Tuple[bool, str]:
        """Truncate a table"""
        try:
            engine = self.get_engine(config)
            
            if config['type'] == 'oracle':
                query = f"TRUNCATE TABLE {table_name}"
            else:  # MySQL
                query = f"DELETE FROM {table_name}"
            
            with engine.begin() as conn:  # Use begin() for automatic commit
                result = conn.execute(text(query))
                self.logger.info(f"Truncated table {table_name}")
            
            # Verify truncation
            final_count = self.get_table_count(config, table_name)
            self.logger.info(f"Table {table_name} now has {final_count} rows after truncation")
            
            return True, f"Successfully truncated {table_name}"
            
        except Exception as e:
            error_msg = f"Failed to truncate {table_name}: {str(e)}"
            self.logger.error(error_msg)
            return False, error_msg
    
    def close_connections(self):
        """Close all database connections"""
        if self.oracle_engine:
            self.oracle_engine.dispose()
            self.oracle_engine = None
        
        if self.mysql_engine:
            self.mysql_engine.dispose()
            self.mysql_engine = None
    
    def get_auto_increment_columns(self, config: Dict[str, Any], table_name: str) -> List[str]:
        """Get list of auto-increment columns for a table"""
        auto_increment_columns = []
        try:
            if config['type'] == 'mysql':
                engine = self.get_engine(config)
                from sqlalchemy import text
                
                with engine.connect() as conn:
                    # Query to find auto-increment columns
                    result = conn.execute(text("""
                        SELECT COLUMN_NAME
                        FROM INFORMATION_SCHEMA.COLUMNS 
                        WHERE TABLE_SCHEMA = :schema 
                        AND TABLE_NAME = :table_name 
                        AND EXTRA LIKE '%auto_increment%'
                    """), {'schema': config['database'], 'table_name': table_name})
                    
                    auto_increment_columns = [row[0] for row in result.fetchall()]
                    
                    if auto_increment_columns:
                        self.logger.info(f"🔧 Found auto-increment columns in {table_name}: {auto_increment_columns}")
            
            return auto_increment_columns
            
        except Exception as e:
            self.logger.error(f"Failed to get auto-increment columns for {table_name}: {str(e)}")
            return auto_increment_columns
    
    def get_database_objects(self, config: Dict[str, Any], object_types: List[str] = None) -> List[Dict[str, str]]:
        """Get list of database objects (tables, views, materialized views) with their types"""
        try:
            engine = self.get_engine(config)
            objects = []
            
            if object_types is None:
                object_types = ['TABLE', 'VIEW', 'MATERIALIZED VIEW']
            
            if config['type'] == 'oracle':
                queries = []
                
                if 'TABLE' in object_types:
                    queries.append("""
                        SELECT table_name as object_name, 'TABLE' as object_type
                        FROM user_tables
                    """)
                
                if 'VIEW' in object_types:
                    queries.append("""
                        SELECT view_name as object_name, 'VIEW' as object_type
                        FROM user_views
                    """)
                
                if 'MATERIALIZED VIEW' in object_types:
                    queries.append("""
                        SELECT mview_name as object_name, 'MATERIALIZED VIEW' as object_type
                        FROM user_mviews
                    """)
                
                if queries:
                    query = " UNION ALL ".join(queries) + " ORDER BY object_name"
                else:
                    return []
                    
            else:  # MySQL
                type_conditions = []
                
                if 'TABLE' in object_types:
                    type_conditions.append("table_type = 'BASE TABLE'")
                
                if 'VIEW' in object_types:
                    type_conditions.append("table_type = 'VIEW'")
                
                # MySQL doesn't have materialized views by default, but we can check for them
                if 'MATERIALIZED VIEW' in object_types:
                    type_conditions.append("table_type = 'MATERIALIZED VIEW'")
                
                if type_conditions:
                    query = f"""
                        SELECT table_name as object_name, 
                               CASE 
                                   WHEN table_type = 'BASE TABLE' THEN 'TABLE'
                                   WHEN table_type = 'VIEW' THEN 'VIEW'
                                   WHEN table_type = 'MATERIALIZED VIEW' THEN 'MATERIALIZED VIEW'
                                   ELSE table_type
                               END as object_type
                        FROM information_schema.tables 
                        WHERE table_schema = '{config['database']}' 
                        AND ({' OR '.join(type_conditions)})
                        ORDER BY object_name
                    """
                else:
                    return []
            
            with engine.connect() as conn:
                result = conn.execute(text(query))
                for row in result.fetchall():
                    objects.append({
                        'name': row[0],
                        'type': row[1]
                    })
            
            self.logger.info(f"Found {len(objects)} database objects: {[f'{obj['name']} ({obj['type']})' for obj in objects[:5]]}{'...' if len(objects) > 5 else ''}")
            return objects
            
        except Exception as e:
            self.logger.error(f"Failed to get database objects: {str(e)}")
            st.error(f"Failed to get database objects: {str(e)}")
            return [] 