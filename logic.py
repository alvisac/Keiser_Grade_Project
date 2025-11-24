import sys
import os
import pandas as pd
import numpy as np

# ==============================================================================
# - Backend logic for Data Processing & Validation
# ==============================================================================

# 1. CONSTANTS
GRADE_TO_POINTS = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
PASSING_GRADES = {"A", "B", "C", "D"}


JSON_COL_MAP = {
    'Student_ID': 'Student_ID',
    'Student_Name': 'Student_Name',
    'Major': 'Major',
    'Campus': 'Campus',
    'Course_ID': 'Course_ID',
    'Course_Name': 'Course_Name',
    'Department': 'Department',
    'Professor_ID': 'Professor_ID',
    'Professor_Name': 'Professor_Name',
    'Academic_Term': 'Academic_Term',
    'Credits': 'Credits',
    'Grade': 'Grade'
}

CSV_COL_MAP = {
    'Student_ID': 'Student_ID',
    'Academic_Term': 'Academic_Term',
    'GPA': 'GPA',
    'Student_Name': 'Student_Name',
    'Major': 'Major',
    'Campus': 'Campus'
}

# date proccesing

def read_and_prepare_data(filepath):
    """Reads the file (JSON or CSV) and standardizes column names."""
    file_ext = os.path.splitext(filepath)[1].lower()
    df = pd.DataFrame()
    col_map = {}

    try:
        if file_ext == '.json':
            df = pd.read_json(filepath)
            col_map = JSON_COL_MAP
        elif file_ext == '.csv':
            df = pd.read_csv(filepath)
            col_map = CSV_COL_MAP
        else:
            return None, {}, "Unsupported format. Please use JSON or CSV."

        
        df.columns = [col_map.get(col, col) for col in df.columns]

    except Exception as e:
        return None, {}, f"Error reading file: {str(e)}"

    # Clean whitespace from all text columns
    for col in df.select_dtypes(include=['object']).columns:
        df[col] = df[col].astype(str).str.strip()

    return df, col_map, file_ext

def validate_dataframe(df, file_ext):
    """
    Validates data rules and classifies specific errors per row.
    Returns clean dataframe and a list of specific errors.
    """
    error_list = []
    
    if file_ext == '.json':
        
        df['Credits'] = pd.to_numeric(df['Credits'], errors='coerce')
        
        #  Identify Valid Rows 
        valid_credits = (df['Credits'] >= 1) & (df['Credits'] <= 5)
        valid_grade = df['Grade'].astype(str).str.upper().isin(GRADE_TO_POINTS.keys())
        valid_id = df['Student_ID'].astype(str).str.startswith('S')

        
        clean_mask = valid_credits & valid_grade & valid_id
        
        
        clean_df = df[clean_mask].copy()
        
        # Calculate Grade Points for valid rows
        grade_map = {k: v for k, v in GRADE_TO_POINTS.items()}
        clean_df['Grade_Points'] = clean_df['Grade'].str.upper().map(grade_map).astype(int)

        #  Classify Errors for the Log 
        bad_rows = df[~clean_mask]
        
        for index, row in bad_rows.iterrows():
            error_reasons = []
            
            
            if not str(row['Student_ID']).startswith('S'):
                error_reasons.append("Invalid ID format (must start with 'S')")
            
            
            c = row['Credits']
            if pd.isna(c) or not (1 <= c <= 5):
                error_reasons.append(f"Credits out of range (expected 1-5, got {c})")
                
            
            g = str(row['Grade']).upper()
            if g not in GRADE_TO_POINTS:
                error_reasons.append(f"Invalid Grade (expected A-F, got '{row['Grade']}')")
            
            
            full_error_msg = "; ".join(error_reasons)
            
            # Append to log
            error_list.append({'Row': index, 'Error': full_error_msg, 'Data': row.to_dict()})

    elif file_ext == '.csv':
        # Validation logic for simple CSV 
        df['GPA'] = pd.to_numeric(df['GPA'], errors='coerce')
        clean_mask = df['GPA'].notna() & (df['GPA'] >= 0) & (df['GPA'] <= 4)
        
        bad_rows = df[~clean_mask]
        for index, row in bad_rows.iterrows():
            error_list.append({'Row': index, 'Error': "Invalid GPA (must be 0-4)", 'Data': row.to_dict()})

        clean_df = df[clean_mask].copy()

    else:
        clean_df = df.copy()

    return clean_df, error_list

