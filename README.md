# CyberLabs Synthetic Healthcare Data Automation

This repository contains the automation scripts developed during the CyberLabs Research Internship to securely inject realistic synthetic patient and staff data into an OpenEMR deployment over a Kubernetes SSH tunnel.

## Architectural Note (The "SMART on FHIR" Bypass)
To bypass the asymmetric cryptographic constraints of standard SMART on FHIR bulk data specifications, this architecture leverages OpenEMR's **Password Grant** mechanism (Symmetric Authentication) alongside a headless private OAuth2 client type. 

## Setup Instructions

1. **Establish the Tunnel**
   Execute `connect_hospital_with_setup.sh` to forward the remote AWS OpenEMR instance to `localhost:8888`.

2. **Register the App**
   Run `python register_app.py` to automatically register the headless client with OpenEMR and generate your `CLIENT_ID` and `CLIENT_SECRET` (it will save them automatically into a `.env` file).

3. **Inject Data**
   Run `python push_synthetic_data_combined.py` to utilize `Faker` to generate FHIR-compliant patient profiles and securely POST them into the active database.

> *Note: For security reasons, the generated `.env` file holding your active OAuth tokens should never be committed to source control. See `.env.example`.*
