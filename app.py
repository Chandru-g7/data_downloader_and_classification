import requests
import csv
import time
from datetime import datetime, timedelta
import os
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import SVC
from sklearn.preprocessing import LabelEncoder
from sklearn.pipeline import Pipeline

# Constants
APP_ID = "c8890522"
APP_KEY = "1c1bbcfaf86750331a3148316b53d70f"
BASE_URL = "https://api.adzuna.com/v1/api/jobs/in/search/"
FULL_DESC_URL = "https://api.adzuna.com/v1/api/jobs/in/"
RESULTS_PER_PAGE = 50
MAX_PAGES = 3
SAVE_FOLDER = "downloads"
RESULT_FOLDER = "classified_results"

# Template GitHub links
TEMPLATE_LINKS = {
    "Product Designer": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Product_Designer_Job_Descriptions.xlsx",
    "Domain Expert": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Domain_Expert_VnV_Job_Descriptions.xlsx",
    "PCB Designer": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_PCB_Design_Engineer_Job_Descriptions.xlsx",
    "Integration Engineer": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Product_Integration_Job_Descriptions.xlsx",
    "Procurement Specialist": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Procurement_Specialist_Job_Descriptions.xlsx",
    "Mechanical Designer": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Mechanical_Designer_Job_Descriptions.xlsx",
    "Product Manager": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Product_Manager_Job_Descriptions.xlsx",
    "Firmware Developer": "https://github.com/Chandru-g7/data/raw/main/Template_data/Elaborated_Firmware_Software_Developer_Job_Descriptions.xlsx"
}

# Create folders
os.makedirs(SAVE_FOLDER, exist_ok=True)
os.makedirs(RESULT_FOLDER, exist_ok=True)

# Role map
role_map = {
    "Product Designer": ["Product Designer", "Product Development Engineer", "Product Definition Engineer", "Product Architect (Embedded Systems)", "System Design Engineer", "Functional Block Owner (in large teams)"],
    "Domain Expert": ["Product V&V Engineer", "Application Domain Specialist", "Functional Validation Engineer", "Product Requirement Analyst", "System Behavior Analyst", "Domain Expert", "V&V Engineer (Product Development)", "V&V Engineer", "Field Test Engineer"],
    "PCB Designer": ["PCB Design Engineer", "PCB Layout Engineer", "Hardware Design Engineer (Layout)", "Signal Integrity Engineer", "Board Design Specialist", "Electronics Design Engineer", "Hardware Engineer - Signal Integrity", "Junior PCB Layout Engineer", "Mechanical Design Engineer - Enclosure", "Power Systems Engineer", "Quality and Reliability Engineer", "R&D Electronics Engineer", "Verification and Validation Engineer", "Wiring Harness Design Engineer"],
    "Integration Engineer": ["System Integration Engineer", "Product Integration Specialist", "Embedded Integration Engineer", "Electro-Mechanical Integration Engineer", "Hardware Integration Engineer", "Electronic Product Integration Engineer", "Electronic Product Integration Technician", "Integration Engineer", "Digital Electronics Engineer", "Engineering Compliance Officer", "Hardware Validation Engineer", "Lead Integration Engineer", "Systems Integration Engineer", "Test Engineer - EMI/EMC"],
    "Procurement Specialist": ["Procurement Engineer", "Sourcing Specialist", "Strategic Buyer – Electronics", "Component Procurement Executive", "Supply Chain Analyst – Electronics", "Procurement Specialist", "Buyer – Electronics Domain", "BOM and Component Analyst", "Component Sourcing Specialist", "Hardware QA Specialist", "System Analyst"],
    "Mechanical Designer": ["Jr. Mechanical Design Engineer", "Enclosure Design Engineer", "Product Mechanical Architect", "Electro-Mechanical CAD Designer", "Thermal and Structural Analyst", "Mechanical Designer for Electro product", "Mechanical Designer for Electronic product", "Mechanical CAD Designer", "Mechanical Designer"],
    "Product Manager": ["Technical Project Coordinator", "Associate Product Manager", "Engineering Product Lead", "Assistant Product Manager", "Product Lifecycle Coordinator", "Product Manager - SaaS", "Product Owner - Automotive", "Project Manager - Embedded Systems", "Technical Program Manager"],
    "Firmware Developer": ["Embedded Firmware Developer", "Embedded Software Engineer", "Application Software Developer (Windows/Linux)", "Software Test Engineer", "Systems Software Integrator", "Firmware Developer", "Embedded Firmware Engineer", "Embedded Software Developer", "Firmware Test Engineer"]
}

