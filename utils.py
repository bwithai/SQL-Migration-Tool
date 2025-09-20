import json
import os
from typing import Dict, List, Any, Optional
import pandas as pd
from datetime import datetime
import logging
import hashlib
import base64
import secrets

class DataTypeConverter:
    """Handles data type conversions between Oracle and MySQL"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def oracle_to_mysql_type_mapping(self, extract_blob_files: bool = False) -> Dict[str, str]:
        """Get Oracle to MySQL data type mapping"""
        mapping = {
            'NUMBER': 'DECIMAL',
            'INTEGER': 'INT',
            'VARCHAR2': 'VARCHAR',
            'CHAR': 'CHAR',
            'DATE': 'DATETIME',
            'TIMESTAMP': 'TIMESTAMP',
            'CLOB': 'LONGTEXT',
            'RAW': 'VARBINARY',
            'LONG RAW': 'LONGBLOB'
        }
        
        # If BLOB extraction is enabled, map BLOB to VARCHAR for file paths
        if extract_blob_files:
            mapping['BLOB'] = 'VARCHAR(500)'  # Store file paths instead of binary data
            mapping['CLOB'] = 'VARCHAR(500)'  # Store file paths for CLOB files too
        else:
            mapping['BLOB'] = 'LONGBLOB'
            mapping['CLOB'] = 'LONGTEXT'
        
        return mapping
    
    def convert_oracle_to_mysql_type(self, oracle_type: str, length: Optional[int] = None) -> str:
        """Convert Oracle data type to MySQL equivalent"""
        mapping = self.oracle_to_mysql_type_mapping()
        
        # Extract base type
        base_type = oracle_type.split('(')[0].upper()
        
        # Get MySQL equivalent
        mysql_type = mapping.get(base_type, 'TEXT')
        
        # Add length if applicable
        if length and mysql_type in ['VARCHAR', 'CHAR', 'DECIMAL']:
            mysql_type += f'({length})'
        
        return mysql_type
    
    def convert_value(self, value: Any, source_type: str, target_type: str) -> Any:
        """Convert value from source type to target type"""
        try:
            if value is None:
                return None
            
            # Handle Y/N to boolean conversion
            if source_type.upper() == 'CHAR' and target_type.upper() == 'BOOLEAN':
                return str(value).upper() == 'Y'
            
            # Handle date conversions
            if 'DATE' in source_type.upper() and 'DATE' in target_type.upper():
                if isinstance(value, str):
                    return pd.to_datetime(value).strftime('%Y-%m-%d %H:%M:%S')
                return value
            
            # Handle number conversions
            if 'NUMBER' in source_type.upper() and 'INT' in target_type.upper():
                return int(float(value))
            
            return value
            
        except Exception as e:
            self.logger.warning(f"Value conversion failed: {value} ({source_type} → {target_type}): {str(e)}")
            return value

class ConfigManager:
    """Manages application configuration and settings"""
    
    def __init__(self, config_file: str = 'migration_config.json'):
        self.config_file = config_file
        self.logger = logging.getLogger(__name__)
    
    def save_config(self, config: Dict[str, Any]) -> bool:
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2, default=str)
            return True
        except Exception as e:
            self.logger.error(f"Failed to save config: {str(e)}")
            return False
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            self.logger.error(f"Failed to load config: {str(e)}")
            return {}
    
    def get_default_config(self) -> Dict[str, Any]:
        """Get default configuration settings"""
        return {
            'oracle': {
                'host': 'localhost',
                'port': 1521,
                'service_name': 'XE',
                'username': 'psp',
                'password': 'psp'
            },
            'mysql': {
                'host': 'localhost',
                'port': 3306,
                'database': 'db_psp',
                'username': 'root',
                'password': ''
            },
            'migration': {
                'batch_size': 1000,
                'enable_logging': True,
                'truncate_target': False,
                'date_format': '%Y-%m-%d',
                'error_strategy': 'Ask User',
                'max_errors': 10,
                'parallel_tables': False,
                'connection_pool_size': 5
            }
        }

class MigrationLogger:
    """Custom logger for migration operations"""
    
    def __init__(self, log_file: str = 'migration.log'):
        self.log_file = log_file
        self.setup_logger()
    
    def setup_logger(self):
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.log_file),
                logging.StreamHandler()
            ]
        )
    
    def log_migration_start(self, source_table: str, target_table: str):
        """Log migration start"""
        logging.info(f"Starting migration: {source_table} → {target_table}")
    
    def log_migration_progress(self, source_table: str, current: int, total: int):
        """Log migration progress"""
        percentage = (current / total) * 100 if total > 0 else 0
        logging.info(f"Migration progress for {source_table}: {current}/{total} ({percentage:.1f}%)")
    
    def log_migration_complete(self, source_table: str, rows_migrated: int, duration: float):
        """Log migration completion"""
        logging.info(f"Migration completed: {source_table} - {rows_migrated} rows in {duration:.2f}s")
    
    def log_migration_error(self, source_table: str, error: str):
        """Log migration error"""
        logging.error(f"Migration error in {source_table}: {error}")

class ValidationHelper:
    """Helper class for data validation"""
    
    @staticmethod
    def validate_connection_config(config: Dict[str, Any], db_type: str) -> List[str]:
        """Validate database connection configuration"""
        errors = []
        
        if db_type == 'oracle':
            required_fields = ['host', 'port', 'service_name', 'username', 'password']
        elif db_type == 'mysql':
            required_fields = ['host', 'port', 'database', 'username']
        else:
            return ['Invalid database type']
        
        for field in required_fields:
            if field not in config or not config[field]:
                errors.append(f"Missing required field: {field}")
        
        return errors
    
    @staticmethod
    def validate_table_mapping(oracle_tables: List[str], mysql_tables: List[str], 
                             mappings: Dict[str, str]) -> List[str]:
        """Validate table mappings"""
        errors = []
        
        for oracle_table, mysql_table in mappings.items():
            if oracle_table not in oracle_tables:
                errors.append(f"Oracle table not found: {oracle_table}")
            if mysql_table not in mysql_tables:
                errors.append(f"MySQL table not found: {mysql_table}")
        
        return errors
    
    @staticmethod
    def validate_column_mapping(source_columns: List[str], target_columns: List[str], 
                              mappings: Dict[str, str]) -> List[str]:
        """Validate column mappings"""
        errors = []
        
        for source_col, target_col in mappings.items():
            if source_col not in source_columns:
                errors.append(f"Source column not found: {source_col}")
            if target_col not in target_columns:
                errors.append(f"Target column not found: {target_col}")
        
        return errors

class PerformanceMonitor:
    """Monitor migration performance"""
    
    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.rows_processed = 0
        self.errors_count = 0
    
    def start_monitoring(self):
        """Start performance monitoring"""
        self.start_time = datetime.now()
        self.rows_processed = 0
        self.errors_count = 0
    
    def update_progress(self, rows: int, errors: int = 0):
        """Update progress counters"""
        self.rows_processed += rows
        self.errors_count += errors
    
    def end_monitoring(self):
        """End performance monitoring"""
        self.end_time = datetime.now()
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        if not self.start_time or not self.end_time:
            return {}
        
        duration = (self.end_time - self.start_time).total_seconds()
        rows_per_second = self.rows_processed / duration if duration > 0 else 0
        
        return {
            'duration_seconds': duration,
            'rows_processed': self.rows_processed,
            'errors_count': self.errors_count,
            'rows_per_second': rows_per_second,
            'success_rate': ((self.rows_processed - self.errors_count) / self.rows_processed * 100) 
                           if self.rows_processed > 0 else 0
        }

class ErrorHandler:
    """Handle and categorize migration errors"""
    
    ERROR_CATEGORIES = {
        'CONNECTION': 'Database connection error',
        'SYNTAX': 'SQL syntax error',
        'DATA_TYPE': 'Data type conversion error',
        'CONSTRAINT': 'Database constraint violation',
        'PERMISSION': 'Database permission error',
        'UNKNOWN': 'Unknown error'
    }
    
    @classmethod
    def categorize_error(cls, error_message: str) -> str:
        """Categorize error based on message content"""
        error_msg = error_message.lower()
        
        if any(keyword in error_msg for keyword in ['connection', 'connect', 'timeout']):
            return cls.ERROR_CATEGORIES['CONNECTION']
        elif any(keyword in error_msg for keyword in ['syntax', 'invalid', 'unexpected']):
            return cls.ERROR_CATEGORIES['SYNTAX']
        elif any(keyword in error_msg for keyword in ['data type', 'convert', 'cast']):
            return cls.ERROR_CATEGORIES['DATA_TYPE']
        elif any(keyword in error_msg for keyword in ['constraint', 'foreign key', 'unique']):
            return cls.ERROR_CATEGORIES['CONSTRAINT']
        elif any(keyword in error_msg for keyword in ['permission', 'access', 'denied']):
            return cls.ERROR_CATEGORIES['PERMISSION']
        else:
            return cls.ERROR_CATEGORIES['UNKNOWN']
    
    @classmethod
    def get_error_solutions(cls, error_category: str) -> List[str]:
        """Get suggested solutions for error category"""
        solutions = {
            'CONNECTION': [
                'Check database host and port',
                'Verify database is running',
                'Check network connectivity',
                'Verify credentials'
            ],
            'SYNTAX': [
                'Check SQL syntax',
                'Verify table and column names',
                'Check data type compatibility'
            ],
            'DATA_TYPE': [
                'Review data type mappings',
                'Check for NULL values',
                'Verify data format'
            ],
            'CONSTRAINT': [
                'Check foreign key references',
                'Verify unique constraints',
                'Review data integrity'
            ],
            'PERMISSION': [
                'Check database user permissions',
                'Verify table access rights',
                'Contact database administrator'
            ],
            'UNKNOWN': [
                'Check application logs',
                'Contact support',
                'Review error details'
            ]
        }
        
        return solutions.get(error_category, solutions['UNKNOWN'])


class BlobFileManager:
    """Manages BLOB file extraction and storage during migration"""
    
    def __init__(self, output_folder: str = "migrated_files"):
        self.output_folder = output_folder
        self.logger = logging.getLogger(__name__)
        self.file_counter = 0
        self.extracted_files = []
        
        # Create output folder if it doesn't exist
        if not os.path.exists(self.output_folder):
            os.makedirs(self.output_folder)
            self.logger.info(f"Created BLOB output folder: {self.output_folder}")
    
    def detect_blob_columns(self, columns: List[Dict[str, Any]]) -> List[str]:
        """Detect BLOB/CLOB columns in table schema"""
        blob_columns = []
        blob_types = ['BLOB', 'CLOB', 'LONG RAW', 'BFILE']
        
        for col in columns:
            col_type = col['type'].upper()
            if any(blob_type in col_type for blob_type in blob_types):
                blob_columns.append(col['name'])
                self.logger.info(f"Detected BLOB column: {col['name']} ({col_type})")
        
        return blob_columns
    
    def generate_filename(self, table_name: str, column_name: str, row_id: Any = None, 
                         file_extension: Optional[str] = None) -> str:
        """Generate filename for extracted BLOB data"""
        self.file_counter += 1
        
        # Create safe filename
        safe_table = "".join(c for c in table_name if c.isalnum() or c in ('_', '-'))
        safe_column = "".join(c for c in column_name if c.isalnum() or c in ('_', '-'))
        
        # Generate base filename
        if row_id is not None:
            filename = f"{safe_table}_{safe_column}_{row_id}_{self.file_counter}"
        else:
            filename = f"{safe_table}_{safe_column}_{self.file_counter}"
        
        # Add extension if provided
        if file_extension:
            if not file_extension.startswith('.'):
                file_extension = '.' + file_extension
            filename += file_extension
        else:
            # Try to detect file type from BLOB data if available
            filename += '.bin'  # Default extension
        
        return filename
    
    def detect_file_type(self, blob_data: bytes) -> str:
        """Detect file type from BLOB data headers"""
        if not blob_data or len(blob_data) < 4:
            return '.bin'
        
        # Common file signatures
        signatures = {
            b'\xFF\xD8\xFF': '.jpg',
            b'\x89\x50\x4E\x47': '.png',
            b'\x47\x49\x46\x38': '.gif',
            b'\x25\x50\x44\x46': '.pdf',
            b'\x50\x4B\x03\x04': '.zip',
            b'\x50\x4B\x05\x06': '.zip',
            b'\x50\x4B\x07\x08': '.zip',
            b'\xD0\xCF\x11\xE0': '.doc',
            b'\x42\x4D': '.bmp',
            b'\x52\x49\x46\x46': '.wav',
            b'\x49\x44\x33': '.mp3',
            b'\xFF\xFB': '.mp3'
        }
        
        for signature, extension in signatures.items():
            if blob_data.startswith(signature):
                return extension
        
        # Check for text-based formats
        try:
            text_sample = blob_data[:100].decode('utf-8', errors='ignore')
            if text_sample.strip().startswith('<?xml'):
                return '.xml'
            elif text_sample.strip().startswith('{') or text_sample.strip().startswith('['):
                return '.json'
            elif any(tag in text_sample.lower() for tag in ['<html', '<xml', '<!doctype']):
                return '.html'
        except:
            pass
        
        return '.bin'
    
    def extract_blob_to_file(self, blob_data: Any, table_name: str, column_name: str, 
                           row_id: Any = None, custom_filename: Optional[str] = None) -> Optional[str]:
        """Extract BLOB data to physical file and return filename"""
        try:
            # Check for None, empty, or non-BLOB data
            if blob_data is None:
                self.logger.info(f"BLOB data is None for {table_name}.{column_name} - skipping file creation")
                return None
            
            # Handle different BLOB data types
            binary_data = None
            
            if hasattr(blob_data, 'read'):
                # cx_Oracle LOB object
                try:
                    binary_data = blob_data.read()
                except Exception as e:
                    self.logger.warning(f"Failed to read LOB object: {str(e)}")
                    return None
            elif isinstance(blob_data, (bytes, bytearray)):
                binary_data = bytes(blob_data)
            elif isinstance(blob_data, str):
                # Check if this is actually a BLOB string or just a regular string
                if len(blob_data) < 100 and not any(char in blob_data for char in ['\x00', '\xff', '\x89']):
                    # This looks like a regular string, not BLOB data
                    self.logger.info(f"String data detected for {table_name}.{column_name} - skipping file creation")
                    return None
                # Sometimes CLOBs come as strings
                binary_data = blob_data.encode('utf-8')
            else:
                # Check if this is a pandas NaN or other non-BLOB value
                if pd.isna(blob_data) or blob_data == '' or blob_data == b'':
                    self.logger.info(f"Empty/NaN BLOB data for {table_name}.{column_name} - skipping file creation")
                    return None
                self.logger.warning(f"Unknown BLOB data type: {type(blob_data)} for {table_name}.{column_name}")
                return None
            
            # Check if we have valid binary data
            if not binary_data or len(binary_data) == 0:
                self.logger.info(f"Empty binary data for {table_name}.{column_name} - skipping file creation")
                return None
            
            # Additional check: if data is too small, it might not be a real file
            if len(binary_data) < 10:
                self.logger.info(f"Very small binary data ({len(binary_data)} bytes) for {table_name}.{column_name} - skipping file creation")
                return None
            
            # Generate filename
            if custom_filename:
                filename = custom_filename
            else:
                file_extension = self.detect_file_type(binary_data)
                filename = self.generate_filename(table_name, column_name, row_id, file_extension)
            
            # Full file path
            file_path = os.path.join(self.output_folder, filename)
            
            # Ensure unique filename
            counter = 1
            base_name, ext = os.path.splitext(filename)
            while os.path.exists(file_path):
                filename = f"{base_name}_{counter}{ext}"
                file_path = os.path.join(self.output_folder, filename)
                counter += 1
            
            # Write file
            with open(file_path, 'wb') as f:
                f.write(binary_data)
            
            self.extracted_files.append({
                'filename': filename,
                'file_path': file_path,
                'table_name': table_name,
                'column_name': column_name,
                'row_id': row_id,
                'file_size': len(binary_data),
                'extracted_at': datetime.now()
            })
            
            self.logger.info(f"Extracted BLOB to file: {filename} ({len(binary_data)} bytes)")
            return filename
            
        except Exception as e:
            self.logger.error(f"Failed to extract BLOB data: {str(e)}")
            return None
    
    def process_blob_columns(self, data: pd.DataFrame, table_name: str, 
                           blob_columns: List[str]) -> pd.DataFrame:
        """Process BLOB columns in DataFrame - extract files and replace with filenames"""
        if not blob_columns:
            return data
        
        processed_data = data.copy()
        
        for blob_column in blob_columns:
            if blob_column not in processed_data.columns:
                continue
            
            self.logger.info(f"Processing BLOB column: {table_name}.{blob_column}")
            filenames = []
            
            for idx, blob_data in enumerate(processed_data[blob_column]):
                try:
                    # Use row index as row_id for filename generation
                    row_id = processed_data.index[idx] if hasattr(processed_data, 'index') else idx
                    filename = self.extract_blob_to_file(blob_data, table_name, blob_column, row_id)
                    filenames.append(filename)
                except Exception as e:
                    self.logger.error(f"Error processing BLOB in row {idx}: {str(e)}")
                    filenames.append(None)
            
            # Replace BLOB column with filenames
            processed_data[blob_column] = filenames
            self.logger.info(f"Replaced {len(filenames)} BLOB values with filenames in {blob_column}")
        
        return processed_data
    
    def get_extraction_summary(self) -> Dict[str, Any]:
        """Get summary of extracted files"""
        total_files = len(self.extracted_files)
        total_size = sum(f['file_size'] for f in self.extracted_files)
        
        # Group by table
        tables = {}
        for file_info in self.extracted_files:
            table = file_info['table_name']
            if table not in tables:
                tables[table] = {'count': 0, 'size': 0, 'columns': set()}
            tables[table]['count'] += 1
            tables[table]['size'] += file_info['file_size']
            tables[table]['columns'].add(file_info['column_name'])
        
        return {
            'total_files': total_files,
            'total_size_bytes': total_size,
            'total_size_mb': round(total_size / (1024 * 1024), 2),
            'output_folder': self.output_folder,
            'tables': {table: {
                'count': info['count'],
                'size_mb': round(info['size'] / (1024 * 1024), 2),
                'columns': list(info['columns'])
            } for table, info in tables.items()},
            'extracted_files': self.extracted_files
        }
    
    def cleanup_empty_files(self):
        """Remove empty or invalid extracted files"""
        removed_count = 0
        for file_info in self.extracted_files[:]:  # Copy to avoid modification during iteration
            file_path = file_info['file_path']
            try:
                if os.path.exists(file_path) and os.path.getsize(file_path) == 0:
                    os.remove(file_path)
                    self.extracted_files.remove(file_info)
                    removed_count += 1
                    self.logger.info(f"Removed empty file: {file_info['filename']}")
            except Exception as e:
                self.logger.error(f"Error checking file {file_path}: {str(e)}")
        
        if removed_count > 0:
            self.logger.info(f"Cleaned up {removed_count} empty files") 

# Utility: Generate Django-compatible PBKDF2-SHA256 password hash
# -----------------------------------------------------------------
# Django default algorithm string:  "pbkdf2_sha256$<iterations>$<salt>$<hash>"
# – iterations: 260 000 since Django 3.2; we let caller override
# – salt: 12-character URL-safe random string (matches Django default length)
# – hash: Base64-encoded 32-byte derived key
# -----------------------------------------------------------------

def generate_django_password_hash(password: str, iterations: int = 260_000) -> str:
    """Return a Django-style PBKDF2-SHA256 hash for *password*.

    If *password* is None or already in Django hash format (starts with
    "pbkdf2_sha256$"), it is returned unchanged so we never double-hash
    existing data.
    """
    if password is None:
        return ""  # Nothing to hash; return empty string to keep type contract

    if password.startswith("pbkdf2_sha256$"):
        return password  # Already hashed – leave untouched

    # Use 12-character salt (Django default)
    salt = secrets.token_urlsafe(9)  # 9 bytes ≈ 12 chars when Base64-URL encoded

    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
        dklen=32,
    )
    hash_b64 = base64.b64encode(dk).decode("ascii").strip()
    return f"pbkdf2_sha256${iterations}${salt}${hash_b64}" 