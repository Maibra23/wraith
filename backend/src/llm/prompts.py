# Prompt templates
# TODO: Implement prompt templates

CORRECTION_PROMPT_TEMPLATE = """
Your previous response was not valid JSON.

ERROR: {error_message}

PREVIOUS RESPONSE:
{previous_response}

Please provide the response again as VALID JSON with no markdown formatting, no code blocks, and no explanation. Just the JSON object.
"""