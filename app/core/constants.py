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

SMALLTALK_REPLY = (
    "Hello! Ask me a question about the company documents you have access to, "
    "for example about leave, IT help or engineering guides."
)

ACTION_KIND_IT_TICKET = "it_ticket"

TICKET_PROPOSAL_REPLY = (
    "I've drafted an IT ticket for you. Please review it below. "
    "Nothing is created until you confirm."
)