#  mathematical statistical calculation

def compute_student_term_gpa(clean_df):
    """Calculates GPA grouped by Student and Term."""
    if clean_df.empty or 'Grade_Points' not in clean_df.columns:
        return pd.DataFrame()

    # Quality Points 
    clean_df['Quality_Points'] = clean_df['Grade_Points'] * clean_df['Credits']

    term_gpa_df = clean_df.groupby(['Student_ID', 'Student_Name', 'Academic_Term', 'Major', 'Campus']).agg(
        Total_Quality_Points=('Quality_Points', 'sum'),
        Total_Credits=('Credits', 'sum')
    ).reset_index()

    # GPA Formula
    term_gpa_df['Term_GPA'] = np.where(
        term_gpa_df['Total_Credits'] > 0,
        term_gpa_df['Total_Quality_Points'] / term_gpa_df['Total_Credits'],
        0.0
    )
    term_gpa_df['Term_GPA'] = term_gpa_df['Term_GPA'].round(2)
    
    return term_gpa_df

def build_course_stats(valid_rows):
    """Generates aggregate statistics by Course (Enrollment, Pass Rate, Avg GPA)."""
    if 'Course_ID' not in valid_rows.columns:
        return pd.DataFrame()

    valid_rows['Quality_Points'] = valid_rows['Grade_Points'] * valid_rows['Credits']

    course_stats = valid_rows.groupby(['Course_ID', 'Department', 'Course_Name']).agg(
        Enrollment=('Course_ID', 'size'),
        TotalQualityPoints=('Quality_Points', 'sum'),
        TotalCredits=('Credits', 'sum'),
        HighestPoint=('Grade_Points', 'max'),
        LowestPoint=('Grade_Points', 'min')
    ).reset_index()

    # Weighted Average for Course GPA
    course_stats['Average_GPA'] = (course_stats['TotalQualityPoints'] / course_stats['TotalCredits']).round(2)
    
    
    point_to_grade = {v: k for k, v in GRADE_TO_POINTS.items()}
    course_stats['Highest_Grade'] = course_stats['HighestPoint'].map(point_to_grade)
    course_stats['Lowest_Grade'] = course_stats['LowestPoint'].map(point_to_grade)

    # Calculate Pass Rate %
    valid_rows['is_pass'] = valid_rows['Grade'].str.upper().isin(PASSING_GRADES)
    pass_counts = valid_rows.groupby('Course_ID')['is_pass'].mean() * 100
    course_stats['Pass_Rate'] = course_stats['Course_ID'].map(pass_counts).round(1)

    return course_stats

def compute_leaderboard(clean_df, group_by_col):
    """Generates a leaderboard of students by Cumulative GPA."""
    if clean_df.empty or 'Grade_Points' not in clean_df.columns:
        return pd.DataFrame()

    clean_df['Quality_Points'] = clean_df['Grade_Points'] * clean_df['Credits']

    grp_cols = ['Student_ID', 'Student_Name', 'Major', 'Campus']
    
    summary = clean_df.groupby(grp_cols).agg(
        Total_QP=('Quality_Points', 'sum'),
        Total_Credits=('Credits', 'sum')
    ).reset_index()

    summary['Cumulative_GPA'] = np.where(
        summary['Total_Credits'] > 0,
        summary['Total_QP'] / summary['Total_Credits'],
        0.0
    )
    summary['Cumulative_GPA'] = summary['Cumulative_GPA'].round(2)
    
    return summary.sort_values(by='Cumulative_GPA', ascending=False)