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
    
    # Get enabled object types for Oracle
    enabled_types = [obj_type for obj_type, enabled in st.session_state.object_type_filters.items() if enabled]
    
    if not enabled_types:
        st.warning("⚠️ Please select at least one object type to display.")
        return
    
    # Load database objects if not already loaded or if filters changed
    filter_key = '|'.join(sorted(enabled_types))
    if (not hasattr(st.session_state, 'current_filter_key') or 
        st.session_state.current_filter_key != filter_key or
        not hasattr(st.session_state, 'master_objects') or
        not hasattr(st.session_state, 'slave_objects')):
        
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
            
            # Object selection checkboxes grouped by type with unique keys
            for obj_type in enabled_types:
                if obj_type in objects_by_type:
                    st.write(f"**{obj_type}s:**")
                    for obj_name in sorted(objects_by_type[obj_type]):
                        # Get the full object info for icon
                        obj_info = next(obj for obj in st.session_state.master_objects if obj['name'] == obj_name)
                        icon = "📊" if obj_info['type'] == "TABLE" else "👁️" if obj_info['type'] == "VIEW" else "💎"
                        
                        # Use unique key including object type to avoid duplicates
                        selected = st.checkbox(
                            f"{icon} {obj_name}", 
                            value=st.session_state.selected_tables.get(obj_name, False),
                            key=f"select_{obj_type.replace(' ', '_')}_{obj_name}"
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
            
            # Display summary - always show what's available
            total_objects = len(st.session_state.slave_objects)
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
            st.warning("No MySQL objects found")
    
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
            
            col1, col2, col3 = st.columns([2, 1, 2])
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