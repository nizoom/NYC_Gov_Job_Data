import requests
import pandas as pd
import os
from dotenv import load_dotenv
from datetime import timedelta, date, datetime
import json
from dash import Dash, html
import dash_ag_grid as dag
import glob
load_dotenv()

app_token = os.getenv("TOKEN_KEY")

# Request last 3 weeks of data only 

# goes back 3 weeks

max_date = (datetime.now() - timedelta(days=21)).strftime("%Y-%m-%dT%H:%M:%S")


TITLE_KW = [
    'GIS',
    'Spatial',
    'Geospatial',
    'Mapping',
    'Data Scientist',
    'Data Analyst',
    'Urban',
    'Software',
    'Analytics',
    'Research Scientist',
    'Python',
]

HIGH_PRIORITY_AGENCIES = [
    'TECHNOLOGY & INNOVATION',
    'OFFICE OF MANAGEMENT & BUDGET',
    'DEPARTMENT OF CITY PLANNING',
    'DEPARTMENT OF TRANSPORTATION',
    'HOUSING PRESERVATION & DVLPMNT',
    'NYC HOUSING AUTHORITY',
    'OFFICE OF EMERGENCY MANAGEMENT',
    'DEPT OF ENVIRONMENT PROTECTION',
    'DEPT OF DESIGN & CONSTRUCTION',
    'DEPT OF PARKS & RECREATION',
]

MEDIUM_PRIORITY_AGENCIES = [
    'DEPT OF HEALTH/MENTAL HYGIENE',
    'DEPARTMENT OF SANITATION',
    'FINANCIAL INFO SVCS AGENCY',
    'DEPARTMENT OF FINANCE',
    'ADMIN FOR CHILDREN\'S SVCS',
    'TAXI & LIMOUSINE COMMISSION',
    'OFFICE OF THE MAYOR',
    'CAMPAIGN FINANCE BOARD',
    'DEPT OF CITYWIDE ADMIN SVCS',
    'PUBLIC ADVOCATE',
    'DEPARTMENT OF BUILDINGS',
    'DEPARTMENT OF PROBATION',
    'LANDMARKS PRESERVATION COMM',
]

ALL_TARGET_AGENCIES = HIGH_PRIORITY_AGENCIES + MEDIUM_PRIORITY_AGENCIES

MEDIUM_JOB_CATEGORIES = [
    'Engineering, Architecture, & Planning Policy',
]

HIGH_JOB_CATEGORIES = ['Technology, Data & Innovation','Policy, Research & Analysis']


JOB_CATEGORY_TIERS = [
    (HIGH_JOB_CATEGORIES, 'HIGH'),
    (MEDIUM_JOB_CATEGORIES, 'MEDIUM')
]

params = {

        "app_token": app_token,
    }

query = f"""
SELECT 
    job_id,
    agency,
    number_of_positions,
    business_title,
    posting_date,
    post_until,
    full_time_part_time_indicator,
    salary_range_from,
    salary_range_to,
    job_category,
    career_level,
    minimum_qual_requirements,
    preferred_skills,
    to_apply

WHERE
    posting_type = 'External'
    AND
    posting_date > '{max_date}'
ORDER BY posting_date DESC
LIMIT 750
"""
url = "https://data.cityofnewyork.us/api/v3/views/kpav-sd4t/query.json"
response = requests.post(url, params=params, headers={'Content-Type': 'application/json'},json={"query": query.strip()}
)


cleaned = []
for row in response.json():
    clean_row = {}
    for k, v in row.items():
        if not k.startswith(':'):
            clean_row[k] = v
    cleaned.append(clean_row)


df = pd.DataFrame(cleaned)


AGENCY_TIERS = [
    (HIGH_PRIORITY_AGENCIES, 'HIGH'),
    (MEDIUM_PRIORITY_AGENCIES, 'MEDIUM'),
]

def rank_job(row):
    score = 0
    title = row['business_title'].upper()
    priority_title = any(kw.upper() in title for kw in TITLE_KW)
    title_points = 2 if priority_title else 0
    score += title_points

    agency = str(row['agency'].upper())
    agency_priority = 'LOW'  # default
    agency_points = 0
    for agencies, priority in AGENCY_TIERS:
        if any(dept.upper() in agency for dept in agencies):
            agency_priority = priority
            agency_points = 2 if agency_priority == "HIGH" else 1
            break

    category = str(row['job_category'].upper())
    category_priority = 'LOW'
    category_points = 0
    for categories, priority in JOB_CATEGORY_TIERS:
        if any(sector.upper() in category for sector in categories):
            category_priority = priority
            category_points = 2 if category_priority == "HIGH" else 1
            break

    
    score += agency_points + category_points
    return score


df['Job Score'] = df.apply(rank_job, axis=1)


col_rename = {
    'business_title':              'Title',
    'agency':                      'Agency',
    'job_id':                      'Job ID',  
    'posting_date':                'Posted',
    'post_until':                  'Closes',
    'full_time_part_time_indicator': 'FT/PT',
    'number_of_positions':         '# Positions',
    'salary_range_from':           'Salary Min',
    'salary_range_to':             'Salary Max',
    'job_category':                'Category',
    'career_level':                'Level',
    'minimum_qual_requirements':   'Min Quals',
    'preferred_skills':            'Preferred Skills',
    'to_apply':                    'How to Apply',
    
}

df = df.rename(columns=col_rename)

top_jobs = df.sort_values(by="Job Score", ascending=False)

top_jobs['Posted'] = pd.to_datetime(top_jobs['Posted']).dt.strftime('%d-%b-%Y').str.upper()

top_jobs[top_jobs['Job Score'] > 0]

filename = f"{date.today()}"

top_jobs.to_csv(f"data/{filename}.csv", index=False)

def get_latest_csv():
    files = sorted(glob.glob('data/*.csv'))
    return files[-1] if files else None

overrides = {
    "Job ID":       {"width": 50},
    "# Positions":  {"width": 50},
    "FT/PT":        {"width": 50},
}

columnDefs = [
    {"field": col, **overrides.get(col, {})}
    for col in top_jobs.columns
]

app = Dash(external_stylesheets=[dag.themes.BASE, dag.themes.ALPINE])

grid = dag.AgGrid(
    id="most_recent_top_jobs",
    rowData=top_jobs.to_dict("records"),
    columnDefs=columnDefs,
    dashGridOptions={"theme": "legacy", "pagination": True, "paginationPageSize": 20, "enableCellTextSelection": True},
    className="ag-theme-alpine-dark",
    style={"height": "800px"},
    

)

app.layout = html.Div([grid])

if __name__ == "__main__":
    app.run(debug=True)