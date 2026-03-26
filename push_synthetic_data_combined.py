import os
import requests
from faker import Faker
from dotenv import load_dotenv

# Load credentials from .env file
load_dotenv()

BASE_URL = os.getenv("OPENEMR_BASE_URL", "http://localhost:8888")
SITE = os.getenv("SITE", "default")
FHIR_URL = f"{BASE_URL}/apis/{SITE}/fhir"
TOKEN_URL = f"{BASE_URL}/oauth2/{SITE}/token"

CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
USERNAME = os.getenv("USERNAME", "admin")
PASSWORD = os.getenv("PASSWORD", "Admin1")

if not CLIENT_ID or not CLIENT_SECRET:
    raise ValueError("CLIENT_ID and CLIENT_SECRET not set. Please run register_app.py first.")

fake = Faker()

def get_access_token():
    print(f"Requesting token for user '{USERNAME}'...")
    
    payload = {
        "grant_type": "password",
        "client_id": CLIENT_ID,  # Needed in body due to OpenEMR bug
        "username": USERNAME,
        "password": PASSWORD,
        "user_role": "users",
        # Combining scopes for Patient and Practitioner
        "scope": "openid api:fhir user/Patient.write user/Patient.read user/Practitioner.write user/Practitioner.read"
    }
    
    auth = (CLIENT_ID, CLIENT_SECRET)
    response = requests.post(TOKEN_URL, data=payload, auth=auth, verify=False)
    
    if response.status_code == 200:
        return response.json().get("access_token")
    else:
        print(f"Failed to get token: {response.status_code}")
        print(response.text)
        return None

def generate_fhir_patient():
    """Generates a single synthetic Patient."""
    gender = fake.random_element(["male", "female"])
    first_name = fake.first_name_male() if gender == "male" else fake.first_name_female()
    
    return {
        "resourceType": "Patient",
        "name": [
            {
                "family": fake.last_name(),
                "given": [first_name],
                "use": "official"
            }
        ],
        "gender": gender,
        "birthDate": fake.date_of_birth(minimum_age=0, maximum_age=100).isoformat(),
        "address": [
            {
                "line": [fake.street_address()],
                "city": fake.city(),
                "state": fake.state_abbr(),
                "postalCode": fake.postcode()
            }
        ]
    }

def generate_fhir_practitioner():
    """Generates a single synthetic Practitioner (Doctor/Nurse)."""
    gender = fake.random_element(["male", "female"])
    role = fake.random_element(["Doctor", "Nurse"])
    first_name = fake.first_name_male() if gender == "male" else fake.first_name_female()
    
    return {
        "resourceType": "Practitioner",
        "identifier": [
            {
                "system": "http://hl7.org/fhir/sid/us-npi",
                "value": str(fake.unique.random_int(min=1000000000, max=9999999999))
            }
        ],
        "name": [
            {
                "use": "official",
                "family": fake.last_name(),
                "given": [first_name],
                "prefix": ["Dr."] if role == "Doctor" else ["Nurse"]
            }
        ],
        "telecom": [
            {
                "system": "phone",
                "value": fake.phone_number(),
                "use": "work"
            },
            {
                "system": "email",
                "value": fake.company_email(),
                "use": "work"
            }
        ],
        "address": [
            {
                "use": "work",
                "line": [fake.street_address()],
                "city": fake.city(),
                "state": fake.state_abbr(),
                "postalCode": fake.zipcode(),
                "country": "US"
            }
        ],
        "gender": gender,
        "birthDate": fake.date_of_birth(minimum_age=25, maximum_age=65).strftime('%Y-%m-%d'),
        "active": True
    }

def _push_single_resource(url, headers, resource_type, data, index, total):
    """Helper worker function to push a single resource concurrently."""
    try:
        response = requests.post(url, headers=headers, json=data, verify=False, timeout=10)
        
        if response.status_code in [200, 201]:
            try:
                resource_id = response.json().get('id', 'unknown')
            except ValueError:
                resource_id = 'unknown (no ID returned)'
                
            name_data = data['name'][0]
            prefix = name_data.get('prefix', [''])[0] + ' ' if 'prefix' in name_data else ''
            first = name_data['given'][0]
            last = name_data['family']
            full_name = f"{prefix}{first} {last}".strip()
            
            return True, f"[{index}/{total}] ✅ Created {resource_type} ID: {resource_id} ({full_name})"
        else:
            return False, f"[{index}/{total}] ❌ Failed to create {resource_type}: HTTP {response.status_code}\n{response.text}"
            
    except requests.exceptions.RequestException as e:
        # Catch network drops, timeouts, and dropped connections caused by rate/bandwidth limits
        return False, f"[{index}/{total}] ⚠️ Network Stutter/Timeout dropped connection: {str(e)}"

def push_resources(token, resource_type, generate_func, count):
    """Pushes a specified number of generated FHIR resources sequentially to OpenEMR."""
    print(f"\nPushing {count} {resource_type}(s) to OpenEMR sequentially...")
    url = f"{FHIR_URL}/{resource_type}"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/fhir+json",
        "Accept": "application/fhir+json"
    }
    
    success_count = 0
    failure_count = 0
    
    # Pre-generate all the Faker data locally first
    resources_data = [generate_func() for _ in range(count)]
    
    # Send them one by one
    for i, data in enumerate(resources_data, 1):
        success, message = _push_single_resource(url, headers, resource_type, data, i, count)
        print(message)
        if success:
            success_count += 1
        else:
            failure_count += 1
            
    print(f"-> {resource_type} Push Complete! Success: {success_count}, Failed: {failure_count}")

if __name__ == "__main__":
    access_token = get_access_token()
    
    if access_token:
        # Push 5 Practitioners (Staff) sequentially
        push_resources(access_token, "Practitioner", generate_fhir_practitioner, count=5)
        
        # Push 20 Patients sequentially
        push_resources(access_token, "Patient", generate_fhir_patient, count=20)
        
        print("\n🎉 All synthetic data pushed successfully!")
