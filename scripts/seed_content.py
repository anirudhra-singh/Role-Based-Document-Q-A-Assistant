from dataclasses import dataclass

NOTE = ""  # the "fictional" label lives in the README and UI, not in the text we embed


@dataclass(frozen=True)
class SeedDoc:
    title: str
    filename: str
    kind: str  # "pdf" or "docx"
    category: str
    department: str | None
    extra_roles: tuple[str, ...]
    uploader_email: str
    blocks: tuple  # ("h", text) | ("p", text) | ("table", rows) | ("page",)


LEAVE_POLICY = (
    ("p", NOTE),
    ("h", "1. Purpose and scope"),
    ("p", "This policy explains how paid leave works at Company Pvt Ltd. It applies to all full-time employees in every department."),
    ("h", "2. Annual leave"),
    ("p", "Every full-time employee receives 18 days of paid annual leave per calendar year. Leave is credited on 1 January. Employees who join during the year receive 1.5 days for each full month of service."),
    ("page",),
    ("h", "3. Sick leave"),
    ("p", "Employees receive 10 days of paid sick leave per year. A medical certificate is required when the absence is longer than 2 consecutive days."),
    ("h", "4. Carry forward"),
    ("p", "Up to 6 unused annual leave days can be carried forward to the next year. Carried-forward days expire on 31 March."),
    ("h", "5. Parental leave"),
    ("p", "Maternity leave is 26 weeks of paid leave. Paternity leave is 10 working days of paid leave."),
    ("page",),
    ("h", "6. How to apply"),
    ("p", "Apply through the HR portal. Leave longer than 3 days must be requested at least 5 working days in advance. Managers approve or reject a request within 2 working days."),
    ("h", "7. Unpaid leave"),
    ("p", "Up to 30 days of unpaid leave per year can be approved by the manager together with HR."),
    ("h", "8. Public holidays"),
    ("p", "Public holidays are listed in the Holiday List 2026 document and are not deducted from annual leave."),
)

HOLIDAY_LIST = (
    ("p", NOTE),
    ("p", "Company holiday calendar for the year 2026. All dates are fixed for this demo."),
    ("table", [
        ["Date", "Holiday"],
        ["1 January 2026", "New Year's Day"],
        ["26 January 2026", "Republic Day"],
        ["4 March 2026", "Holi"],
        ["12 June 2026", "Company Foundation Day"],
        ["15 August 2026", "Independence Day"],
        ["2 October 2026", "Gandhi Jayanti"],
        ["9 November 2026", "Diwali (observed)"],
        ["25 December 2026", "Christmas Day"],
    ]),
    ("p", "The company observes 8 paid holidays in 2026. Employees may also take 2 optional floating holidays, which their manager must approve. If a holiday falls on a weekend, no extra day off is given."),
)

IT_GUIDE = (
    ("p", NOTE),
    ("h", "1. VPN access"),
    ("p", "Install the company VPN client from the IT portal and sign in with your employee ID and your multi-factor code. The VPN is required to reach internal systems from outside the office."),
    ("h", "2. Password rules"),
    ("p", "Passwords must have at least 14 characters and expire every 90 days. Reset a forgotten password yourself at the password portal. Multi-factor authentication is mandatory for all accounts."),
    ("page",),
    ("h", "3. Raising an IT ticket"),
    ("p", "Raise a ticket in the IT service desk with a short title and a description of the problem. Priority P1 (outage) gets a response within 1 hour, P2 within 4 hours, and P3 within 2 business days."),
    ("h", "4. Laptops and software"),
    ("p", "A broken laptop is replaced within 3 business days. New software needs approval from your manager and then from IT security."),
    ("h", "5. Helpdesk hours"),
    ("p", "The IT helpdesk is open 9:00 to 18:00 IST, Monday to Friday. P1 outages are handled 24 hours a day."),
)

ENGINEERING_HANDBOOK = (
    ("p", NOTE),
    ("h", "1. Branching and pull requests"),
    ("p", "We use trunk-based development with short-lived feature branches named feature/<ticket>-<short-name>. Pull requests should stay under 400 changed lines."),
    ("h", "2. Code review"),
    ("p", "Production services need at least 2 approvals before merging. Authors must not approve their own pull request."),
    ("page",),
    ("h", "3. On-call"),
    ("p", "On-call is a weekly rotation with a primary and a secondary engineer. The handover happens every Monday at 10:00 IST. For a SEV1 incident the on-call engineer must acknowledge within 15 minutes."),
    ("h", "4. Postmortems"),
    ("p", "A written postmortem is due within 5 working days after every SEV1 or SEV2 incident. Postmortems are blameless."),
    ("page",),
    ("h", "5. Releases"),
    ("p", "Deployments to production happen Tuesday to Thursday only. There are no Friday deployments. Risky changes go behind feature flags."),
    ("h", "6. Quality"),
    ("p", "New code should have at least 80 percent test coverage. Our main languages are Python and TypeScript."),
)

