"""Stable IDs for the model and backend. The first entry is the group-wide type.

Use the broad type only when a report does not specify individual fields or when
it explicitly covers the whole group. The fallback type uses a source phrase.
"""

GROUPS = {
    "credentials": ("Credentials", """
        credentials_general passwords usernames account_ids password_hints
        security_questions security_answers login_pins previous_passwords
    """),
    "authentication": ("Authentication and account recovery", """
        authentication_general one_time_codes mfa_seeds backup_codes
        password_reset_links recovery_keys session_tokens session_cookies
        oauth_access_tokens oauth_refresh_tokens passkey_records
        authentication_logs trusted_devices
    """),
    "contact": ("Contact information", """
        contact_general email_addresses phone_numbers postal_addresses
        emergency_contacts fax_numbers secondary_contacts
    """),
    "identity": ("Personal identity", """
        identity_general names aliases dates_of_birth age place_of_birth
        nationality citizenship signatures photos gender pronouns physical_descriptions
        marital_status
    """),
    "government": ("Government identifiers and documents", """
        government_general national_id_numbers social_insurance_numbers
        social_security_numbers passports drivers_licenses tax_identifiers
        residence_permits visa_records military_ids voter_ids birth_certificates
        state_ids government_benefits_ids
    """),
    "financial": ("Banking and financial records", """
        financial_general bank_account_numbers routing_numbers iban swift_codes
        bank_statements transaction_history account_balances credit_scores
        credit_reports loan_records mortgage_records investment_records
        tax_returns income assets_and_liabilities cryptocurrency_addresses
        cryptocurrency_transactions
    """),
    "payments": ("Payments and cards", """
        payments_general payment_card_numbers partial_card_numbers card_expiry_dates
        card_security_codes card_pins cardholder_names payment_tokens
        billing_addresses payment_history digital_wallet_ids merchant_ids
    """),
    "health": ("Health and medical information", """
        health_general patient_ids medical_record_numbers health_card_numbers
        diagnoses medications prescriptions treatment_records test_results
        medical_images appointments provider_names mental_health_records
        reproductive_health disability_information vaccination_records
        clinical_notes substance_use_records vital_signs fitness_activity
    """),
    "insurance": ("Insurance and claims", """
        insurance_general policy_numbers insurance_member_ids policy_details
        claims claims_history beneficiary_records premiums
    """),
    "biometrics": ("Biometrics and genetics", """
        biometrics_general fingerprints face_templates iris_scans voiceprints
        palm_scans behavioral_biometrics genetic_data dna_profiles ancestry_results
    """),
    "sensitive": ("Sensitive personal attributes", """
        sensitive_general racial_ethnic_origin religion political_views
        union_membership sexual_orientation gender_identity immigration_status
        veteran_status
    """),
    "family": ("Family, dependants and minors", """
        family_general family_relationships dependent_details guardian_information
        children_records custody_records household_members adoption_records
    """),
    "education": ("Education", """
        education_general student_ids enrollment_records academic_transcripts
        grades attendance_records disciplinary_records education_accommodations
        financial_aid applications_for_admission
    """),
    "employment": ("Employment and payroll", """
        employment_general employee_ids employer_names job_titles work_locations
        employment_history salaries payroll_records benefits resumes recruiting_records
        performance_reviews background_checks time_sheets employee_discipline
    """),
    "location": ("Location and movement", """
        location_general precise_coordinates approximate_locations location_history
        check_ins geofences access_badge_logs
    """),
    "travel": ("Travel and vehicles", """
        travel_general itineraries booking_references boarding_passes
        frequent_flyer_numbers travel_history license_plates vehicle_ids
        vehicle_telemetry transit_records
    """),
    "communications": ("Private communications", """
        communications_general private_messages email_contents sms_contents
        email_subjects call_logs call_recordings contact_lists chat_attachments
        communications_metadata meeting_transcripts voicemail
    """),
    "content": ("User files and stored content", """
        content_general documents file_names file_metadata stored_images
        videos audio_files notes calendars cloud_backups drafts shared_links
        ai_prompts ai_conversations
    """),
    "social": ("Profiles and social activity", """
        social_general profile_details social_media_handles social_connections
        private_posts group_membership reactions comments user_preferences
        relationship_preferences
    """),
    "devices": ("Devices and network identifiers", """
        devices_general ip_addresses mac_addresses device_ids device_serial_numbers
        advertising_ids imei sim_identifiers browser_fingerprints user_agents
        hostnames operating_systems network_identifiers
    """),
    "online": ("Online behavior and tracking", """
        online_general tracking_cookies browsing_history search_history
        visited_urls clickstream app_usage advertising_profiles analytics_events
        purchase_intent website_activity
    """),
    "commerce": ("Customer and purchase records", """
        commerce_general customer_ids order_history order_numbers shopping_carts
        purchase_details invoices receipts shipping_addresses shipment_tracking
        loyalty_numbers rewards_balances subscriptions returns support_tickets
        account_status warranty_claims
    """),
    "legal": ("Legal and public service records", """
        legal_general case_numbers court_records criminal_history
        legal_correspondence investigation_records witness_statements
        benefits_records complaints
    """),
    "physical_security": ("Physical access and surveillance", """
        physical_security_general badge_ids building_access_codes door_keys
        surveillance_footage visitor_logs alarm_details floor_plans
    """),
    "secrets": ("Developer and service secrets", """
        secrets_general api_keys private_keys signing_keys encryption_keys
        service_account_secrets database_credentials webhook_secrets
        personal_access_tokens cloud_credentials client_secrets wallet_seed_phrases
        configuration_secrets
    """),
    "infrastructure": ("Infrastructure and software", """
        infrastructure_general source_code repositories configuration_files
        infrastructure_diagrams network_topology internal_urls server_logs
        audit_logs databases backup_archives system_images build_artifacts
        security_findings certificates
    """),
    "business": ("Business and commercial information", """
        business_general customer_lists supplier_records business_contracts
        pricing_information sales_data business_financials company_strategy
        trade_secrets product_designs research_data internal_documents
        internal_correspondence project_plans
    """),
    "ai_systems": ("AI and machine learning assets", """
        ai_systems_general model_weights training_data evaluation_data
        embeddings system_prompts model_outputs
    """),
    "unmapped": ("Other explicitly named data", "other"),
}

