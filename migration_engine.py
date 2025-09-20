import pandas as pd
import logging
from typing import Dict, List, Tuple, Any, Optional
from datetime import datetime
import time
import streamlit as st
from database_manager import DatabaseManager
from utils import DataTypeConverter, BlobFileManager, generate_django_password_hash

class MigrationEngine:
    """Handles the actual data migration process"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.data_converter = DataTypeConverter()
        self.blob_manager = None  # Initialize when needed
        self.logger = logging.getLogger(__name__)
    
    def migrate_table(self, source_config: Dict[str, Any], target_config: Dict[str, Any],
                     source_table: str, target_table: str, column_mappings: Dict[str, str],
                     migration_config: Dict[str, Any]) -> Tuple[bool, str]:
        """Migrate data from source table to target table"""
        try:
            # FORCED DEBUG - VERY FIRST THING
            print(f"🚨🚨🚨 FORCED DEBUG: migrate_table called! {source_table} → {target_table}")
            self.logger.info(f"🚨🚨🚨 FORCED DEBUG: migrate_table called! {source_table} → {target_table}")
            print(f"🚨🚨🚨 FORCED DEBUG: column_mappings = {column_mappings}")
            self.logger.info(f"🚨🚨🚨 FORCED DEBUG: column_mappings = {column_mappings}")
            
            # Get migration settings
            batch_size = migration_config.get('batch_size', 1000)
            truncate_target = migration_config.get('truncate_target', False)
            enable_logging = migration_config.get('enable_logging', True)
            
            if enable_logging:
                self.logger.info(f"Starting migration: {source_table} → {target_table}")
                self.logger.info(f"Column mappings: {column_mappings}")
            
            # Validate column mappings
            if not column_mappings:
                return False, "No column mappings defined for this table"
            
            # Get initial target table count
            initial_target_count = self.db_manager.get_table_count(target_config, target_table)
            self.logger.info(f"Target table {target_table} initial count: {initial_target_count}")
            
            # Truncate target table if requested
            if truncate_target:
                success, message = self.db_manager.truncate_table(target_config, target_table)
                if not success:
                    return False, f"Failed to truncate target table: {message}"
                self.logger.info(f"Target table {target_table} truncated")
            
            # Get source data count
            total_rows = self.db_manager.get_table_count(source_config, source_table)
            self.logger.info(f"Source table {source_table} has {total_rows} rows")
            
            if total_rows == 0:
                return True, "No data to migrate"
            
            # Get column information for validation
            source_columns = [col for col in column_mappings.keys()]
            
            # Validate source columns exist
            source_table_cols = self.db_manager.get_table_columns(source_config, source_table)
            source_col_names = [col['name'] for col in source_table_cols]
            
            missing_cols = [col for col in source_columns if col not in source_col_names]
            if missing_cols:
                return False, f"Source columns not found: {missing_cols}"
            
            # Migrate data in batches
            migrated_rows = 0
            errors = []
            
            for offset in range(0, total_rows, batch_size):
                try:
                    self.logger.info(f"Processing batch: rows {offset} to {offset + batch_size}")
                    
                    # Get batch of data from source
                    self.logger.info(f"🔍 Attempting to retrieve data from {source_table}")
                    self.logger.info(f"🔍 Requested columns: {source_columns}")
                    self.logger.info(f"🔍 Batch size: {batch_size}, Offset: {offset}")
                    
                    source_data = self.db_manager.get_table_data(
                        source_config, source_table, source_columns, batch_size, offset
                    )
                    
                    self.logger.info(f"🔍 Raw data retrieval result - Shape: {source_data.shape if not source_data.empty else 'EMPTY'}")
                    
                    if source_data.empty:
                        self.logger.error(f"❌ No data retrieved for batch starting at {offset}")
                        self.logger.info(f"🔍 Trying to retrieve ALL columns to debug...")
                        
                        # Try getting data without column filtering
                        debug_data = self.db_manager.get_table_data(
                            source_config, source_table, None, 5, 0
                        )
                        self.logger.info(f"🔍 Debug retrieval (all columns, 5 rows): {debug_data.shape if not debug_data.empty else 'EMPTY'}")
                        if not debug_data.empty:
                            self.logger.info(f"🔍 Available columns in source: {list(debug_data.columns)}")
                            self.logger.info(f"🔍 Sample data: {debug_data.head(2).to_dict()}")
                        break
                    
                    self.logger.info(f"✅ Retrieved {len(source_data)} rows from source")
                    self.logger.info(f"📋 Source data columns: {list(source_data.columns)}")
                    self.logger.info(f"🔍 Sample source data: {source_data.head(2).to_dict()}")
                    
                    # Transform data
                    self.logger.info(f"🔄 Starting data transformation...")
                    transformed_data = self.transform_data(
                        source_data, column_mappings, source_table, migration_config,
                        target_config, target_table
                    )
                    
                    if transformed_data.empty:
                        self.logger.error("❌ No data after transformation!")
                        self.logger.info(f"🔍 Original data shape: {source_data.shape}")
                        self.logger.info(f"🔍 Column mappings used: {column_mappings}")
                        continue
                    
                    self.logger.info(f"✅ Transformed data shape: {transformed_data.shape}")
                    self.logger.info(f"📋 Transformed columns: {list(transformed_data.columns)}")
                    self.logger.info(f"🔍 Sample transformed data: {transformed_data.head(2).to_dict()}")
                    
                    # Insert data into target
                    self.logger.info(f"🔄 Attempting to INSERT {len(transformed_data)} rows into {target_table}")
                    self.logger.info(f"🔍 INSERT columns: {list(transformed_data.columns)}")
                    self.logger.info(f"🔍 INSERT sample: {transformed_data.head(1).to_dict()}")
                    
                    # Check if we should preserve Oracle IDs
                    preserve_ids = migration_config.get('preserve_oracle_ids', False)
                    
                    success, message = self.db_manager.insert_data(
                        target_config, target_table, transformed_data, batch_size, preserve_ids
                    )
                    
                    self.logger.info(f"🔍 INSERT result: success={success}, message='{message}'")
                    
                    if success:
                        migrated_rows += len(transformed_data)
                        self.logger.info(f"Successfully inserted batch. Total migrated: {migrated_rows}/{total_rows}")
                        
                        # Verify insertion by checking target table count
                        current_target_count = self.db_manager.get_table_count(target_config, target_table)
                        self.logger.info(f"Target table {target_table} now has {current_target_count} rows")
                    else:
                        error_msg = f"Batch {offset//batch_size + 1}: {message}"
                        errors.append(error_msg)
                        self.logger.error(error_msg)
                        
                        # Check error strategy
                        error_strategy = migration_config.get('error_strategy', 'Ask User')
                        if error_strategy == 'Stop on Error':
                            return False, f"Migration stopped due to error: {message}"
                        elif error_strategy == 'Skip and Continue':
                            continue
                
                except Exception as e:
                    error_msg = f"Error processing batch {offset//batch_size + 1}: {str(e)}"
                    errors.append(error_msg)
                    self.logger.error(error_msg)
                    
                    # Log full traceback for debugging
                    import traceback
                    self.logger.error(f"Full traceback: {traceback.format_exc()}")
                    
                    error_strategy = migration_config.get('error_strategy', 'Ask User')
                    if error_strategy == 'Stop on Error':
                        return False, error_msg
            
            # Final verification
            final_target_count = self.db_manager.get_table_count(target_config, target_table)
            self.logger.info(f"Final target table {target_table} count: {final_target_count}")
            
            # Return results
            if errors:
                error_summary = f"Migration completed with {len(errors)} errors. " + \
                              f"Migrated {migrated_rows}/{total_rows} rows. " + \
                              f"Target table now has {final_target_count} rows. " + \
                              f"Errors: {'; '.join(errors[:3])}"
                return False, error_summary
            else:
                success_msg = f"Successfully migrated {migrated_rows} rows. Target table now has {final_target_count} rows."
                return True, success_msg
                
        except Exception as e:
            error_msg = f"Migration failed for {source_table}: {str(e)}"
            self.logger.error(error_msg)
            # Log full traceback
            import traceback
            self.logger.error(f"Full traceback: {traceback.format_exc()}")
            return False, error_msg
    
    def transform_data(self, data: pd.DataFrame, column_mappings: Dict[str, str],
                      table_name: str, migration_config: Dict[str, Any],
                      target_config: Optional[Dict[str, Any]] = None, target_table: Optional[str] = None) -> pd.DataFrame:
        """Transform data according to column mappings and conversion rules"""
        try:
            print(f"🚨 FORCED DEBUG: transform_data called for table {table_name}")
            self.logger.info(f"🚨 FORCED DEBUG: transform_data called for table {table_name}")
            print(f"🚨 FORCED DEBUG: column_mappings = {column_mappings}")
            self.logger.info(f"🚨 FORCED DEBUG: column_mappings = {column_mappings}")
            
            # Create new dataframe with mapped columns
            transformed_data = pd.DataFrame()
            
            # Get auto-increment columns for ID preservation logic
            auto_increment_columns = []
            if target_config and target_table and target_config.get('type') == 'mysql':
                auto_increment_columns = self.db_manager.get_auto_increment_columns(target_config, target_table)
                if auto_increment_columns:
                    self.logger.info(f"🔑 Found auto-increment columns: {auto_increment_columns}")
            
            # Create case-insensitive column lookup
            actual_columns = {col.upper(): col for col in data.columns}
            self.logger.info(f"🔍 Available columns (case mapping): {actual_columns}")
            
            for source_col, target_col in column_mappings.items():
                print(f"🚨 FORCED DEBUG: Processing column {source_col} → {target_col}")
                self.logger.info(f"🚨 FORCED DEBUG: Processing column {source_col} → {target_col}")
                
                # Check if this is an auto-increment column and ID preservation is enabled
                preserve_ids = migration_config.get('preserve_oracle_ids', False)
                is_auto_increment = target_col in auto_increment_columns
                
                if is_auto_increment and not preserve_ids:
                    # Skip auto-increment columns only if ID preservation is NOT enabled
                    self.logger.info(f"⏭️ Skipping auto-increment column: {target_col} (ID preservation disabled)")
                    continue
                elif is_auto_increment and preserve_ids:
                    self.logger.info(f"🔑 Processing auto-increment column: {target_col} (ID preservation enabled)")
                
                # Try exact match first
                if source_col in data.columns:
                    actual_col_name = source_col
                # Try case-insensitive match
                elif source_col.upper() in actual_columns:
                    actual_col_name = actual_columns[source_col.upper()]
                    self.logger.info(f"🔄 Mapped {source_col} → {actual_col_name} (case fix)")
                else:
                    self.logger.warning(f"⚠️ Column {source_col} not found in data. Available: {list(data.columns)}")
                    continue
                
                # Get the data
                column_data = pd.Series(data[actual_col_name].copy())
                print(f"🚨 FORCED DEBUG: About to call apply_column_transformations for {source_col}")
                self.logger.info(f"🚨 FORCED DEBUG: About to call apply_column_transformations for {source_col}")
                
                # Apply transformations (pass target column info for auto Y/N detection)
                target_column_info = None
                if target_config and target_table and target_config.get('type') == 'mysql':
                    mysql_columns = self.db_manager.get_table_columns(target_config, target_table)
                    target_column_info = next((col for col in mysql_columns if col['name'] == target_col), None)
                
                print(f"🚨 FORCED DEBUG: target_column_info = {target_column_info}")
                self.logger.info(f"🚨 FORCED DEBUG: target_column_info = {target_column_info}")
                
                column_data = self.apply_column_transformations(
                    column_data, source_col, table_name, migration_config, target_column_info, target_config
                )
                
                print(f"🚨 FORCED DEBUG: After apply_column_transformations, sample data: {list(column_data.head(3))}")
                self.logger.info(f"🚨 FORCED DEBUG: After apply_column_transformations, sample data: {list(column_data.head(3))}")
                
                # Add to transformed data
                transformed_data[target_col] = column_data
                self.logger.info(f"✅ Mapped {actual_col_name} → {target_col} ({len(column_data)} values)")

            # Check for missing required MySQL columns and add them with default values
            if target_config and target_table and target_config.get('type') == 'mysql':
                mysql_columns = self.db_manager.get_table_columns(target_config, target_table)

                # Fix nullable detection - handle both boolean and string values
                required_mysql_cols = []
                for col in mysql_columns:
                    col_name = col['name']
                    is_nullable = col['nullable']

                    # Handle different nullable formats: False, 'NO', 'N', etc.
                    if isinstance(is_nullable, str):
                        is_required = is_nullable.upper() in ['NO', 'N', 'FALSE', '0']
                    else:
                        is_required = not is_nullable

                    if is_required and col_name not in auto_increment_columns:
                        required_mysql_cols.append(col_name)

                self.logger.info(f"🔍 Required MySQL columns (non-nullable, non-auto): {required_mysql_cols}")

                missing_cols = [col for col in required_mysql_cols if col not in transformed_data.columns]
                print(missing_cols)
                if missing_cols:
                    self.logger.info(f"🔧 Adding missing required MySQL columns with defaults: {missing_cols}")

                    for missing_col in missing_cols:
                        # Get column info to check data type
                        col_info = next((col for col in mysql_columns if col['name'] == missing_col), None)
                        col_type = col_info['type'].lower() if col_info else ''

                        # Add default values based on column type/name
                        if 'sort_order' in missing_col.lower() or 'order' in missing_col.lower():
                            # Generate sequence numbers for sort_order
                            transformed_data[missing_col] = range(1, len(transformed_data) + 1)
                            self.logger.info(f"🔢 Added {missing_col} with sequence values 1-{len(transformed_data)}")
                        elif 'delete' in missing_col.lower():
                            # Default to False for delete flags
                            transformed_data[missing_col] = False
                            self.logger.info(f"🚫 Added {missing_col} with default value: False")
                        elif ('date' in col_type or 'time' in col_type or 'timestamp' in col_type or
                              any(pattern in missing_col.lower() for pattern in ['date', 'time', 'created', 'updated', 'insert', 'modify'])):
                            # Default to current timestamp for datetime columns
                            current_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            transformed_data[missing_col] = current_timestamp
                            self.logger.info(f"📅 Added {missing_col} with current timestamp: {current_timestamp}")
                        elif any(col_type in missing_col.lower() for col_type in ['int', 'number', 'count']):
                            # Default to 0 for numeric columns
                            transformed_data[missing_col] = 0
                            self.logger.info(f"🔢 Added {missing_col} with default value: 0")
                        else:
                            # Default to empty string for text columns
                            transformed_data[missing_col] = ''
                            self.logger.info(f"📝 Added {missing_col} with default value: ''")
                else:
                    self.logger.info(f"✅ All required MySQL columns are present: {required_mysql_cols}")

            # Handle BLOB file extraction if enabled
            blob_enabled = migration_config.get('extract_blob_files', False)
            if blob_enabled and not transformed_data.empty:
                self.logger.info(f"🗂️ BLOB extraction enabled - processing table {table_name}")
                
                # Initialize BLOB manager if not already done
                if not self.blob_manager:
                    blob_output_folder = migration_config.get('blob_output_folder', 'migrated_files')
                    self.blob_manager = BlobFileManager(blob_output_folder)
                    self.logger.info(f"📁 Initialized BLOB manager with output folder: {blob_output_folder}")
                
                # Get Oracle table columns to detect BLOB fields
                oracle_columns = self.db_manager.get_table_columns(
                    {'type': 'oracle', **migration_config.get('oracle', {})}, 
                    table_name
                )
                
                # Detect BLOB columns in the original Oracle table
                blob_columns = self.blob_manager.detect_blob_columns(oracle_columns)
                
                if blob_columns:
                    self.logger.info(f"🔍 Found BLOB columns in {table_name}: {blob_columns}")
                    
                    # Find which BLOB columns are mapped to MySQL
                    mapped_blob_columns = []
                    for blob_col in blob_columns:
                        # Check if this BLOB column is mapped to a MySQL column
                        for oracle_col, mysql_col in column_mappings.items():
                            if oracle_col.upper() == blob_col.upper() and mysql_col in transformed_data.columns:
                                mapped_blob_columns.append(mysql_col)
                                self.logger.info(f"📋 BLOB column {blob_col} mapped to MySQL column {mysql_col}")
                                break
                    
                    if mapped_blob_columns:
                        self.logger.info(f"🔄 Processing {len(mapped_blob_columns)} mapped BLOB columns: {mapped_blob_columns}")
                        
                        # Process BLOB columns - extract files and replace with filenames
                        transformed_data = self.blob_manager.process_blob_columns(
                            transformed_data, table_name, mapped_blob_columns
                        )
                        
                        self.logger.info(f"✅ BLOB processing complete for {table_name}")
                        
                        # Log extraction summary
                        if self.blob_manager.extracted_files:
                            recent_files = [f for f in self.blob_manager.extracted_files 
                                          if f['table_name'] == table_name]
                            if recent_files:
                                total_size = sum(f['file_size'] for f in recent_files)
                                self.logger.info(f"📊 Extracted {len(recent_files)} files from {table_name} "
                                               f"(Total size: {total_size / 1024 / 1024:.2f} MB)")
                    else:
                        self.logger.info(f"❌ No BLOB columns from {table_name} are mapped to MySQL columns")
                else:
                    self.logger.info(f"❌ No BLOB columns detected in {table_name}")
            
            # Handle additional MySQL column transformations
            additional_transformations = migration_config.get('mysql_column_transformations', {})
            table_additional_transformations = additional_transformations.get(table_name, {})
            
            # CRITICAL DEBUG: Show state before additional transformations
            self.logger.info(f"🔍 BEFORE additional transformations - Data shape: {transformed_data.shape}")
            self.logger.info(f"🔍 BEFORE additional transformations - Columns: {list(transformed_data.columns)}")
            if not transformed_data.empty:
                self.logger.info(f"🔍 BEFORE additional transformations - Sample data: {transformed_data.head(2).to_dict()}")
            else:
                self.logger.error(f"❌ CRITICAL: transformed_data is EMPTY before additional transformations!")
            
            if table_additional_transformations:
                self.logger.info(f"🔧 Processing additional MySQL column transformations: {list(table_additional_transformations.keys())}")
                
                for mysql_col_name, transformation_config in table_additional_transformations.items():
                    try:
                        transformation_type = transformation_config.get('type')
                        mysql_type = transformation_config.get('mysql_type', '')
                        
                        self.logger.info(f"🔄 Processing additional column: {mysql_col_name} (type: {transformation_type})")
                        
                        if transformation_type == 'default_value':
                            # Set default value for all rows
                            default_value = transformation_config.get('value', '')
                            row_count = len(transformed_data)
                            
                            # Convert value to appropriate type based on MySQL column type
                            if any(t in mysql_type.lower() for t in ['int', 'decimal', 'float', 'double', 'numeric']):
                                try:
                                    default_value = float(default_value) if '.' in str(default_value) else int(default_value)
                                except (ValueError, TypeError):
                                    default_value = 0
                                    self.logger.warning(f"⚠️ Invalid numeric value, using 0 for {mysql_col_name}")
                            elif 'tinyint' in mysql_type.lower():
                                # Convert to 0/1 for boolean columns
                                default_value = 1 if str(default_value).lower() in ['true', '1', 'yes', 'y'] else 0
                            
                            transformed_data[mysql_col_name] = [default_value] * row_count
                            self.logger.info(f"✅ Added {mysql_col_name} with default value '{default_value}' for {row_count} rows")
                        
                        elif transformation_type == 'foreign_key_lookup':
                            # Perform foreign key lookup to populate column
                            reference_table = transformation_config.get('reference_table')
                            search_column = transformation_config.get('search_column')
                            id_column = transformation_config.get('id_column', 'id')
                            
                            self.logger.info(f"🔍 FK LOOKUP DEBUG for {mysql_col_name}:")
                            self.logger.info(f"   📋 Reference table: {reference_table}")
                            self.logger.info(f"   🔍 Search column: {search_column}")
                            self.logger.info(f"   🆔 ID column: {id_column}")
                            self.logger.info(f"   📊 Current transformed_data has {len(transformed_data)} rows")
                            
                            if reference_table and search_column:
                                # For additional MySQL columns, we need to determine what values to search for
                                # Check if there's a corresponding Oracle column we can use
                                row_count = len(transformed_data)
                                
                                # Try to find a matching column in the transformed data to use for search
                                search_values = None
                                if search_column in transformed_data.columns:
                                    # Use the existing column as search values
                                    search_values = transformed_data[search_column]
                                    self.logger.info(f"🔍 Using existing column '{search_column}' for FK search")
                                    self.logger.info(f"🔍 Sample search values: {list(search_values.head(3))}")
                                else:
                                    # Check if search_column matches any mapped column (case-insensitive)
                                    for oracle_col, mysql_col in column_mappings.items():
                                        if mysql_col.lower() == search_column.lower() and mysql_col in transformed_data.columns:
                                            search_values = transformed_data[mysql_col]
                                            self.logger.info(f"🔍 Found matching column '{mysql_col}' for FK search")
                                            self.logger.info(f"🔍 Sample search values: {list(search_values.head(3))}")
                                            break
                                
                                if search_values is not None:
                                    # Create FK config for the lookup
                                    fk_config = {
                                        'reference_table': reference_table,
                                        'search_column': search_column,
                                        'id_column': id_column,
                                        'enabled': True,
                                        'default_id': 1  # Fallback ID when FK lookup fails
                                    }
                                    
                                    self.logger.info(f"🔗 Performing FK lookup with real search values...")
                                    
                                    # Perform the lookup
                                    result_series = self.perform_foreign_key_lookup(
                                        pd.Series(search_values), mysql_col_name, fk_config, migration_config, target_config
                                    )
                                    
                                    self.logger.info(f"🔍 FK lookup result sample: {list(result_series.head(3))}")
                                    self.logger.info(f"🔍 FK lookup result nulls: {result_series.isna().sum()}")
                                    
                                    transformed_data[mysql_col_name] = result_series
                                    self.logger.info(f"✅ Added {mysql_col_name} with FK lookup from {reference_table}.{search_column}")
                                else:
                                    # No search values available - use default ID
                                    self.logger.warning(f"⚠️ No search values found for FK lookup on {mysql_col_name}")
                                    self.logger.warning(f"⚠️ Available columns: {list(transformed_data.columns)}")
                                    transformed_data[mysql_col_name] = [1] * row_count
                                    self.logger.info(f"📝 Using default ID (1) for {mysql_col_name}")
                            else:
                                # Fallback to default ID value
                                row_count = len(transformed_data)
                                transformed_data[mysql_col_name] = [1] * row_count
                                self.logger.warning(f"⚠️ Incomplete FK config for {mysql_col_name}, using default ID: 1")
                        
                        elif transformation_type == 'boolean_conversion':
                            # Convert Y/N or Yes/No to 0/1
                            conversion_type = transformation_config.get('conversion_type', 'Y/N to 0/1')
                            row_count = len(transformed_data)
                            
                            # Since this is an additional column without source data, 
                            # we'll set default values based on the conversion type
                            if 'Y/N' in conversion_type:
                                # Default to 'N' (0)
                                transformed_data[mysql_col_name] = [0] * row_count
                                self.logger.info(f"✅ Added {mysql_col_name} with default Y/N→0/1 conversion (default: 0)")
                            elif 'Yes/No' in conversion_type:
                                # Default to 'No' (0)
                                transformed_data[mysql_col_name] = [0] * row_count
                                self.logger.info(f"✅ Added {mysql_col_name} with default Yes/No→0/1 conversion (default: 0)")
                        
                        else:
                            self.logger.warning(f"⚠️ Unknown transformation type '{transformation_type}' for {mysql_col_name}")
                    
                    except Exception as e:
                        self.logger.error(f"❌ Error processing additional column {mysql_col_name}: {str(e)}")
                        import traceback
                        self.logger.error(f"🔍 Traceback: {traceback.format_exc()}")
                        # Add column with safe default value
                        row_count = len(transformed_data)
                        transformed_data[mysql_col_name] = [0 if 'int' in mysql_type.lower() else ''] * row_count
            
            # CRITICAL DEBUG: Show final state after all transformations
            self.logger.info(f"🔍 AFTER all transformations - Data shape: {transformed_data.shape}")
            self.logger.info(f"🔍 AFTER all transformations - Columns: {list(transformed_data.columns)}")
            if not transformed_data.empty:
                self.logger.info(f"🔍 AFTER all transformations - Sample data: {transformed_data.head(2).to_dict()}")
                self.logger.info(f"🔍 AFTER all transformations - Data types: {transformed_data.dtypes.to_dict()}")
                # Check for any NaN values that might cause INSERT failures
                for col in transformed_data.columns:
                    null_count = transformed_data[col].isna().sum()
                    if null_count > 0:
                        self.logger.warning(f"⚠️ Column '{col}' has {null_count} NULL values")
            else:
                self.logger.error(f"❌ CRITICAL: transformed_data is EMPTY after all transformations!")
                return pd.DataFrame()  # Return empty DataFrame to prevent further processing
            
            self.logger.info(f"🎯 Transformation complete: {data.shape} → {transformed_data.shape}")
            if auto_increment_columns:
                self.logger.info(f"🔧 Excluded auto-increment columns: {auto_increment_columns}")
            return transformed_data
            
        except Exception as e:
            self.logger.error(f"Data transformation failed: {str(e)}")
            import traceback
            self.logger.error(f"Full traceback: {traceback.format_exc()}")
            raise
    
    def apply_column_transformations(self, data: pd.Series, column_name: str,
                                   table_name: str, migration_config: Dict[str, Any],
                                   target_column_info: Optional[Dict[str, Any]] = None,
                                   target_config: Optional[Dict[str, Any]] = None) -> pd.Series:
        """Apply specific transformations to column data"""
        try:
            # FORCED DEBUG - This should always show up
            print(f"🚨 FORCED DEBUG: apply_column_transformations called for {column_name}")
            self.logger.info(f"🚨 FORCED DEBUG: apply_column_transformations called for {column_name}")
            
            # Debug logging
            self.logger.info(f"🔄 Applying transformations to {column_name}")
            self.logger.info(f"   📊 Data sample: {list(data.dropna().head(5))}")
            self.logger.info(f"   🎯 Target info: {target_column_info}")

            # --- NEW: Password hashing --------------------------------------------------
            hash_passwords = migration_config.get('hash_passwords', False)
            password_columns_cfg = migration_config.get('password_columns', ['password'])
            password_columns_cfg = [c.lower().strip() for c in password_columns_cfg]

            if hash_passwords and column_name.lower() in password_columns_cfg:
                self.logger.info(f"🔐 Hashing values in password column '{column_name}'")
                def _hash_if_needed(val):
                    if pd.isna(val):
                        return val
                    val_str = str(val)
                    # Avoid double hashing if already hashed
                    if val_str.startswith('pbkdf2_sha256$'):
                        return val_str
                    return generate_django_password_hash(val_str)
                data = data.map(_hash_if_needed)

            # ---------------------------------------------------------------------------
            
            # Check for foreign key lookups first
            fk_lookups = migration_config.get('foreign_key_lookups', {})
            table_fk_lookups = fk_lookups.get(table_name, {})
            column_fk_config = table_fk_lookups.get(column_name)
            
            # DETAILED FK DEBUG
            print(f"🔍 FK DEBUG: table_name='{table_name}', column_name='{column_name}'")
            print(f"🔍 FK DEBUG: fk_lookups keys: {list(fk_lookups.keys())}")
            print(f"🔍 FK DEBUG: table_fk_lookups: {table_fk_lookups}")
            print(f"🔍 FK DEBUG: column_fk_config: {column_fk_config}")
            
            self.logger.info(f"🔍 FK DEBUG: table_name='{table_name}', column_name='{column_name}'")
            self.logger.info(f"🔍 FK DEBUG: fk_lookups keys: {list(fk_lookups.keys())}")
            self.logger.info(f"🔍 FK DEBUG: table_fk_lookups: {table_fk_lookups}")
            self.logger.info(f"🔍 FK DEBUG: column_fk_config: {column_fk_config}")
            
            if column_fk_config and column_fk_config.get('enabled', False):
                self.logger.info(f"🔗 Performing foreign key lookup for column {column_name}")
                print(f"🔗 Performing foreign key lookup for column {column_name}")
                data = self.perform_foreign_key_lookup(data, column_name, column_fk_config, migration_config, target_config)
            else:
                if not column_fk_config:
                    self.logger.info(f"❌ No FK config found for {column_name}")
                    print(f"❌ No FK config found for {column_name}")
                elif not column_fk_config.get('enabled', False):
                    self.logger.info(f"❌ FK config found but not enabled for {column_name}")
                    print(f"❌ FK config found but not enabled for {column_name}")
            
            # Get table-specific transformations
            table_config = migration_config.get(table_name, {})
            transformation = table_config.get(column_name, 'None')
            self.logger.info(f"   🛠️ Configured transformation: {transformation}")
            
            if transformation == 'Y/N → True/False':
                self.logger.info(f"✅ Applying configured Y/N → True/False transformation to {column_name}")
                data = data.map(lambda x: True if str(x).upper() == 'Y' else 
                               False if str(x).upper() == 'N' else x)
            
            # AUTOMATIC SMART DETECTION - Handle common cases without UI configuration
            elif target_column_info:
                target_type = target_column_info['type'].lower()
                self.logger.info(f"   🔍 AUTO-DETECTION: target_type='{target_type}', column='{column_name}'")
                
                # AUTO-DETECT: Y/N/Yes/No to boolean for tinyint columns
                if target_type == 'tinyint' or 'is_delete' in column_name.lower():
                    # Check if data contains Y/N or Yes/No values
                    sample_values = data.dropna().astype(str).str.upper().unique()[:10]
                    self.logger.info(f"   📋 Sample values: {list(sample_values)}")
                    
                    if any(val in ['Y', 'N', 'YES', 'NO'] for val in sample_values):
                        self.logger.info(f"🔄 AUTO-DETECTED: Converting Y/N/Yes/No → 0/1 for {column_name} (target: {target_type})")
                        original_count = len(data)
                        data = data.map(lambda x: 1 if str(x).upper() in ['Y', 'YES'] else 
                                       0 if str(x).upper() in ['N', 'NO'] else x)
                        self.logger.info(f"✅ Converted {original_count} values in {column_name}")
                    else:
                        self.logger.info(f"   ❌ No Y/N/Yes/No values detected in {column_name}")
                
                # AUTO-DETECT: String codes to ID mapping for foreign key columns  
                elif ('int' in target_type or 'bigint' in target_type) and ('id' in column_name.lower() or 'fk' in column_name.lower()):
                    # Check if data contains string values that should be IDs
                    sample_values = data.dropna().astype(str).unique()[:5]
                    has_string_codes = any(not val.isdigit() and len(val) <= 10 for val in sample_values)
                    
                    if has_string_codes:
                        self.logger.warning(f"⚠️ AUTO-DETECTED: String codes in FK column {column_name}: {list(sample_values)}")
                        self.logger.warning(f"🚨 This will cause 'Incorrect integer value' errors!")
                        self.logger.info(f"💡 SOLUTION: Use FK lookup or set default ID value")
                        
                        # Option 1: Set a default ID (safest for now)
                        self.logger.info(f"🔧 APPLYING FIX: Converting string codes to default ID (1) for {column_name}")
                        # Convert non-numeric values to 1 (or another default)
                        data = data.map(lambda x: 1 if not str(x).replace('.', '').isdigit() else x)
                        self.logger.info(f"✅ Fixed {column_name}: String codes → ID 1")
                else:
                    self.logger.info(f"   ❌ No auto-detection rules matched for {column_name}")
            else:
                self.logger.info(f"   ❌ No target_column_info provided for {column_name}")
            
            # Apply date format transformations
            date_format = migration_config.get('date_format', '%Y-%m-%d')
            if self.is_date_column(data):
                self.logger.info(f"🗓️ Applying date format transformation to {column_name}")
                data = self.convert_date_format(data, date_format)
            
            # Handle null values with default values
            data = self.handle_null_values(data, table_name, column_name, migration_config)
            
            return data
            
        except Exception as e:
            self.logger.error(f"Column transformation failed for {column_name}: {str(e)}")
            import traceback
            self.logger.error(f"Traceback: {traceback.format_exc()}")
            return data  # Return original data if transformation fails
    
    def is_date_column(self, data: pd.Series) -> bool:
        """Check if column contains date data"""
        try:
            # Try to parse first few non-null values as dates
            non_null_data = data.dropna().head(10)
            if len(non_null_data) == 0:
                return False
            
            # Count how many values look like dates vs numbers
            date_like_count = 0
            numeric_count = 0
            
            for value in non_null_data:
                str_value = str(value).strip()
                
                # Skip purely numeric values (integers, floats)
                try:
                    float(str_value)
                    numeric_count += 1
                    continue  # Don't treat pure numbers as dates
                except ValueError:
                    pass
                
                # Try to parse as date only if it's not purely numeric
                try:
                    parsed_date = pd.to_datetime(str_value)
                    # Additional check: make sure it's not a Unix timestamp conversion
                    if len(str_value) > 4 and not str_value.isdigit():
                        date_like_count += 1
                except:
                    continue
            
            # Only consider it a date column if more values are date-like than numeric
            # and we have at least some date-like values
            is_date = date_like_count > 0 and date_like_count >= numeric_count
            
            if is_date:
                self.logger.info(f"🗓️ Detected date column: {date_like_count} date-like, {numeric_count} numeric values")
            
            return is_date
            
        except Exception as e:
            self.logger.error(f"Error in is_date_column: {str(e)}")
            return False
    
    def convert_date_format(self, data: pd.Series, target_format: str) -> pd.Series:
        """Convert date format"""
        try:
            # Convert to datetime first
            date_data = pd.to_datetime(data, errors='coerce')
            
            # Format to target format
            formatted_data = date_data.dt.strftime(target_format)
            
            return formatted_data
            
        except Exception as e:
            self.logger.error(f"Date conversion failed: {str(e)}")
            return data
    
    def handle_null_values(self, data: pd.Series, table_name: str, column_name: str, migration_config: Dict[str, Any]) -> pd.Series:
        """Handle null values according to target database requirements"""
        try:
            # Check if user provided default values for this column
            default_values = migration_config.get('default_values', {})
            table_defaults = default_values.get(table_name, {})
            column_default = table_defaults.get(column_name)
            
            if column_default:
                # Use user-provided default value
                default_val = column_default['value']
                default_type = column_default['type']
                mysql_type = column_default['mysql_type']
                
                self.logger.info(f"📝 Using user-provided default value for {column_name}: '{default_val}' ({default_type})")
                
                # Convert default value to appropriate type
                if default_type == 'number':
                    try:
                        # Try to convert to numeric
                        if '.' in str(default_val):
                            converted_default = float(default_val)
                        else:
                            converted_default = int(default_val)
                        filled_data = data.fillna(converted_default)
                        self.logger.info(f"✅ Applied numeric default {converted_default} to {data.isna().sum()} null values")
                        return filled_data
                    except ValueError:
                        self.logger.warning(f"⚠️ Could not convert default '{default_val}' to number, using as string")
                        filled_data = data.fillna(str(default_val))
                        return filled_data
                else:  # text type
                    filled_data = data.fillna(str(default_val))
                    self.logger.info(f"✅ Applied text default '{default_val}' to {data.isna().sum()} null values")
                    return filled_data
            
            # If no user default, use existing logic
            # Special handling for boolean data (from Y/N conversion)
            if data.dtype == 'bool' or (data.dtype == 'object' and 
                                       all(isinstance(x, (bool, type(None))) for x in data.dropna())):
                # This is boolean data - preserve it and convert to int for MySQL
                self.logger.info(f"🔄 Preserving boolean data for column '{column_name}' - converting to int")
                # Convert True/False to 1/0 and handle NaN
                return data.fillna(False).astype(int)
            
            # For MySQL, convert Oracle NULLs appropriately
            # Preserve numeric types when possible
            if data.dtype in ['int64', 'int32', 'float64', 'float32']:
                # For numeric columns, only fill NaN values, preserve the numeric type
                if data.isna().any():
                    return data.fillna(0)  # Use 0 for numeric columns
                else:
                    return data  # No changes needed
            else:
                # For object columns, check if they should be numeric
                column_name_lower = str(column_name).lower()
                
                # Check if column name suggests it should be numeric
                numeric_indicators = ['id', 'sort_order', 'order', 'count', 'number', 'amount', 'quantity', 'size', 'length', 'width', 'height', 'weight']
                should_be_numeric = any(indicator in column_name_lower for indicator in numeric_indicators)
                
                # Also check if non-null values are numeric
                non_null_values = data.dropna()
                if len(non_null_values) > 0:
                    # Try to convert a sample to numeric to see if it should be numeric
                    try:
                        sample_value = non_null_values.iloc[0] if len(non_null_values) > 0 else None
                        if sample_value is not None:
                            float(str(sample_value))
                            should_be_numeric = True
                    except (ValueError, TypeError):
                        pass
                
                if should_be_numeric:
                    self.logger.info(f"🔢 Detected numeric column '{column_name}' with object dtype - filling NaN with 0")
                    return data.fillna(0)
                else:
                    # For string/object columns, replace NaN with empty string
                    return data.fillna('')
            
        except Exception as e:
            self.logger.error(f"Null value handling failed: {str(e)}")
            return data
    
    def perform_foreign_key_lookup(self, data: pd.Series, column_name: str, 
                                 fk_config: Dict[str, Any], migration_config: Dict[str, Any],
                                 target_config: Optional[Dict[str, Any]] = None) -> pd.Series:
        """Perform foreign key lookup to convert string codes to IDs"""
        try:
            ref_table = fk_config['reference_table']
            search_col = fk_config['search_column']
            id_col = fk_config['id_column']
            
            self.logger.info(f"🔗 Starting FK lookup for {column_name}: {ref_table}.{search_col} → {id_col}")
            
            # Get MySQL connection from target_config parameter
            mysql_config = target_config
            if not mysql_config:
                # Fallback to session state if target_config not provided
                if hasattr(st.session_state, 'slave_config'):
                    mysql_config = st.session_state.slave_config
                else:
                    self.logger.warning("Could not find MySQL config in target_config or session state")
                    return data
            
            # Get all lookup mappings from reference table
            lookup_query = f"SELECT {search_col}, {id_col} FROM {ref_table}"
            self.logger.info(f"🔍 Executing lookup query: {lookup_query}")
            
            # Use get_table_data to retrieve lookup mappings
            lookup_data = self.db_manager.get_table_data(mysql_config, ref_table, [search_col, id_col])
            
            if lookup_data.empty:
                self.logger.warning(f"⚠️ No lookup data found in {ref_table}")
                return data
            
            # Create lookup dictionary
            lookup_dict = dict(zip(lookup_data[search_col], lookup_data[id_col]))
            self.logger.info(f"📋 Created lookup dictionary with {len(lookup_dict)} mappings")
            self.logger.info(f"🔍 Sample mappings: {dict(list(lookup_dict.items())[:3])}")
            
            # Track successful and failed lookups
            successful_lookups = 0
            failed_lookups = 0
            failed_values = set()
            
            def lookup_value(val):
                nonlocal successful_lookups, failed_lookups, failed_values
                
                if pd.isna(val) or val == '':
                    return None  # Keep NaN values as is
                
                str_val = str(val).strip()
                
                if str_val in lookup_dict:
                    successful_lookups += 1
                    return lookup_dict[str_val]
                else:
                    failed_lookups += 1
                    failed_values.add(str_val)
                    self.logger.warning(f"❌ No FK mapping found for '{str_val}' in {ref_table}.{search_col}")
                    return None  # Return None for unmapped values
            
            # Apply the lookup
            transformed_data = data.map(lookup_value)
            
            # Log results
            self.logger.info(f"✅ FK lookup complete: {successful_lookups} successful, {failed_lookups} failed")
            if failed_values:
                self.logger.warning(f"⚠️ Failed values: {list(failed_values)[:10]}{'...' if len(failed_values) > 10 else ''}")
            
            # Handle failed lookups - provide fallback values
            if failed_lookups > 0:
                # For additional MySQL columns, always provide a fallback since they're usually required
                default_fk_id = fk_config.get('default_id', 1)  # Default to ID 1
                transformed_data = transformed_data.fillna(default_fk_id)
                self.logger.info(f"🔧 Applied default FK ID {default_fk_id} to {failed_lookups} unmapped values")
                self.logger.warning(f"⚠️ FK lookup failed for all values - using fallback ID {default_fk_id}")
                self.logger.warning(f"💡 Check CNIC data types: Source vs Reference table mismatch?")
            
            return transformed_data
            
        except Exception as e:
            self.logger.error(f"Foreign key lookup failed for {column_name}: {str(e)}")
            import traceback
            self.logger.error(f"Full traceback: {traceback.format_exc()}")
            return data  # Return original data if lookup fails
    
    def validate_migration(self, source_config: Dict[str, Any], target_config: Dict[str, Any],
                          source_table: str, target_table: str) -> Tuple[bool, str]:
        """Validate migration by comparing row counts"""
        try:
            source_count = self.db_manager.get_table_count(source_config, source_table)
            target_count = self.db_manager.get_table_count(target_config, target_table)
            
            if source_count == target_count:
                return True, f"Validation successful: {source_count} rows in both tables"
            else:
                return False, f"Validation failed: Source has {source_count} rows, target has {target_count} rows"
                
        except Exception as e:
            return False, f"Validation error: {str(e)}"
    
    def get_migration_summary(self, migration_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate migration summary"""
        total_tables = len(migration_results)
        successful_tables = sum(1 for result in migration_results if result['success'])
        failed_tables = total_tables - successful_tables
        
        total_rows_migrated = sum(result.get('rows_migrated', 0) for result in migration_results)
        
        return {
            'total_tables': total_tables,
            'successful_tables': successful_tables,
            'failed_tables': failed_tables,
            'total_rows_migrated': total_rows_migrated,
            'success_rate': (successful_tables / total_tables * 100) if total_tables > 0 else 0
        }
    
    def pause_migration(self):
        """Pause the migration process"""
        st.session_state.migration_paused = True
    
    def resume_migration(self):
        """Resume the migration process"""
        st.session_state.migration_paused = False
    
    def cancel_migration(self):
        """Cancel the migration process"""
        st.session_state.migration_status = 'cancelled'
        # Clean up any ongoing operations
        self.db_manager.close_connections()
    
    def get_blob_extraction_summary(self) -> Optional[Dict[str, Any]]:
        """Get summary of BLOB file extractions"""
        if self.blob_manager and self.blob_manager.extracted_files:
            return self.blob_manager.get_extraction_summary()
        return None
    
    def cleanup_blob_files(self):
        """Clean up empty or invalid BLOB files"""
        if self.blob_manager:
            self.blob_manager.cleanup_empty_files()
            self.logger.info("BLOB file cleanup completed") 