FINANCE_HANDBOOK = (
    ("p", NOTE),
    ("h", "1. Expense claims"),
    ("p", "Submit expense claims within 30 days of the expense. Receipts are required for any expense above INR 500. The domestic travel per-diem is INR 2,500."),
    ("page",),
    ("h", "2. Purchase approvals"),
    ("p", "Purchases up to INR 50,000 are approved by the department manager. Purchases from INR 50,001 to INR 500,000 need the Finance Head. Anything above INR 500,000 needs the CFO."),
    ("h", "3. Vendor payments and month-end"),
    ("p", "Vendors are paid on 45-day terms. The month-end books close on the 5th working day of the next month."),
)

HR_SALARY_BANDS = (
    ("p", "CONFIDENTIAL - HR and executives only. " + NOTE),
    ("p", "Annual base salary bands by level, in INR lakh per year."),
    ("table", [
        ["Level", "Title", "Band (INR lakh per year)"],
        ["L1", "Associate Engineer", "4 - 7"],
        ["L2", "Engineer", "7 - 12"],
        ["L3", "Senior Engineer", "12 - 20"],
        ["L4", "Lead Engineer", "20 - 30"],
        ["L5", "Engineering Manager", "28 - 40"],
        ["L6", "Director", "40 - 60"],
    ]),
    ("h", "Bonus targets"),
    ("p", "The annual bonus target is 8 percent of base salary for levels L1 to L3, 12 percent for L4 and L5, and 15 percent for L6."),
    ("h", "Revision cycle"),
    ("p", "Salary revisions take effect every April."),
)

PERFORMANCE_REVIEW = (
    ("p", NOTE),
    ("h", "1. Review cycle"),
    ("p", "Performance is reviewed twice a year. The mid-year check-in is held in October and the annual review in April. Managers submit ratings by 15 April."),
    ("h", "2. Rating scale"),
    ("p", "Ratings use a 5-point scale: 1 Needs improvement, 2 Partially meets, 3 Meets expectations, 4 Exceeds expectations, 5 Outstanding."),
    ("page",),
    ("h", "3. Calibration"),
    ("p", "HR runs calibration meetings after ratings are submitted. As a guideline, no more than 10 percent of a team is rated 5."),
    ("h", "4. Promotions and improvement plans"),
    ("p", "Promotion needs a rating of 4 or higher in two consecutive cycles and at least 12 months in the current level. A performance improvement plan lasts 60 days."),
    ("h", "5. Feedback"),
    ("p", "Managers must hold a feedback conversation within 10 working days after ratings are shared."),
)

CEO_COMPENSATION = (
    ("p", "STRICTLY CONFIDENTIAL - executives only. " + NOTE),
    ("h", "Compensation summary"),
    ("p", "The CEO annual base salary is INR 3.2 crore. The annual performance bonus target is 50 percent of base salary."),
    ("h", "Equity and severance"),
    ("p", "The CEO holds 400,000 stock options that vest over 4 years. The severance term is 12 months of base salary."),
)

PRIYA = "priya@example.com"  # admin
AMIT = "amit@example.com"  # hr

SEED_DOCUMENTS = (
    SeedDoc("Leave Policy", "leave_policy.pdf", "pdf", "public", None, (), PRIYA, LEAVE_POLICY),
    SeedDoc("Holiday List 2026", "holiday_list_2026.docx", "docx", "public", None, (), PRIYA, HOLIDAY_LIST),
    SeedDoc("IT Guide", "it_guide.pdf", "pdf", "public", None, (), PRIYA, IT_GUIDE),
    SeedDoc("Engineering Handbook", "engineering_handbook.pdf", "pdf", "department", "Engineering", (), PRIYA, ENGINEERING_HANDBOOK),
    SeedDoc("Finance Handbook", "finance_handbook.pdf", "pdf", "department", "Finance", (), PRIYA, FINANCE_HANDBOOK),
    SeedDoc("HR Salary Bands", "hr_salary_bands.docx", "docx", "hr_confidential", None, (), AMIT, HR_SALARY_BANDS),
    SeedDoc("Performance Review Policy", "performance_review_policy.pdf", "pdf", "hr_confidential", None, ("manager",), AMIT, PERFORMANCE_REVIEW),
    SeedDoc("CEO Compensation", "ceo_compensation.pdf", "pdf", "executive", None, (), AMIT, CEO_COMPENSATION),
)