"""
The five attack types, the red-flag categories valid for each, and the
fields every generated scenario must contain. This is the shared contract
between the Attacker (writes scenarios), the Validator (checks them), the
Grader (scores answers) and the templates (render them).
"""

SCENARIO_TYPES = {
    "EMAIL": {
        "id": "email",
        "label": "Email Phishing",
        "red_flag_categories": [
            "domain_mismatch", "urgency_language", "generic_greeting",
            "suspicious_link", "suspicious_attachment", "spelling_grammar",
        ],
        "required_fields": ["sender_name", "sender_email", "subject", "body",
                            "display_link_text", "actual_link_url"],
        "optional_fields": ["reply_to", "attachment_name", "headers"],
        "content_fields": (
            "sender_name, sender_email, reply_to, subject, body (use \\n for line breaks), "
            "display_link_text, actual_link_url, attachment_name (empty string if none), "
            "headers {return_path, received_from, spf, dkim, dmarc}"
        ),
    },
    "VOICE": {
        "id": "voice_transcript",
        "label": "Voice-Based Phishing (Vishing)",
        "red_flag_categories": [
            "caller_authority_claim", "urgency_pressure", "request_for_sensitive_info",
            "unusual_payment_request", "refusal_to_verify_identity",
        ],
        "required_fields": ["caller_claimed_identity", "caller_number",
                            "claimed_reason_for_call", "transcript"],
        "optional_fields": ["caller_id_label"],
        "content_fields": (
            "caller_claimed_identity, caller_number, caller_id_label, "
            "claimed_reason_for_call, transcript (array of {speaker, line}; "
            "speakers are the caller's name and 'You')"
        ),
    },
    "DEEPFAKE_SIM": {
        "id": "deepfake_sim",
        "label": "Deepfake Video/Voice Simulation",
        "red_flag_categories": [
            "unnatural_request", "avoids_video_verification", "poor_connection_excuse",
            "urgency_pressure", "inconsistent_detail",
        ],
        "required_fields": ["caller_claimed_identity", "video_call_context",
                            "transcript", "stated_excuse_for_video_quality"],
        "optional_fields": ["platform"],
        "content_fields": (
            "caller_claimed_identity, platform, video_call_context, "
            "transcript (array of {speaker, line}; speakers are the caller's name and 'You'), "
            "stated_excuse_for_video_quality"
        ),
    },
    "QR_CODE": {
        "id": "qr_code",
        "label": "QR Code Phishing",
        "red_flag_categories": [
            "destination_url_mismatch", "no_context_for_scan",
            "urgency_language", "shortened_or_obfuscated_link",
        ],
        "required_fields": ["cover_story", "claimed_destination", "actual_destination_url"],
        "optional_fields": ["placement"],
        "content_fields": (
            "cover_story, placement (where the code was found), "
            "claimed_destination, actual_destination_url"
        ),
    },
    "SOCIAL_MEDIA": {
        "id": "social_media",
        "label": "Angler / Social Media Phishing",
        "red_flag_categories": [
            "fake_support_account", "unsolicited_dm", "request_for_credentials",
            "off_platform_link", "impersonation_of_brand",
        ],
        "required_fields": ["platform", "sender_account_name", "sender_account_handle",
                            "message_text", "claimed_brand"],
        "optional_fields": ["account_age", "followers", "verified", "link_text", "actual_link_url"],
        "content_fields": (
            "platform, sender_account_name, sender_account_handle, account_age (e.g. '3 weeks'), "
            "followers (number), verified (true/false), message_text, claimed_brand, "
            "link_text, actual_link_url"
        ),
    },
}

REQUIRED_TYPES_FOR_CERTIFICATE = ["email", "voice_transcript", "deepfake_sim", "qr_code", "social_media"]

TYPE_BY_ID = {v["id"]: v for v in SCENARIO_TYPES.values()}
KEY_BY_ID = {v["id"]: k for k, v in SCENARIO_TYPES.items()}

TYPE_SHORT = {
    "email": "Email", "voice_transcript": "Voice", "deepfake_sim": "Deepfake",
    "qr_code": "QR code", "social_media": "Social",
}

DIFFICULTY_NOTES = {
    1: "Easy: two or three clear, classic red flags. A careful beginner can spot them.",
    2: "Medium: polished writing and a believable context; flags are subtler and mixed with normal details.",
    3: "Hard: highly targeted and convincing; only one or two flags are obvious, the rest need careful inspection.",
}

CATEGORY_LABELS = {
    "domain_mismatch": "Sender domain doesn't match the real organization",
    "urgency_language": "Uses urgent or threatening language to rush you",
    "generic_greeting": "Uses a generic greeting instead of your real name",
    "suspicious_link": "Link text doesn't match its real destination",
    "suspicious_attachment": "Unexpected or unusual attachment",
    "spelling_grammar": "Noticeable spelling or grammar mistakes",
    "caller_authority_claim": "Caller claims authority without proof",
    "urgency_pressure": "Pressures you to act immediately",
    "request_for_sensitive_info": "Asks for sensitive information over the phone",
    "unusual_payment_request": "Requests an unusual or urgent payment",
    "refusal_to_verify_identity": "Refuses to let you verify their identity independently",
    "unnatural_request": "Makes an unusual or out-of-character request",
    "avoids_video_verification": "Avoids clear video or audio verification",
    "poor_connection_excuse": "Uses a poor connection as an excuse to avoid scrutiny",
    "inconsistent_detail": "Contains a detail inconsistent with what you'd expect",
    "destination_url_mismatch": "QR code destination doesn't match what's claimed",
    "no_context_for_scan": "No clear, trustworthy context for why you'd scan this",
    "shortened_or_obfuscated_link": "Uses a shortened or obscured link",
    "fake_support_account": "Account impersonates official support",
    "unsolicited_dm": "Unsolicited direct message from an unknown account",
    "request_for_credentials": "Asks you to enter credentials via a link",
    "off_platform_link": "Pushes you to a link outside the official platform",
    "impersonation_of_brand": "Impersonates a real brand's identity",
}


def categories_for(type_id: str) -> list[str]:
    return list(TYPE_BY_ID[type_id]["red_flag_categories"])


def label_for(category: str) -> str:
    return CATEGORY_LABELS.get(category, category.replace("_", " ").capitalize())


# Personas are chosen from this fixed list, never typed free-form, so user text
# can never be injected into the model prompt through the persona field.
PERSONAS = {
    "general": "General employee at a mid-size company",
    "student": "University student",
    "finance": "Accounts payable clerk in a finance team",
    "healthcare": "Administrative staff member at a hospital",
    "it": "IT support technician",
    "manager": "Department manager with approval authority",
    "remote": "Remote freelancer working with international clients",
}
DEFAULT_PERSONA = "general"
