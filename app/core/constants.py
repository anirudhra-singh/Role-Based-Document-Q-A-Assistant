ROLES = ("employee", "manager", "hr", "executive", "admin")

CATEGORIES = ("public", "department", "hr_confidential", "executive")

DOCUMENT_STATUSES = ("pending", "ready", "failed")

# roles who read each category
CATEGORY_BASE_ROLES = {
    "public": ROLES,
    "department": ("executive", "admin"),
    "hr_confidential": ("hr", "executive"),
    "executive": ("executive",),
}

UPLOAD_ROLES = ("admin", "hr")

REFUSAL_MESSAGE = "I couldn't find that information in the documents you have access to."