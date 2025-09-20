import streamlit as st
import os
import base64
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import tempfile
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import cx_Oracle
from typing import Dict, Any, Optional
import logging

class BlobTestUtils:
    """Utility class for testing BLOB functionality with dummy files"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.temp_dir = "temp_blob_files"
        
        # Create temp directory if it doesn't exist
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)
    
    def create_dummy_pdf(self, filename: str = "test_document.pdf", content: str = "This is a test PDF document") -> bytes:
        """Create a dummy PDF file with specified content"""
        try:
            # Create PDF in memory
            buffer = BytesIO()
            p = canvas.Canvas(buffer, pagesize=letter)
            width, height = letter
            
            # Add title
            p.setFont("Helvetica-Bold", 16)
            p.drawString(100, height - 100, "Test PDF Document")
            
            # Add content
            p.setFont("Helvetica", 12)
            p.drawString(100, height - 150, content)
            
            # Add timestamp
            p.setFont("Helvetica", 10)
            p.drawString(100, height - 200, f"Generated on: {st.session_state.get('current_time', 'Unknown')}")
            
            p.save()
            pdf_data = buffer.getvalue()
            buffer.close()
            
            # Save to temp file for reference
            temp_path = os.path.join(self.temp_dir, filename)
            with open(temp_path, 'wb') as f:
                f.write(pdf_data)
            
            self.logger.info(f"Created dummy PDF: {filename} ({len(pdf_data)} bytes)")
            return pdf_data
            
        except Exception as e:
            self.logger.error(f"Failed to create PDF: {str(e)}")
            return b""
    
    def create_dummy_image(self, filename: str = "test_image.png", size: tuple = (300, 200), 
                          text: str = "Test Image") -> bytes:
        """Create a dummy image file with specified text"""
        try:
            # Create image
            img = Image.new('RGB', size, color='lightblue')
            draw = ImageDraw.Draw(img)
            
            # Try to use a default font, fallback to basic if not available
            try:
                font = ImageFont.truetype("arial.ttf", 20)
            except:
                font = ImageFont.load_default()
            
            # Calculate text position (center)
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            x = (size[0] - text_width) // 2
            y = (size[1] - text_height) // 2
            
            # Draw text
            draw.text((x, y), text, fill='black', font=font)
            
            # Add border
            draw.rectangle([0, 0, size[0]-1, size[1]-1], outline='black', width=2)
            
            # Convert to bytes
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            image_data = buffer.getvalue()
            buffer.close()
            
            # Save to temp file for reference
            temp_path = os.path.join(self.temp_dir, filename)
            with open(temp_path, 'wb') as f:
                f.write(image_data)
            
            self.logger.info(f"Created dummy image: {filename} ({len(image_data)} bytes)")
            return image_data
            
        except Exception as e:
            self.logger.error(f"Failed to create image: {str(e)}")
            return b""
    
    def create_dummy_text_file(self, filename: str = "test_document.txt", content: str = "This is a test text document") -> bytes:
        """Create a dummy text file"""
        try:
            text_data = content.encode('utf-8')
            
            # Save to temp file for reference
            temp_path = os.path.join(self.temp_dir, filename)
            with open(temp_path, 'wb') as f:
                f.write(text_data)
            
            self.logger.info(f"Created dummy text file: {filename} ({len(text_data)} bytes)")
            return text_data
            
        except Exception as e:
            self.logger.error(f"Failed to create text file: {str(e)}")
            return b""
    
    def insert_blob_to_oracle(self, oracle_config: Dict[str, Any], table_name: str, 
                            column_name: str, blob_data: bytes, row_id: Optional[int] = None) -> bool:
        """Insert BLOB data into Oracle table"""
        try:
            # Create connection string
            dsn = cx_Oracle.makedsn(
                oracle_config['host'], 
                oracle_config['port'], 
                service_name=oracle_config.get('service_name', 'XE')
            )
            
            # Connect to Oracle
            connection = cx_Oracle.connect(
                oracle_config['username'],
                oracle_config['password'],
                dsn
            )
            
            cursor = connection.cursor()
            
            # Check if table exists
            cursor.execute("""
                SELECT table_name FROM user_tables 
                WHERE table_name = :table_name
            """, table_name=table_name.upper())
            
            if not cursor.fetchone():
                self.logger.error(f"Table {table_name} does not exist")
                return False
            
            # Check if column exists and is BLOB type
            cursor.execute("""
                SELECT column_name, data_type FROM user_tab_columns 
                WHERE table_name = :table_name AND column_name = :column_name
            """, table_name=table_name.upper(), column_name=column_name.upper())
            
            column_info = cursor.fetchone()
            if not column_info:
                self.logger.error(f"Column {column_name} does not exist in table {table_name}")
                return False
            
            if 'BLOB' not in column_info[1].upper():
                self.logger.warning(f"Column {column_name} is not a BLOB type (found: {column_info[1]})")
            
            # Insert BLOB data
            if row_id is not None:
                # Insert with specific ID
                cursor.execute(f"""
                    INSERT INTO {table_name} (ID, {column_name}) 
                    VALUES (:id, :blob_data)
                """, id=row_id, blob_data=blob_data)
            else:
                # Insert without ID (let Oracle auto-generate)
                cursor.execute(f"""
                    INSERT INTO {table_name} ({column_name}) 
                    VALUES (:blob_data)
                """, blob_data=blob_data)
            
            connection.commit()
            cursor.close()
            connection.close()
            
            self.logger.info(f"Successfully inserted BLOB into {table_name}.{column_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to insert BLOB: {str(e)}")
            return False
    
    def create_test_table_in_oracle(self, oracle_config: Dict[str, Any], table_name: str = "TEST_BLOBS") -> bool:
        """Create a test table for BLOB testing"""
        try:
            # Create connection string
            dsn = cx_Oracle.makedsn(
                oracle_config['host'], 
                oracle_config['port'], 
                service_name=oracle_config.get('service_name', 'XE')
            )
            
            # Connect to Oracle
            connection = cx_Oracle.connect(
                oracle_config['username'],
                oracle_config['password'],
                dsn
            )
            
            cursor = connection.cursor()
            
            # Drop table if exists
            cursor.execute(f"""
                BEGIN
                    EXECUTE IMMEDIATE 'DROP TABLE {table_name}';
                EXCEPTION
                    WHEN OTHERS THEN
                        IF SQLCODE != -942 THEN
                            RAISE;
                        END IF;
                END;
            """)
            
            # Create test table
            cursor.execute(f"""
                CREATE TABLE {table_name} (
                    ID NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    FILE_NAME VARCHAR2(255),
                    FILE_TYPE VARCHAR2(50),
                    FILE_SIZE NUMBER,
                    CREATED_DATE DATE DEFAULT SYSDATE,
                    BLOB_DATA BLOB
                )
            """)
            
            connection.commit()
            cursor.close()
            connection.close()
            
            self.logger.info(f"Successfully created test table: {table_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create test table: {str(e)}")
            return False
    
    def list_temp_files(self) -> list:
        """List all temporary files created"""
        files = []
        if os.path.exists(self.temp_dir):
            for filename in os.listdir(self.temp_dir):
                file_path = os.path.join(self.temp_dir, filename)
                if os.path.isfile(file_path):
                    file_size = os.path.getsize(file_path)
                    files.append({
                        'name': filename,
                        'size': file_size,
                        'size_mb': round(file_size / (1024 * 1024), 3)
                    })
        return files
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        if os.path.exists(self.temp_dir):
            for filename in os.listdir(self.temp_dir):
                file_path = os.path.join(self.temp_dir, filename)
                if os.path.isfile(file_path):
                    os.remove(file_path)
            self.logger.info("Cleaned up temporary files")


def show_blob_test_page():
    """Show the BLOB testing page in Streamlit"""
    st.header("🗂️ BLOB Testing Tools")
    st.markdown("---")
    
    # Initialize test utils
    if 'blob_test_utils' not in st.session_state:
        st.session_state.blob_test_utils = BlobTestUtils()
    
    test_utils = st.session_state.blob_test_utils
    
    # Oracle Configuration
    st.subheader("🔧 Oracle Database Configuration")
    
    col1, col2 = st.columns(2)
    
    with col1:
        oracle_host = st.text_input("Oracle Host", value="localhost", key="blob_test_host")
        oracle_port = st.number_input("Oracle Port", value=1521, key="blob_test_port")
        oracle_service = st.text_input("Service Name", value="XE", key="blob_test_service")
    
    with col2:
        oracle_username = st.text_input("Username", value="psp", key="blob_test_username")
        oracle_password = st.text_input("Password", value="psp", type="password", key="blob_test_password")
    
    oracle_config = {
        'host': oracle_host,
        'port': oracle_port,
        'service_name': oracle_service,
        'username': oracle_username,
        'password': oracle_password
    }
    
    # Test Oracle Connection
    if st.button("🔗 Test Oracle Connection"):
        try:
            dsn = cx_Oracle.makedsn(oracle_host, oracle_port, service_name=oracle_service)
            connection = cx_Oracle.connect(oracle_username, oracle_password, dsn)
            connection.close()
            st.success("✅ Oracle connection successful!")
        except Exception as e:
            st.error(f"❌ Oracle connection failed: {str(e)}")
    
    st.markdown("---")
    
    # Create Test Table
    st.subheader("📋 Create Test Table")
    
    test_table_name = st.text_input("Test Table Name", value="TEST_BLOBS", key="blob_test_table")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🗃️ Create Test Table"):
            if test_utils.create_test_table_in_oracle(oracle_config, test_table_name):
                st.success(f"✅ Created test table: {test_table_name}")
            else:
                st.error(f"❌ Failed to create test table: {test_table_name}")
    
    with col2:
        if st.button("🗑️ Drop Test Table"):
            try:
                dsn = cx_Oracle.makedsn(oracle_host, oracle_port, service_name=oracle_service)
                connection = cx_Oracle.connect(oracle_username, oracle_password, dsn)
                cursor = connection.cursor()
                cursor.execute(f"DROP TABLE {test_table_name}")
                connection.commit()
                cursor.close()
                connection.close()
                st.success(f"✅ Dropped test table: {test_table_name}")
            except Exception as e:
                st.error(f"❌ Failed to drop table: {str(e)}")
    
    st.markdown("---")
    
    # Create Dummy Files
    st.subheader("📄 Create Dummy Files")
    
    tab1, tab2, tab3 = st.tabs(["📄 PDF", "🖼️ Image", "📝 Text"])
    
    with tab1:
        st.write("Create a dummy PDF file")
        
        pdf_filename = st.text_input("PDF Filename", value="test_document.pdf", key="pdf_filename")
        pdf_content = st.text_area("PDF Content", value="This is a test PDF document for BLOB testing", key="pdf_content")
        
        if st.button("📄 Create PDF"):
            pdf_data = test_utils.create_dummy_pdf(pdf_filename, pdf_content)
            if pdf_data:
                st.success(f"✅ Created PDF: {pdf_filename} ({len(pdf_data)} bytes)")
                
                # Show PDF preview
                st.download_button(
                    label="📥 Download PDF",
                    data=pdf_data,
                    file_name=pdf_filename,
                    mime="application/pdf"
                )
            else:
                st.error("❌ Failed to create PDF")
    
    with tab2:
        st.write("Create a dummy image file")
        
        image_filename = st.text_input("Image Filename", value="test_image.png", key="image_filename")
        image_text = st.text_input("Image Text", value="Test Image", key="image_text")
        
        col1, col2 = st.columns(2)
        with col1:
            image_width = st.number_input("Width", value=300, key="image_width")
        with col2:
            image_height = st.number_input("Height", value=200, key="image_height")
        
        if st.button("🖼️ Create Image"):
            image_data = test_utils.create_dummy_image(image_filename, (image_width, image_height), image_text)
            if image_data:
                st.success(f"✅ Created image: {image_filename} ({len(image_data)} bytes)")
                
                # Show image preview
                st.image(image_data, caption=image_filename, use_column_width=True)
                
                # Download button
                st.download_button(
                    label="📥 Download Image",
                    data=image_data,
                    file_name=image_filename,
                    mime="image/png"
                )
            else:
                st.error("❌ Failed to create image")
    
    with tab3:
        st.write("Create a dummy text file")
        
        text_filename = st.text_input("Text Filename", value="test_document.txt", key="text_filename")
        text_content = st.text_area("Text Content", value="This is a test text document for BLOB testing", key="text_content")
        
        if st.button("📝 Create Text File"):
            text_data = test_utils.create_dummy_text_file(text_filename, text_content)
            if text_data:
                st.success(f"✅ Created text file: {text_filename} ({len(text_data)} bytes)")
                
                # Show text preview
                st.text_area("File Content Preview", text_data.decode('utf-8'), height=100)
                
                # Download button
                st.download_button(
                    label="📥 Download Text File",
                    data=text_data,
                    file_name=text_filename,
                    mime="text/plain"
                )
            else:
                st.error("❌ Failed to create text file")
    
    st.markdown("---")
    
    # Insert BLOB into Oracle
    st.subheader("💾 Insert BLOB into Oracle")
    
    # Get list of temp files
    temp_files = test_utils.list_temp_files()
    
    if temp_files:
        st.write("Available files to insert:")
        
        for file_info in temp_files:
            col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
            
            with col1:
                st.write(f"📄 {file_info['name']}")
            
            with col2:
                st.write(f"{file_info['size_mb']} MB")
            
            with col3:
                if st.button(f"💾 Insert", key=f"insert_{file_info['name']}"):
                    # Read file data
                    file_path = os.path.join(test_utils.temp_dir, file_info['name'])
                    with open(file_path, 'rb') as f:
                        file_data = f.read()
                    
                    # Insert into Oracle
                    if test_utils.insert_blob_to_oracle(oracle_config, test_table_name, "BLOB_DATA", file_data):
                        st.success("✅ Inserted successfully!")
                    else:
                        st.error("❌ Insert failed!")
            
            with col4:
                if st.button(f"🗑️ Delete", key=f"delete_{file_info['name']}"):
                    file_path = os.path.join(test_utils.temp_dir, file_info['name'])
                    if os.path.exists(file_path):
                        os.remove(file_path)
                        st.success("✅ Deleted!")
                        st.rerun()
    else:
        st.info("No files available. Create some dummy files first.")
    
    st.markdown("---")
    
    # Cleanup
    st.subheader("🧹 Cleanup")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🗑️ Clean Up Temp Files"):
            test_utils.cleanup_temp_files()
            st.success("✅ Cleaned up temporary files!")
            st.rerun()
    
    with col2:
        if st.button("🔄 Refresh"):
            st.rerun()
    
    # Show current temp files
    current_files = test_utils.list_temp_files()
    if current_files:
        st.write("**Current temporary files:**")
        for file_info in current_files:
            st.write(f"• {file_info['name']} ({file_info['size_mb']} MB)")
    else:
        st.write("**No temporary files**") 