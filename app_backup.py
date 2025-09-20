import streamlit as st
import pandas as pd
from datetime import datetime
import json
from typing import Dict, List, Any, Optional, Tuple
import traceback
import time
from streamlit_option_menu import option_menu

# Import custom modules
from database_manager import DatabaseManager
from migration_engine import MigrationEngine
from utils import DataTypeConverter, ConfigManager

class DatabaseMigrationApp:
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.migration_engine = MigrationEngine()
        self.config_manager = ConfigManager()
        self.data_converter = DataTypeConverter()
        
        # Initialize session state
        self.init_session_state()
    
    def init_session_state(self):
        """Initialize session state variables"""
        if 'current_step' not in st.session_state:
            st.session_state.current_step = 1
        if 'master_config' not in st.session_state:
            st.session_state.master_config = {}
        if 'slave_config' not in st.session_state:
            st.session_state.slave_config = {}
        if 'master_tables' not in st.session_state:
            st.session_state.master_tables = []
        if 'slave_tables' not in st.session_state:
            st.session_state.slave_tables = []
        if 'selected_tables' not in st.session_state:
            st.session_state.selected_tables = {}
        if 'table_mappings' not in st.session_state:
            st.session_state.table_mappings = {}
        if 'column_mappings' not in st.session_state:
            st.session_state.column_mappings = {}
        if 'migration_config' not in st.session_state:
            st.session_state.migration_config = {}
        if 'migration_progress' not in st.session_state:
            st.session_state.migration_progress = {}
        if 'migration_errors' not in st.session_state:
            st.session_state.migration_errors = []
        if 'migration_paused' not in st.session_state:
            st.session_state.migration_paused = False
    
    def run(self):
        """Main application runner"""
        st.set_page_config(
            page_title="Database Migration Tool",
            page_icon="🔄",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        st.title("🔄 Database Migration Tool")
        st.markdown("---")
        
        # Sidebar navigation
        with st.sidebar:
            st.header("Migration Steps")
            selected = option_menu(
                menu_title=None,
                options=[
                    "1. Database Configuration",
                    "2. Table Selection & Mapping",
                    "3. Column Mapping",
                    "4. Migration Settings",
                    "5. Execute Migration"
                ],
                icons=["gear", "table", "list-columns", "sliders", "play-circle"],
                menu_icon="cast",
                default_index=st.session_state.current_step - 1,
                orientation="vertical"
            )
            
            # Update current step based on selection
            st.session_state.current_step = int(selected.split('.')[0])
        
        # Route to appropriate page
        if st.session_state.current_step == 1:
            self.database_configuration_page()
        elif st.session_state.current_step == 2:
            self.table_selection_page()
        elif st.session_state.current_step == 3:
            self.column_mapping_page()
        elif st.session_state.current_step == 4:
            self.migration_settings_page()
        elif st.session_state.current_step == 5:
            self.migration_execution_page()
    
    def database_configuration_page(self):
        """Page 1: Database Configuration"""
        st.header("Step 1: Database Configuration")
        
        col1, col2 = st.columns(2)
        
        # Master Database Configuration (Oracle)
        with col1:
            st.subheader("🔵 Master Database (Oracle)")
            with st.form("oracle_config"):
                host = st.text_input("Host", value="localhost", key="oracle_host")
                port = st.number_input("Port", value=1521, key="oracle_port")
                service_name = st.text_input("Service Name", value="XE", key="oracle_service")
                username = st.text_input("Username", value="psp", key="oracle_user")
                password = st.text_input("Password", value="psp", type="password", key="oracle_pass")
                
                if st.form_submit_button("Test Oracle Connection"):
                    with st.spinner("Testing Oracle connection..."):
                        success, message = self.db_manager.test_oracle_connection(
                            host, port, service_name, username, password
                        )
                        if success:
                            st.success(f"✅ {message}")
                            st.session_state.master_config = {
                                'type': 'oracle',
                                'host': host,
                                'port': port,
                                'service_name': service_name,
                                'username': username,
                                'password': password
                            }
                        else:
                            st.error(f"❌ {message}")
        
        # Slave Database Configuration (MySQL)
        with col2:
            st.subheader("🔴 Slave Database (MySQL)")
            with st.form("mysql_config"):
                mysql_host = st.text_input("Host", value="localhost", key="mysql_host")
                mysql_port = st.number_input("Port", value=3306, key="mysql_port")
                database = st.text_input("Database", value="db_psp", key="mysql_db")
                mysql_user = st.text_input("Username", value="root", key="mysql_user")
                mysql_pass = st.text_input("Password", value="", type="password", key="mysql_pass")
                
                if st.form_submit_button("Test MySQL Connection"):
                    with st.spinner("Testing MySQL connection..."):
                        success, message = self.db_manager.test_mysql_connection(
                            mysql_host, mysql_port, database, mysql_user, mysql_pass
                        )
                        if success:
                            st.success(f"✅ {message}")
                            st.session_state.slave_config = {
                                'type': 'mysql',
                                'host': mysql_host,
                                'port': mysql_port,
                                'database': database,
                                'username': mysql_user,
                                'password': mysql_pass
                            }
                        else:
                            st.error(f"❌ {message}")
        
        # Navigation buttons
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 1])
        with col3:
            if st.button("Next: Table Selection →", type="primary"):
                if st.session_state.master_config and st.session_state.slave_config:
                    st.session_state.current_step = 2
                    st.rerun()
                else:
                    st.error("Please configure and test both database connections first!")
    
    def table_selection_page(self):
        """Page 2: Table Selection and Mapping"""
        st.header("Step 2: Table Selection & Mapping")
        
        # Initialize object type filters in session state
        if 'object_type_filters' not in st.session_state:
            st.session_state.object_type_filters = {
                'TABLE': True,
                'VIEW': False,
                'MATERIALIZED VIEW': False
            }
        
        # Object Type Filters
        st.subheader("🔍 Database Object Filters")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.session_state.object_type_filters['TABLE'] = st.checkbox(
                "📊 Tables", 
                value=st.session_state.object_type_filters['TABLE'],
                key="filter_tables"
            )
        
        with col2:
            st.session_state.object_type_filters['VIEW'] = st.checkbox(
                "👁️ Views", 
                value=st.session_state.object_type_filters['VIEW'],
                key="filter_views"
            )
        
        with col3:
            st.session_state.object_type_filters['MATERIALIZED VIEW'] = st.checkbox(
                "💎 Materialized Views", 
                value=st.session_state.object_type_filters['MATERIALIZED VIEW'],
                key="filter_mviews"
            )
        
        # Get enabled object types
        enabled_types = [obj_type for obj_type, enabled in st.session_state.object_type_filters.items() if enabled]
        
        if not enabled_types:
            st.warning("⚠️ Please select at least one object type to display.")
            return
        
        # Load database objects if not already loaded or if filters changed
        filter_key = '|'.join(sorted(enabled_types))
        if (not hasattr(st.session_state, 'current_filter_key') or 
            st.session_state.current_filter_key != filter_key or
            not st.session_state.master_tables or not st.session_state.slave_tables):
            
            with st.spinner("Loading database objects..."):
                # Get filtered objects from Oracle (based on user selection)
                master_objects = self.db_manager.get_database_objects(st.session_state.master_config, enabled_types)
                
                # Always get tables from MySQL (since views/mviews migrate TO tables)
                # But also include other types if they're selected
                mysql_types = ['TABLE']  # Always include tables
                if 'VIEW' in enabled_types:
                    mysql_types.append('VIEW')
                if 'MATERIALIZED VIEW' in enabled_types:
                    mysql_types.append('MATERIALIZED VIEW')
                
                slave_objects = self.db_manager.get_database_objects(st.session_state.slave_config, mysql_types)
                
                # Store objects with their types
                st.session_state.master_objects = master_objects
                st.session_state.slave_objects = slave_objects
                st.session_state.current_filter_key = filter_key
                
                # Extract just names for backward compatibility
                st.session_state.master_tables = [obj['name'] for obj in master_objects]
                st.session_state.slave_tables = [obj['name'] for obj in slave_objects]
        
        st.markdown("---")
        
        col1, col2 = st.columns(2)
        
        # Master Database Objects
        with col1:
            st.subheader("🔵 Oracle Database Objects")
            if st.session_state.master_objects:
                # Group objects by type for better display
                objects_by_type = {}
                for obj in st.session_state.master_objects:
                    obj_type = obj['type']
                    if obj_type not in objects_by_type:
                        objects_by_type[obj_type] = []
                    objects_by_type[obj_type].append(obj['name'])
                
                # Display summary
                total_objects = len(st.session_state.master_objects)
                type_summary = [f"{len(objects_by_type.get(t, []))} {t.lower()}s" for t in enabled_types if t in objects_by_type]
                st.write(f"Found **{total_objects}** objects: {', '.join(type_summary)}")
                
                # Select all/none buttons
                subcol1, subcol2 = st.columns(2)
                with subcol1:
                    if st.button("Select All", key="select_all_oracle"):
                        for obj in st.session_state.master_objects:
                            st.session_state.selected_tables[obj['name']] = True
                        st.rerun()
                
                with subcol2:
                    if st.button("Select None", key="select_none_oracle"):
                        for obj in st.session_state.master_objects:
                            st.session_state.selected_tables[obj['name']] = False
                        st.rerun()
                
                # Object selection checkboxes grouped by type
                for obj_type in enabled_types:
                    if obj_type in objects_by_type:
                        st.write(f"**{obj_type}s:**")
                        for obj_name in sorted(objects_by_type[obj_type]):
                            # Get the full object info for icon
                            obj_info = next(obj for obj in st.session_state.master_objects if obj['name'] == obj_name)
                            icon = "📊" if obj_info['type'] == "TABLE" else "👁️" if obj_info['type'] == "VIEW" else "💎"
                            
                            selected = st.checkbox(
                                f"{icon} {obj_name}", 
                                value=st.session_state.selected_tables.get(obj_name, False),
                                key=f"select_{obj_type}_{obj_name}"
                            )
                            st.session_state.selected_tables[obj_name] = selected
            else:
                st.warning("No objects found matching the selected filters")
        
        # Slave Database Objects
        with col2:
            st.subheader("🔴 MySQL Database Objects")
            if st.session_state.slave_objects:
                # Group objects by type for better display
                objects_by_type = {}
                for obj in st.session_state.slave_objects:
                    obj_type = obj['type']
                    if obj_type not in objects_by_type:
                        objects_by_type[obj_type] = []
                    objects_by_type[obj_type].append(obj['name'])
                
                # Display summary
                total_objects = len(st.session_state.slave_objects)
                # For MySQL, always show table count, plus others if available
                mysql_type_summary = []
                if 'TABLE' in objects_by_type:
                    mysql_type_summary.append(f"{len(objects_by_type['TABLE'])} tables")
                if 'VIEW' in objects_by_type:
                    mysql_type_summary.append(f"{len(objects_by_type['VIEW'])} views")
                if 'MATERIALIZED VIEW' in objects_by_type:
                    mysql_type_summary.append(f"{len(objects_by_type['MATERIALIZED VIEW'])} materialized views")
                
                st.write(f"Found **{total_objects}** objects: {', '.join(mysql_type_summary)}")
                
                # Display objects grouped by type - always show tables first, then others
                display_order = ['TABLE', 'VIEW', 'MATERIALIZED VIEW']
                for obj_type in display_order:
                    if obj_type in objects_by_type:
                        st.write(f"**{obj_type}s:**")
                        for obj_name in sorted(objects_by_type[obj_type]):
                            obj_info = next(obj for obj in st.session_state.slave_objects if obj['name'] == obj_name)
                            icon = "📊" if obj_info['type'] == "TABLE" else "👁️" if obj_info['type'] == "VIEW" else "💎"
                            st.write(f"{icon} {obj_name}")
            else:
                st.warning("No objects found matching the selected filters")
        
        # Table Mapping Section
        st.markdown("---")
        st.subheader("📋 Object Mapping")
        st.write("Map Oracle objects to MySQL objects:")
        
        selected_oracle_objects = [obj for obj, selected in st.session_state.selected_tables.items() if selected]
        
        if selected_oracle_objects:
            for oracle_obj in selected_oracle_objects:
                # Get object type for display
                oracle_obj_info = next((obj for obj in st.session_state.master_objects if obj['name'] == oracle_obj), {'type': 'TABLE'})
                oracle_icon = "📊" if oracle_obj_info['type'] == "TABLE" else "👁️" if oracle_obj_info['type'] == "VIEW" else "💎"
                
                col1, col2, col3, col4 = st.columns([2, 1, 2, 2])
                with col1:
                    st.write(f"**{oracle_icon} {oracle_obj}** ({oracle_obj_info['type']})")
                with col2:
                    st.write("→")
                with col3:
                    mysql_obj = st.selectbox(
                        "Select MySQL object",
                        options=[""] + st.session_state.slave_tables,
                        index=0 if not st.session_state.table_mappings.get(oracle_obj) else 
                              st.session_state.slave_tables.index(st.session_state.table_mappings[oracle_obj]) + 1,
                        key=f"mapping_{oracle_obj}"
                    )
                    if mysql_obj:
                        st.session_state.table_mappings[oracle_obj] = mysql_obj
        else:
            st.info("Please select Oracle objects to map them to MySQL objects")
        
        # Navigation buttons
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            if st.button("← Back: Database Config"):
                st.session_state.current_step = 1
                st.rerun()
        
        with col3:
            if st.button("Next: Column Mapping →", type="primary"):
                if selected_oracle_objects and len(st.session_state.table_mappings) >= len(selected_oracle_objects):
                    st.session_state.current_step = 3
                    st.rerun()
                else:
                    st.error("Please select and map all Oracle objects first!")
    
    def column_mapping_page(self):
        """Page 3: Column Mapping"""
        st.header("Step 3: Column Mapping")
        
        selected_mappings = {k: v for k, v in st.session_state.table_mappings.items() 
                           if st.session_state.selected_tables.get(k, False)}
        
        for oracle_table, mysql_table in selected_mappings.items():
            st.subheader(f"📋 {oracle_table} → {mysql_table}")
            
            # Get columns for both tables
            oracle_columns = self.db_manager.get_table_columns(st.session_state.master_config, oracle_table)
            mysql_columns = self.db_manager.get_table_columns(st.session_state.slave_config, mysql_table)
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**Oracle Columns:**")
                for col in oracle_columns:
                    st.write(f"• {col['name']} ({col['type']})")
            
            with col2:
                st.write("**MySQL Columns:**")
                for col in mysql_columns:
                    st.write(f"• {col['name']} ({col['type']})")
            
            # Column mapping interface
            st.write("**Column Mapping:**")
            
            if oracle_table not in st.session_state.column_mappings:
                st.session_state.column_mappings[oracle_table] = {}
            
            for oracle_col in oracle_columns:
                col_name = oracle_col['name']
                col1, col2, col3, col4 = st.columns([2, 1, 2, 2])
                
                with col1:
                    st.write(f"{col_name} ({oracle_col['type']})")
                
                with col2:
                    st.write("→")
                
                with col3:
                    mysql_col = st.selectbox(
                        "MySQL column",
                        options=["[SKIP]"] + [col['name'] for col in mysql_columns],
                        index=0,
                        key=f"col_mapping_{oracle_table}_{col_name}",
                        label_visibility="collapsed"
                    )
                    
                    if mysql_col != "[SKIP]":
                        st.session_state.column_mappings[oracle_table][col_name] = mysql_col
                    elif col_name in st.session_state.column_mappings[oracle_table]:
                        del st.session_state.column_mappings[oracle_table][col_name]
                
                with col4:
                    # Initialize all show flags at the beginning
                    show_transform_dropdown = False
                    show_default_input = False
                    show_foreign_key_options = False
                    target_column_type = None
                    input_type = "text"
                    
                    if mysql_col != "[SKIP]":
                        # Find the MySQL column type for the selected target column
                        target_mysql_col = next((col for col in mysql_columns if col['name'] == mysql_col), None)
                        if target_mysql_col:
                            target_column_type = target_mysql_col['type'].lower()
                            
                            # Temporary debug for specific columns
                            if mysql_col in ['prefix_id', 'rank_id']:
                                st.write(f"🔍 **DEBUG {mysql_col}:**")
                                st.write(f"- Column type: '{target_column_type}'")
                                st.write(f"- Int check: {'int' in target_column_type}")
                                st.write(f"- ID check: {'id' in mysql_col.lower()}")
                                st.write(f"- Endswith _id: {mysql_col.lower().endswith('_id')}")
                                fk_condition = ('int' in target_column_type) and ('id' in mysql_col.lower() or 'fk' in mysql_col.lower() or mysql_col.lower().endswith('_id'))
                                st.write(f"- FK condition result: {fk_condition}")
                            
                            # Show Y/N transformation for tinyint (boolean) columns
                            if target_column_type == 'tinyint':
                                show_transform_dropdown = True
                            # Show foreign key lookup for int columns that look like foreign keys
                            elif ('int' in target_column_type) and ('id' in mysql_col.lower() or 'fk' in mysql_col.lower() or mysql_col.lower().endswith('_id')):
                                show_foreign_key_options = True
                            # Show default value input for varchar/text columns
                            elif any(t in target_column_type for t in ['varchar', 'text', 'char']):
                                show_default_input = True
                                input_type = "text"
                            # Show default value input for other numeric columns (not foreign keys)
                            elif any(t in target_column_type for t in ['decimal', 'float', 'double', 'numeric']):
                                show_default_input = True
                                input_type = "number"
                            # Show default value input for regular int columns (not foreign keys)
                            elif 'int' in target_column_type:
                                show_default_input = True
                                input_type = "number"
                    
                    # Initialize session state for foreign key lookups
                    if 'foreign_key_lookups' not in st.session_state:
                        st.session_state.foreign_key_lookups = {}
                    if oracle_table not in st.session_state.foreign_key_lookups:
                        st.session_state.foreign_key_lookups[oracle_table] = {}
                    
                    # Initialize default values storage
                    if 'default_values' not in st.session_state:
                        st.session_state.default_values = {}
                    if oracle_table not in st.session_state.default_values:
                        st.session_state.default_values[oracle_table] = {}
                    
                    if show_transform_dropdown:
                        # Boolean transformation dropdown
                        transformation = st.selectbox(
                            "Transform",
                            options=["None", "Y/N → True/False"],
                            key=f"transform_{oracle_table}_{col_name}",
                            label_visibility="collapsed",
                            help=f"Convert Y/N values to boolean for MySQL {target_column_type} column"
                        )
                        if transformation != "None":
                            if oracle_table not in st.session_state.migration_config:
                                st.session_state.migration_config[oracle_table] = {}
                            st.session_state.migration_config[oracle_table][col_name] = transformation
                        else:
                            # Remove transformation if set to "None"
                            if (oracle_table in st.session_state.migration_config and 
                                col_name in st.session_state.migration_config[oracle_table]):
                                del st.session_state.migration_config[oracle_table][col_name]
                    
                    elif show_foreign_key_options:
                        # Foreign key lookup options
                        st.write("🔗 **Foreign Key Lookup**")
                        
                        # Checkbox to enable foreign key lookup
                        fk_enabled = st.checkbox(
                            "Enable FK Lookup",
                            key=f"fk_enable_{oracle_table}_{col_name}",
                            help=f"Convert string codes to IDs by looking up in reference table"
                        )
                        
                        if fk_enabled:
                            # Get available MySQL tables for reference
                            mysql_tables = self.db_manager.get_table_list(st.session_state.slave_config)
                            
                            # Reference table selection
                            ref_table = st.selectbox(
                                "Reference Table",
                                options=["[SELECT TABLE]"] + mysql_tables,
                                key=f"fk_table_{oracle_table}_{col_name}",
                                help="Table containing the lookup values"
                            )
                            
                            if ref_table != "[SELECT TABLE]":
                                # Get columns from reference table
                                ref_columns = self.db_manager.get_table_columns(st.session_state.slave_config, ref_table)
                                ref_col_names = [col['name'] for col in ref_columns]
                                
                                col_fk1, col_fk2 = st.columns(2)
                                
                                with col_fk1:
                                    # Search column (where to find the string code)
                                    search_col = st.selectbox(
                                        "Search Column",
                                        options=["[SELECT COL]"] + ref_col_names,
                                        key=f"fk_search_{oracle_table}_{col_name}",
                                        help="Column containing codes like 'PSS'"
                                    )
                                
                                with col_fk2:
                                    # ID column (what to retrieve)
                                    id_col = st.selectbox(
                                        "ID Column",
                                        options=["[SELECT COL]"] + ref_col_names,
                                        key=f"fk_id_{oracle_table}_{col_name}",
                                        help="Column containing IDs to retrieve"
                                    )
                                
                                # Store foreign key configuration
                                if ref_table != "[SELECT TABLE]" and search_col != "[SELECT COL]" and id_col != "[SELECT COL]":
                                    st.session_state.foreign_key_lookups[oracle_table][col_name] = {
                                        'reference_table': ref_table,
                                        'search_column': search_col,
                                        'id_column': id_col,
                                        'enabled': True
                                    }
                                    
                                    # Show preview of lookup table
                                    with st.expander("🔍 Preview Reference Data"):
                                        try:
                                            preview_data = self.db_manager.get_table_data(
                                                st.session_state.slave_config, ref_table, 
                                                [search_col, id_col], limit=10, offset=0
                                            )
                                            if not preview_data.empty:
                                                st.dataframe(preview_data, use_container_width=True)
                                                st.caption(f"Sample lookup: '{preview_data.iloc[0][search_col]}' → {preview_data.iloc[0][id_col]}")
                                            else:
                                                st.warning("No data found in reference table")
                                        except Exception as e:
                                            st.error(f"Error loading preview: {str(e)}")
                                else:
                                    # Remove incomplete configuration
                                    if col_name in st.session_state.foreign_key_lookups[oracle_table]:
                                        del st.session_state.foreign_key_lookups[oracle_table][col_name]
                        else:
                            # Remove foreign key lookup if disabled
                            if col_name in st.session_state.foreign_key_lookups[oracle_table]:
                                del st.session_state.foreign_key_lookups[oracle_table][col_name]
                    
                    elif show_default_input:
                        # Default value input for varchar/number columns
                        if input_type == "text":
                            default_value = st.text_input(
                                "Default Value",
                                key=f"default_{oracle_table}_{col_name}",
                                placeholder="Enter default text...",
                                label_visibility="collapsed",
                                help=f"Default value for NULL/empty {target_column_type} values"
                            )
                        else:  # number
                            default_value = st.text_input(
                                "Default Value",
                                key=f"default_{oracle_table}_{col_name}",
                                placeholder="Enter default number...",
                                label_visibility="collapsed",
                                help=f"Default value for NULL/empty {target_column_type} values"
                            )
                        
                        # Store default value in session state
                        if default_value and default_value.strip():
                            st.session_state.default_values[oracle_table][col_name] = {
                                'value': default_value.strip(),
                                'type': input_type,
                                'mysql_type': target_column_type
                            }
                        else:
                            # Remove default value if empty
                            if col_name in st.session_state.default_values[oracle_table]:
                                del st.session_state.default_values[oracle_table][col_name]
                    
                    else:
                        # Show column type info for unmapped columns
                        if mysql_col == "[SKIP]":
                            st.write("—")
                        else:
                            st.caption(f"📋 {target_column_type}")
                            # Check if it could be a foreign key column
                            if any(t in target_column_type for t in ['int', 'bigint']):
                                # Add manual foreign key option for non-ID columns
                                if st.checkbox(
                                    "🔗 FK Lookup?", 
                                    key=f"manual_fk_{oracle_table}_{col_name}",
                                    help="Enable if this should lookup values from another table"
                                ):
                                    st.session_state.foreign_key_lookups[oracle_table][col_name] = {'manual_enable': True}
                                    st.rerun()
                            else:
                                st.caption("No special options")
            
            st.markdown("---")
        
        # Navigation buttons
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            if st.button("← Back: Table Selection"):
                st.session_state.current_step = 2
                st.rerun()
        
        with col3:
            if st.button("Next: Migration Settings →", type="primary"):
                st.session_state.current_step = 4
                st.rerun()
    
    def migration_settings_page(self):
        """Page 4: Migration Settings"""
        st.header("Step 4: Migration Settings")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("⚙️ General Settings")
            batch_size = st.number_input("Batch Size", min_value=100, max_value=10000, value=1000)
            enable_logging = st.checkbox("Enable Detailed Logging", value=True)
            truncate_target = st.checkbox("Truncate Target Tables Before Migration", value=False)
            
            st.subheader("📅 Date Format Settings")
            date_format = st.selectbox(
                "MySQL Date Format",
                options=["%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%m/%d/%Y"],
                index=0
            )
        
        with col2:
            st.subheader("🛠️ Error Handling")
            error_strategy = st.selectbox(
                "Error Strategy",
                options=["Stop on Error", "Skip and Continue", "Ask User"],
                index=2
            )
            
            max_errors = st.number_input("Maximum Errors Before Stopping", min_value=1, max_value=1000, value=10)
            
            st.subheader("🔄 Performance Settings")
            parallel_tables = st.checkbox("Process Tables in Parallel", value=False)
            connection_pool_size = st.number_input("Connection Pool Size", min_value=1, max_value=20, value=5)
        
        # Save settings
        st.session_state.migration_config.update({
            'batch_size': batch_size,
            'enable_logging': enable_logging,
            'truncate_target': truncate_target,
            'date_format': date_format,
            'error_strategy': error_strategy,
            'max_errors': max_errors,
            'parallel_tables': parallel_tables,
            'connection_pool_size': connection_pool_size
        })
        
        # Migration Summary
        st.markdown("---")
        st.subheader("📊 Migration Summary")
        
        selected_tables = [table for table, selected in st.session_state.selected_tables.items() if selected]
        
        summary_data = []
        for table in selected_tables:
            mysql_table = st.session_state.table_mappings.get(table, "Not mapped")
            column_count = len(st.session_state.column_mappings.get(table, {}))
            summary_data.append({
                "Oracle Table": table,
                "MySQL Table": mysql_table,
                "Mapped Columns": column_count
            })
        
        if summary_data:
            st.dataframe(pd.DataFrame(summary_data), use_container_width=True)
        
        # Navigation buttons
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            if st.button("← Back: Column Mapping"):
                st.session_state.current_step = 3
                st.rerun()
        
        with col3:
            if st.button("Next: Execute Migration →", type="primary"):
                st.session_state.current_step = 5
                st.rerun()
    
    def migration_execution_page(self):
        """Page 5: Migration Execution"""
        st.header("Step 5: Execute Migration")
        
        # Migration status
        if 'migration_status' not in st.session_state:
            st.session_state.migration_status = 'ready'
        
        if st.session_state.migration_status == 'ready':
            st.info("Ready to start migration. Click the button below to begin.")
            
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                if st.button("🚀 Start Migration", type="primary", use_container_width=True):
                    st.session_state.migration_status = 'running'
                    st.rerun()
        
        elif st.session_state.migration_status == 'running':
            self.run_migration()
        
        elif st.session_state.migration_status == 'paused':
            st.warning("Migration is paused due to errors.")
            self.show_error_resolution()
        
        elif st.session_state.migration_status == 'completed':
            st.success("🎉 Migration completed successfully!")
            self.show_migration_results()
        
        # Navigation buttons
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            if st.button("← Back: Migration Settings"):
                st.session_state.current_step = 4
                st.rerun()
        
        with col3:
            if st.button("Start New Migration"):
                # Reset session state - clear all migration-related keys
                keys_to_clear = []
                for key in st.session_state.keys():
                    if isinstance(key, str) and (
                        key.startswith(('master_', 'slave_', 'selected_', 'table_', 'column_', 'migration_')) or
                        key in ('current_table_index', 'migration_debug_log', 'migration_status')
                    ):
                        keys_to_clear.append(key)
                
                # Clear the keys
                for key in keys_to_clear:
                    del st.session_state[key]
                
                # Reset to step 1
                st.session_state.current_step = 1
                st.rerun()
    
    def run_migration(self):
        """Execute the migration process"""
        st.subheader("🔄 Migration in Progress")
        
        # Initialize debug log if not exists
        if 'migration_debug_log' not in st.session_state:
            st.session_state.migration_debug_log = []
        
        # Debug controls
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            debug_enabled = st.checkbox("🔍 Enable Live Debugging", value=True)
        with col2:
            if st.button("📋 Clear Debug Log"):
                st.session_state.migration_debug_log = []
                st.rerun()
        with col3:
            auto_scroll = st.checkbox("📜 Auto-scroll Debug", value=True)
        
        # Progress tracking
        selected_tables = [table for table, selected in st.session_state.selected_tables.items() if selected]
        total_tables = len(selected_tables)
        
        if 'current_table_index' not in st.session_state:
            st.session_state.current_table_index = 0
        
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Debug log display
        if debug_enabled:
            st.markdown("### 🔍 Migration Debug Log")
            debug_container = st.container()
            
            # Initial debug info
            if not st.session_state.migration_debug_log:
                self.add_debug_log("🚀 Starting Migration Process")
                self.add_debug_log(f"📊 Selected Tables: {selected_tables}")
                self.add_debug_log(f"🗺️ Table Mappings: {st.session_state.table_mappings}")
                self.add_debug_log(f"⚙️ Migration Config: {st.session_state.migration_config}")
        
        # Manual migration button for step-by-step debugging
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("▶️ Run Single Table", help="Migrate one table at a time"):
                self.run_single_table_migration(debug_enabled)
                return
        
        with col2:
            if st.button("⏭️ Skip Current Table", help="Skip current table and move to next"):
                if st.session_state.current_table_index < len(selected_tables) - 1:
                    st.session_state.current_table_index += 1
                    self.add_debug_log(f"⏭️ Skipped to next table")
                st.rerun()
        
        with col3:
            if st.button("🔄 Run All Tables", help="Migrate all remaining tables"):
                self.run_all_tables_migration(debug_enabled)
                return
        
        # Display current status
        if st.session_state.current_table_index < len(selected_tables):
            current_table = selected_tables[st.session_state.current_table_index]
            st.info(f"📋 Ready to migrate: **{current_table}** ({st.session_state.current_table_index + 1}/{len(selected_tables)})")
        else:
            st.success("🎉 All tables processed!")
        
        # Debug log display
        if debug_enabled and st.session_state.migration_debug_log:
            # Show last 20 debug entries
            recent_logs = st.session_state.migration_debug_log[-20:] if auto_scroll else st.session_state.migration_debug_log
            
            debug_text = "\n".join(recent_logs)
            st.text_area(
                "Debug Output", 
                value=debug_text, 
                height=300, 
                disabled=True,
                key="debug_display"
            )
    
    def add_debug_log(self, message: str):
        """Add message to debug log with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        st.session_state.migration_debug_log.append(log_entry)
        
        # Keep only last 100 entries to prevent memory issues
        if len(st.session_state.migration_debug_log) > 100:
            st.session_state.migration_debug_log = st.session_state.migration_debug_log[-100:]
    
    def run_single_table_migration(self, debug_enabled: bool):
        """Run migration for a single table with detailed debugging"""
        selected_tables = [table for table, selected in st.session_state.selected_tables.items() if selected]
        
        if st.session_state.current_table_index >= len(selected_tables):
            self.add_debug_log("✅ All tables completed!")
            st.session_state.migration_status = 'completed'
            st.rerun()
            return
        
        table = selected_tables[st.session_state.current_table_index]
        target_table = st.session_state.table_mappings.get(table)
        column_mappings = st.session_state.column_mappings.get(table, {})
        
        if debug_enabled:
            self.add_debug_log(f"\n🔄 Starting migration: {table} → {target_table}")
            self.add_debug_log(f"📋 Column mappings: {column_mappings}")
        
        # Check prerequisites
        if not target_table:
            self.add_debug_log(f"❌ No target table mapped for {table}")
            st.error(f"No target table mapped for {table}")
            return
        
        if not column_mappings:
            self.add_debug_log(f"❌ No column mappings defined for {table}")
            st.error(f"No column mappings defined for {table}")
            return
        
        # Prepare migration config with default values
        table_migration_config = st.session_state.migration_config.copy()
        
        # Add default values to migration config if they exist
        if hasattr(st.session_state, 'default_values') and table in st.session_state.default_values:
            table_migration_config['default_values'] = {table: st.session_state.default_values[table]}
            if debug_enabled:
                default_count = len(st.session_state.default_values[table])
                self.add_debug_log(f"📝 Added {default_count} default values for columns: {list(st.session_state.default_values[table].keys())}")
        
        # Add foreign key lookups to migration config if they exist
        if hasattr(st.session_state, 'foreign_key_lookups') and table in st.session_state.foreign_key_lookups:
            table_migration_config['foreign_key_lookups'] = {table: st.session_state.foreign_key_lookups[table]}
            if debug_enabled:
                fk_count = len(st.session_state.foreign_key_lookups[table])
                fk_columns = list(st.session_state.foreign_key_lookups[table].keys())
                self.add_debug_log(f"🔗 Added {fk_count} foreign key lookups for columns: {fk_columns}")
                for col, config in st.session_state.foreign_key_lookups[table].items():
                    if config.get('enabled', False):
                        ref_table = config['reference_table']
                        search_col = config['search_column']
                        id_col = config['id_column']
                        self.add_debug_log(f"   📋 {col}: {ref_table}.{search_col} → {id_col}")

        # Get row counts before migration
        try:
            source_count = self.db_manager.get_table_count(st.session_state.master_config, table)
            target_count_before = self.db_manager.get_table_count(st.session_state.slave_config, target_table)
            
            if debug_enabled:
                self.add_debug_log(f"📊 Source table '{table}' has {source_count} rows")
                self.add_debug_log(f"📊 Target table '{target_table}' has {target_count_before} rows (before)")
            
            # Execute migration
            if debug_enabled:
                self.add_debug_log(f"🚀 Executing migration...")
            
            success, error_msg = self.migration_engine.migrate_table(
                st.session_state.master_config,
                st.session_state.slave_config,
                table,
                target_table,
                column_mappings,
                table_migration_config
            )
            
            # Check results
            target_count_after = self.db_manager.get_table_count(st.session_state.slave_config, target_table)
            rows_added = target_count_after - target_count_before
            
            if debug_enabled:
                self.add_debug_log(f"📊 Target table '{target_table}' has {target_count_after} rows (after)")
                self.add_debug_log(f"📈 Rows added: {rows_added}")
                self.add_debug_log(f"📝 Migration result: {error_msg}")
            
            if success:
                if rows_added > 0:
                    st.success(f"✅ Successfully migrated {rows_added} rows from {table} to {target_table}")
                    if debug_enabled:
                        self.add_debug_log(f"✅ SUCCESS: Migration completed with {rows_added} rows added")
                else:
                    st.warning(f"⚠️ Migration reported success but no rows were added to {target_table}")
                    if debug_enabled:
                        self.add_debug_log(f"⚠️ WARNING: No rows added despite success message")
            else:
                st.error(f"❌ Migration failed: {error_msg}")
                if debug_enabled:
                    self.add_debug_log(f"❌ FAILED: {error_msg}")
                
                st.session_state.migration_errors.append({
                    'table': table,
                    'error': error_msg,
                    'timestamp': datetime.now()
                })
            
            # Move to next table
            st.session_state.current_table_index += 1
            
        except Exception as e:
            error_msg = f"Exception during migration: {str(e)}"
            st.error(error_msg)
            if debug_enabled:
                self.add_debug_log(f"💥 EXCEPTION: {error_msg}")
                import traceback
                self.add_debug_log(f"🔍 Traceback: {traceback.format_exc()}")
        
        st.rerun()
    
    def run_all_tables_migration(self, debug_enabled: bool):
        """Run migration for all remaining tables"""
        selected_tables = [table for table, selected in st.session_state.selected_tables.items() if selected]
        
        if debug_enabled:
            self.add_debug_log(f"🔄 Starting batch migration for all remaining tables")
        
        while st.session_state.current_table_index < len(selected_tables):
            self.run_single_table_migration(debug_enabled)
            # Remove the st.rerun() call to continue in the loop
            
        if debug_enabled:
            self.add_debug_log(f"🎉 Batch migration completed!")
        
        st.session_state.migration_status = 'completed'
        st.rerun()
    
    def show_error_resolution(self):
        """Show error resolution interface"""
        st.subheader("🚨 Error Resolution")
        
        if st.session_state.migration_errors:
            st.write("The following errors occurred during migration:")
            
            for i, error in enumerate(st.session_state.migration_errors):
                with st.expander(f"Error in {error['table']} - {error['timestamp'].strftime('%H:%M:%S')}"):
                    st.error(error['error'])
                    
                    # Suggest solutions
                    st.write("**Suggested Solutions:**")
                    solutions = self.get_error_solutions(error['error'])
                    for solution in solutions:
                        st.write(f"• {solution}")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 Resume Migration", type="primary"):
                st.session_state.migration_status = 'running'
                st.rerun()
        
        with col2:
            if st.button("🛑 Abort Migration"):
                st.session_state.migration_status = 'ready'
                st.session_state.migration_errors = []
                st.session_state.current_table_index = 0
                st.rerun()
    
    def show_migration_results(self):
        """Show migration completion results"""
        st.subheader("📊 Migration Results")
        
        selected_tables = [table for table, selected in st.session_state.selected_tables.items() if selected]
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Tables Processed", len(selected_tables))
        with col2:
            st.metric("Successful", len(selected_tables) - len(st.session_state.migration_errors))
        with col3:
            st.metric("Errors", len(st.session_state.migration_errors))
        
        if st.session_state.migration_errors:
            st.subheader("❌ Errors Encountered")
            error_df = pd.DataFrame([
                {
                    'Table': error['table'],
                    'Error': error['error'][:100] + '...' if len(error['error']) > 100 else error['error'],
                    'Time': error['timestamp'].strftime('%H:%M:%S')
                }
                for error in st.session_state.migration_errors
            ])
            st.dataframe(error_df, use_container_width=True)
    
    def get_error_solutions(self, error_message: str) -> List[str]:
        """Get suggested solutions for common errors"""
        solutions = []
        
        if "ORA-00942" in error_message or "table doesn't exist" in error_message.lower():
            solutions.append("Check if the table name is correct and exists in the source database")
            solutions.append("Verify database connection and permissions")
        
        if "data too long" in error_message.lower():
            solutions.append("Check column lengths in target table")
            solutions.append("Consider truncating data or increasing column size")
        
        if "duplicate" in error_message.lower():
            solutions.append("Check for primary key constraints")
            solutions.append("Consider using UPSERT instead of INSERT")
        
        if "constraint" in error_message.lower():
            solutions.append("Check foreign key relationships")
            solutions.append("Migrate parent tables first")
        
        if not solutions:
            solutions.append("Check database logs for more details")
            solutions.append("Verify data types compatibility")
            solutions.append("Check for null constraints")
        
        return solutions

def main():
    """Main application entry point"""
    app = DatabaseMigrationApp()
    app.run()

if __name__ == "__main__":
    main() 