import requests
import json
import os

BASE_URL = "http://localhost:8888"

def register_app():
    print(f"Registering application with OpenEMR at {BASE_URL}...")
    
    payload = {
        "client_name": "Synthetic Data App (Python)",
        "application_type": "private",
        "redirect_uris": [f"{BASE_URL}/callback"],
        "scope": "openid api:fhir user/Patient.write user/Practitioner.write user/Organization.write user/Patient.read user/Observation.read user/Encounter.read user/Condition.read"
    }
    
    try:
        # Make the registration request
        response = requests.post(f"{BASE_URL}/oauth2/default/registration", json=payload)
        response.raise_for_status() # Raise an exception for bad status codes
        
        data = response.json()
        print("Registration Request Successful.")
        
        client_id = data.get('client_id')
        client_secret = data.get('client_secret')
        
        if not client_id or not client_secret:
            print("Failed to extract credentials from response!")
            print(json.dumps(data, indent=2))
            return
            
        # Get directory of the current script to save .env in the same folder
        script_dir = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.join(script_dir, '.env')
        
        # Save to .env file
        env_content = f"""OPENEMR_BASE_URL={BASE_URL}
CLIENT_ID={client_id}
CLIENT_SECRET={client_secret}
USERNAME=admin
PASSWORD=Admin1
SITE=default
"""
        with open(env_path, 'w') as f:
            f.write(env_content)
            
        print("-" * 50)
        print(f"✓ Credentials successfully saved to {env_path}")
        print(f"CLIENT_ID: {client_id}")
        print(f"CLIENT_SECRET: {client_secret}")
        print("\n⚠️  IMPORTANT NEXT STEPS:")
        print("1. Go to Administration > System > API Clients in the Web UI")
        print("2. Find and approve the 'Synthetic Data App (Python)' client")
        print("3. Run: python3 push_synthetic_data_v2.py")
        
    except requests.exceptions.RequestException as e:
        print(f"Network or API Error occurred: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(e.response.text)

if __name__ == "__main__":
    register_app()