import streamlit as st
import pandas as pd
import altair as alt
import logic  
import tempfile
import os

# --- 1. PAGE CONFIGURATION ---
st.set_page_config(
    page_title="Keiser University | Grade Processor",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# css style
st.markdown("""
<style>
    /* Main Background */
    .main {
        background-color: #f8f9fa;
    }
    /* Typography Colors */
    h1 {
        color: #003366; /* Keiser Blue */
        font-family: 'Helvetica Neue', sans-serif;
    }
    h3 {
        color: #cc0000; /* Keiser Red */
    }
    
    /* --- TABS STYLING --- */
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #e0e0e0;
        border-radius: 5px;
        padding: 10px 20px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        color: #333333;
    }
    .stTabs [data-baseweb="tab"]:hover {
        background-color: #d0d0d0;
        color: #000000;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background-color: #003366;
        color: white;
    }
    
    /* Metric Cards Style */
    div[data-testid="metric-container"] {
        background-color: white;
        padding: 15px;
        border-radius: 10px;
        border-left: 5px solid #cc0000;
        box-shadow: 0 2px 5px rgba(0,0,0,0.05);
    }
</style>
""", unsafe_allow_html=True)

# This is the header
st.title("Keiser University Grade Processor")
st.markdown("### Academic Processing System")

st.info("""
 **Welcome to the Grade Processor.** This system allows you to upload academic data files (JSON or CSV), automatically validate them, 
calculate GPAs, generate statistical reports, and visualize student performance easily.
""")

# Sidebar
with st.sidebar:
    st.header(" Upload Area")
    uploaded_file = st.file_uploader("Upload your file (JSON or CSV)", type=['json', 'csv'])
    
    st.markdown("---")
    st.markdown("**Instructions:**")
    st.caption("1. Upload the file provided by the university.")
    st.caption("2. The system will validate the data.")
    st.caption("3. Navigate through the tabs to view results.")

#  main logic
if uploaded_file is not None:
    
    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{uploaded_file.name.split('.')[-1]}") as tmp_file:
        tmp_file.write(uploaded_file.getvalue())
        tmp_path = tmp_file.name

    # --- CALLING THE BACKEND 
    try:
        
        raw_df, col_map, file_ext = logic.read_and_prepare_data(tmp_path)
        
        if raw_df is not None:
            
            clean_df, error_list = logic.validate_dataframe(raw_df, file_ext)
            
           
            tab1, tab2, tab3, tab4 = st.tabs([
                " General Dashboard", 
                " Ranking & GPA", 
                " Student Search", 
                " Data & Logs"
            ])

            #  DASHBOARD 
            with tab1:
                st.subheader("Academic Summary")
                
                
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Total Records", len(raw_df))
                m2.metric("Valid Records", len(clean_df))
                m3.metric("Errors Found", len(error_list), delta_color="inverse")
                
                if file_ext == '.json':
                    
                    course_stats = logic.build_course_stats(clean_df)
                    
                    if not course_stats.empty:
                        avg_gpa_global = course_stats['Average_GPA'].mean()
                        m4.metric("Global Average GPA", f"{avg_gpa_global:.2f}")
                        
                        st.divider()
                        
                        
                        c1, c2 = st.columns(2)
                        
                        with c1:
                            st.markdown("#### 1. Top Courses by Enrollment")
                            chart_enroll = alt.Chart(course_stats).mark_bar().encode(
                                x=alt.X('Course_Name', sort='-y', title="Course"),
                                y=alt.Y('Enrollment', title="Students"),
                                color=alt.Color('Department', legend=None),
                                tooltip=['Course_Name', 'Enrollment', 'Department']
                            ).properties(height=300)
                            st.altair_chart(chart_enroll, use_container_width=True)

                            
                            st.markdown("#### 3. Global Grade Distribution")
                            grade_counts = clean_df['Grade'].value_counts().reset_index()
                            grade_counts.columns = ['Grade', 'Count']
                            
                            chart_grades = alt.Chart(grade_counts).mark_bar().encode(
                                x=alt.X('Grade', sort=['A', 'B', 'C', 'D', 'F'], title="Letter Grade"),
                                y=alt.Y('Count', title="Frequency"),
                                color=alt.value('#FFA500'), 
                                tooltip=['Grade', 'Count']
                            ).properties(height=300)
                            st.altair_chart(chart_grades, use_container_width=True)
                        
                        with c2:
                            st.markdown("#### 2. Pass Rate by Department")
                            dept_pass = clean_df.copy()
                            dept_pass['Passed'] = dept_pass['Grade'].isin(['A','B','C','D'])
                            
                            chart_pass = alt.Chart(dept_pass).mark_bar().encode(
                                x=alt.X('count()', stack="normalize", axis=alt.Axis(format='%'), title="Percentage"),
                                y=alt.Y('Department'),
                                color=alt.Color('Passed', scale=alt.Scale(domain=[True, False], range=['#28a745', '#dc3545']), legend=alt.Legend(title="Result")),
                                tooltip=['Department', 'count()']
                            ).properties(height=300)
                            st.altair_chart(chart_pass, use_container_width=True)

                            # Download 
                            st.markdown("#### 📥 Download Reports")
                            st.write("Download the detailed course statistics required for the report.")
                            csv_stats = course_stats.to_csv(index=False).encode('utf-8')
                            st.download_button(
                                label="Download Course Statistics (CSV)",
                                data=csv_stats,
                                file_name="KU_academic_stats_by_course.csv",
                                mime="text/csv"
                            )

                    else:
                        st.info("Not enough valid data to generate charts.")
                        m4.metric("Global Avg GPA", "N/A")

                else:
                    st.warning("Upload a detailed JSON file to view advanced course statistics.")

            # leaderboard
            with tab2:
                st.subheader(" Top Students")
                
                if file_ext == '.json':
                    filter_col, display_col = st.columns([1, 3])
                    
                    with filter_col:
                        st.markdown("Configure Ranking:")
                        criteria = st.selectbox("Group by:", ["Major", "Academic_Term", "Global"])
                        
                        if criteria != "Global":
                            unique_vals = clean_df[criteria].unique()
                            selected_val = st.selectbox(f"Select {criteria}:", unique_vals)
                            
                            subset_df = clean_df[clean_df[criteria] == selected_val]
                        else:
                            subset_df = clean_df
                            
                    with display_col:
                        leaderboard = logic.compute_leaderboard(subset_df, None)
                        st.dataframe(leaderboard.head(20), use_container_width=True)
                        
                        csv_lb = leaderboard.to_csv(index=False).encode('utf-8')
                        st.download_button("Download Leaderboard CSV", csv_lb, "leaderboard.csv", "text/csv")
                else:
                    
                    st.dataframe(clean_df.sort_values(by='GPA', ascending=False).head(20))

            #  SEARCH 
            with tab3:
                st.subheader(" Student Record")
                search_id = st.text_input("Enter Student ID (Ex: S10005):")
                
                if search_id:
                    student_records = clean_df[clean_df['Student_ID'] == search_id]
                    
                    if not student_records.empty:
                        st.success(f"Student found: {student_records.iloc[0]['Student_Name']}")
                        
                        
                        i1, i2, i3 = st.columns(3)
                        i1.info(f"Major: {student_records.iloc[0]['Major']}")
                        i2.info(f"Campus: {student_records.iloc[0]['Campus']}")
                        
                        if file_ext == '.json':
                            gpa_df = logic.compute_student_term_gpa(student_records)
                            if not gpa_df.empty:
                                current_gpa = gpa_df.iloc[-1]['Term_GPA']
                                i3.metric("Current Term GPA", current_gpa)
                            
                            st.markdown("#### Course History")
                            st.dataframe(student_records[['Course_ID', 'Course_Name', 'Grade', 'Credits', 'Academic_Term']], use_container_width=True)
                        else:
                            i3.metric("GPA", student_records.iloc[0]['GPA'])
                    else:
                        st.error("Student not found.")

            #  DATA & LOGS 
            with tab4:
                col_d1, col_d2 = st.columns(2)
                
                with col_d1:
                    st.subheader("Clean Data (Processed)")
                    st.dataframe(clean_df, use_container_width=True)
                    csv_clean = clean_df.to_csv(index=False).encode('utf-8')
                    st.download_button("Download Clean Data", csv_clean, "clean_data.csv", "text/csv")
                
                with col_d2:
                    st.subheader("Error Log")
                    if error_list:
                        error_df_display = pd.DataFrame(error_list)
                        st.dataframe(error_df_display, use_container_width=True)
                        csv_error = error_df_display.to_csv(index=False).encode('utf-8')
                        st.download_button("Download Error Log", csv_error, "error_log.csv", "text/csv")
                    else:
                        st.success("No errors found in the file! Good job.")

        else:
            st.error(f"Error reading file format: {file_ext}")
            
    except Exception as e:
        st.error(f"Critical error occurred during processing: {e}")
    finally:
        
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

else:
    
    st.markdown("### 👈 Please upload a file in the sidebar to start.")
    st.image("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTDx-0JY4wXOSLKvsJfO-mq2eNN_YcT4IBrpA&s", width=400)