# Distinct meanings without a V5 severity assignment. Keep the evidence,
# but do not substitute a related field's score or publish a partial report.
REVIEW_ONLY = frozenset({"website_activity", "warranty_claims"})

TYPES = {key: tuple(tokens.split()) for key, (_, tokens) in GROUPS.items()}
OWNER = {field: key for key, fields in TYPES.items() for field in fields}
if len(OWNER) != sum(map(len, TYPES.values())):
    raise RuntimeError('A data type is assigned to more than one category')

SPECIAL = {
    'iban':'IBAN', 'swift_codes':'SWIFT codes', 'sms_contents':'SMS contents',
    'imei':'IMEI', 'sim_identifiers':'SIM identifiers', 'ip_addresses':'IP addresses',
    'mac_addresses':'MAC addresses', 'dna_profiles':'DNA profiles',
    'mfa_seeds':'MFA seeds', 'api_keys':'API keys', 'login_pins':'Login PINs',
    'card_pins':'Card PINs', 'oauth_access_tokens':'OAuth access tokens',
    'oauth_refresh_tokens':'OAuth refresh tokens', 'internal_urls':'Internal URLs',
    'visited_urls':'Visited URLs', 'ai_prompts':'AI prompts',
    'ai_conversations':'AI conversations', 'national_id_numbers':'National ID numbers',
}


def label(field):
    if field.endswith('_general'):
        return GROUPS[OWNER[field]][0] + ' (general)'
    return SPECIAL.get(field, field.replace('_', ' ').capitalize().replace(' ids', ' IDs'))


def catalog():
    return {key: {'label': title, 'types': {f: label(f) for f in TYPES[key]}}
            for key, (title, _) in GROUPS.items()}