def is_core_engineering_job(category, title):
    if not category or not title:
        return False
    cat = category.lower()
    title = title.lower()
    if any(x in cat for x in ["manufacturing", "creative", "art", "production"]):
        return False
    if "design" in cat and "engineering" not in cat:
        return False
    return any(x in cat for x in ["engineering", "engineer", "technical", "electronics", "mechanical", "electrical", "firmware", "hardware", "pcb", "integration", "systems", "embedded", "validation", "verification", "quality", "test"])

def fetch_full_description(job_id):
    try:
        url = f"{FULL_DESC_URL}{job_id}?app_id={APP_ID}&app_key={APP_KEY}&content-type=application/json"
        res = requests.get(url)
        if res.status_code == 200:
            return res.json().get("description", "")
    except:
        pass
    return ""

def geocode_location(location):
    try:
        url = "https://nominatim.openstreetmap.org/search"
        params = {"q": location, "format": "json", "limit": 1}
        res = requests.get(url, params=params, headers={"User-Agent": "job-fetcher-bot"})
        if res.status_code == 200:
            data = res.json()
            if data:
                return data[0]["lat"], data[0]["lon"]
    except:
        pass
    return "", ""

def generate_unique_filename(base_path):
    if not os.path.exists(base_path):
        return base_path
    base, ext = os.path.splitext(base_path)
    counter = 1
    while True:
        new_path = f"{base}({counter}){ext}"
        if not os.path.exists(new_path):
            return new_path
        counter += 1

def fetch_jobs_for_role(role_name, role_keywords, location="India"):
    start_date = datetime.now() - timedelta(days=30)
    all_jobs = [["Title", "Company", "Location", "Created", "Category", "Description", "URL", "Latitude", "Longitude"]]

    for keyword in role_keywords:
        for page in range(1, MAX_PAGES + 1):
            print(f"📡 Fetching: {keyword} | Page {page}")
            url = f"{BASE_URL}{page}?app_id={APP_ID}&app_key={APP_KEY}&what={requests.utils.quote(keyword)}&where={requests.utils.quote(location)}&results_per_page={RESULTS_PER_PAGE}&content-type=application/json"
            res = requests.get(url)
            if res.status_code != 200:
                print("❌ Failed request:", res.status_code)
                continue

            data = res.json()
            for job in data.get("results", []):
                created_date = datetime.strptime(job["created"][:10], "%Y-%m-%d")
                if created_date < start_date:
                    continue
                category = job.get("category", {}).get("label", "")
                title = job.get("title", "")
                if not is_core_engineering_job(category, title):
                    continue
                lat = job.get("latitude")
                lon = job.get("longitude")
                if lat is None or lon is None:
                    lat, lon = geocode_location(job.get("location", {}).get("display_name", "India"))
                full_description = fetch_full_description(job["id"])
                time.sleep(0.5)
                all_jobs.append([
                    title,
                    job.get("company", {}).get("display_name", ""),
                    job.get("location", {}).get("display_name", ""),
                    job.get("created", ""),
                    category,
                    (full_description or job.get("description", "")).replace("\n", " ").replace("\r", " ").replace('"', '""'),
                    job.get("redirect_url", ""),
                    lat,
                    lon
                ])
            time.sleep(1)
    return all_jobs

def classify_and_save(role_name, rows):
    if role_name not in TEMPLATE_LINKS:
        print(f"🚫 No template data for {role_name}, skipping classification.")
        return
    df = pd.DataFrame(rows[1:], columns=rows[0])
    template_url = TEMPLATE_LINKS[role_name]
    template_df = pd.read_excel(template_url)
    if 'Job Description' not in template_df.columns or 'Job Title' not in template_df.columns:
        print(f"⚠️ Invalid template format for {role_name}")
        return

    X_template = template_df['Job Description']
    y_template = template_df['Job Title']

    label_encoder = LabelEncoder()
    y_encoded = label_encoder.fit_transform(y_template)

    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer()),
        ('clf', SVC(kernel='linear', probability=True))
    ])
    pipeline.fit(X_template, y_encoded)

    predictions = pipeline.predict(df['Description'])
    df['BestJobRole'] = label_encoder.inverse_transform(predictions)
    df['mainJOB'] = role_name

    filename = f"{role_name.replace(' ', '_')}_classified_{datetime.now().strftime('%d_%m_%Y')}.csv"
    output_path = generate_unique_filename(os.path.join(RESULT_FOLDER, filename))
    df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"✅ Classified CSV saved: {output_path}")

def run_daily_job():
    for role_name, keywords in role_map.items():
        rows = fetch_jobs_for_role(role_name, keywords)
        if len(rows) > 1:
            classify_and_save(role_name, rows)
        else:
            print(f"⚠️ No jobs found for {role_name}")
        print("----------------------------")

if __name__ == "__main__":
    run_daily_job()
