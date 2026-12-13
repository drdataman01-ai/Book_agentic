"""Generate the synthetic Alder & Finch policy library and evaluation set.

    python make_data.py

Writes, deterministically:
  data/library/<country>/<slug>-v<N>.txt   60 current policies, plus the
                                           superseded versions of the ten
                                           policies changed in the last month
  data/manifests/policies.jsonl            structured manifest (grounded design)
  data/manifests/sample_files.txt          every file in the bucket (sample design)
  data/directory.json                      the synthetic HR directory
  data/updates/                            a new policy version for Lab step 7
  eval/questions.jsonl                     the 240-question evaluation set

Every policy, employee and number here is invented.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA, EVAL = ROOT / "data", ROOT / "eval"

COUNTRIES = {"UK": "the United Kingdom", "US": "the United States", "DE": "Germany"}

# Each country topic has three facts: (section, sentence with {v}, values by
# country, question asked about it). Facts "a" and "b" feed the 120 country
# questions. Fact "c" is used by the freshness traps and, for some topics,
# by the multi-hop questions.
TOPICS = {
    "LEAVE": ("Annual Leave", "annual-leave", {
        "a": ("2.1", "Full-time employees receive {v} of paid annual leave each year.",
              {"UK": "25 days plus bank holidays", "US": "15 days", "DE": "30 days"},
              "How many days of paid annual leave do I get each year?"),
        "b": ("3.1", "Annual leave requests must be made in the HR portal at least {v} in advance of the leave.",
              {"UK": "two weeks", "US": "ten business days", "DE": "four weeks"},
              "How far in advance must I request annual leave?"),
        "c": ("4.1", "Up to {v} of unused annual leave may be carried over into the next leave year.",
              {"UK": "5 days", "US": "3 days", "DE": "10 days"}, None)}),
    "PARENTAL": ("Parental Leave", "parental-leave", {
        "a": ("2.1", "Birth mothers receive {v} of fully paid maternity leave.",
              {"UK": "26 weeks", "US": "16 weeks", "DE": "14 weeks"},
              "How many weeks of paid maternity leave do birth mothers get?"),
        "b": ("3.1", "Partners receive {v} of fully paid paternity leave after a birth or adoption.",
              {"UK": "4 weeks", "US": "6 weeks", "DE": "2 weeks"},
              "How much paid paternity leave does a partner get?"),
        "c": ("4.1", "Employees returning from parental leave may work a phased return at {v} of their usual hours on full pay for the first four weeks.",
              {"UK": "60%", "US": "70%", "DE": "50%"}, None)}),
    "SICK": ("Sick Pay", "sick-pay", {
        "a": ("2.1", "Employees on sick leave receive full pay for up to {v} in any rolling twelve months.",
              {"UK": "8 weeks", "US": "10 days", "DE": "6 weeks"},
              "How long will I receive full pay while on sick leave?"),
        "b": ("3.1", "A doctor's note is needed for sick leave longer than {v}.",
              {"UK": "7 calendar days", "US": "3 working days", "DE": "3 calendar days"},
              "When do I need a doctor's note for sick leave?"),
        "c": ("4.1", "If you fall sick while on annual leave, the sick days are recorded as sick leave and {v}.",
              {"UK": "the annual leave is restored", "US": "the annual leave is restored",
               "DE": "the annual leave is restored"}, None)}),
    "PENSION": ("Pension", "pension", {
        "a": ("2.1", "The company contributes {v} of base salary to the company pension plan.",
              {"UK": "8%", "US": "up to 6%", "DE": "5%"},
              "How much does the company contribute to my pension?"),
        "b": ("3.1", "Employees are enrolled in the pension plan automatically after {v} of employment.",
              {"UK": "three months", "US": "60 days", "DE": "six months"},
              "When am I enrolled in the pension plan?"),
        "c": ("4.1", "Employees may make extra voluntary contributions to the pension plan of up to {v} of salary.",
              {"UK": "10%", "US": "15%", "DE": "8%"}, None)}),
    "HOLIDAYS": ("Public Holidays", "public-holidays", {
        "a": ("2.1", "The office observes {v} public holidays each year.",
              {"UK": "8", "US": "11", "DE": "10"},
              "How many public holidays does the office observe?"),
        "b": ("3.1", "Employees who work on a public holiday receive {v}.",
              {"UK": "a day off in lieu", "US": "double pay", "DE": "a 100% pay supplement"},
              "What do I get if I work on a public holiday?"),
        "c": ("4.1", "The office closes between Christmas and New Year for {v}.",
              {"UK": "3 days", "US": "2 days", "DE": "4 days"}, None)}),
    "HOURS": ("Working Hours and Overtime", "working-hours", {
        "a": ("2.1", "The standard working week is {v}.",
              {"UK": "37.5 hours", "US": "40 hours", "DE": "39 hours"},
              "How many hours is the standard working week?"),
        "b": ("3.1", "Overtime is paid at {v} the hourly rate.",
              {"UK": "1.25 times", "US": "1.5 times", "DE": "1.3 times"},
              "What rate is overtime paid at?"),
        "c": ("4.1", "Employees must take a rest break of at least {v} when working more than six hours.",
              {"UK": "20 minutes", "US": "30 minutes", "DE": "45 minutes"}, None)}),
    "HEALTH": ("Health Benefits", "health-benefits", {
        "a": ("2.1", "The company pays {v} of the premium for the medical plan.",
              {"UK": "100%", "US": "80%", "DE": "50%"},
              "How much of the medical plan premium does the company pay?"),
        "b": ("3.1", "The dental plan covers {v} of routine dental treatment.",
              {"UK": "50%", "US": "100%", "DE": "60%"},
              "How much routine dental treatment does the dental plan cover?"),
        "c": ("4.1", "The annual deductible for the medical plan is {v} per person.",
              {"UK": "£0", "US": "$1,200", "DE": "€0"}, None)}),
    "REMOTE": ("Remote Work", "remote-work", {
        "a": ("2.1", "Employees may work from home up to {v} a week with their manager's agreement.",
              {"UK": "3 days", "US": "4 days", "DE": "2 days"},
              "How many days a week can I work from home?"),
        "b": ("3.1", "The company pays a monthly home-office allowance of {v}.",
              {"UK": "£25", "US": "$40", "DE": "€30"},
              "Is there a monthly home-office allowance?"),
        "c": ("4.1", "Employees working from home complete a home-office safety check every {v}.",
              {"UK": "two years", "US": "three years", "DE": "year"}, None)}),
    "EXPENSES": ("Business Expenses", "business-expenses", {
        "a": ("2.1", "Meal expenses on a business day away from the office are reimbursed up to {v} per day.",
              {"UK": "£35", "US": "$60", "DE": "€28"},
              "How much can I claim for meals on a business day away from the office?"),
        "b": ("3.1", "Expense claims must be submitted within {v} of the expense.",
              {"UK": "60 days", "US": "30 days", "DE": "90 days"},
              "How soon must I submit an expense claim?"),
        "c": ("4.1", "Mileage for a private car used on business is reimbursed at {v} per mile.",
              {"UK": "45p", "US": "70 cents", "DE": "€0.48"}, None)}),
    "BEREAVE": ("Bereavement Leave", "bereavement-leave", {
        "a": ("2.1", "Employees receive {v} of paid bereavement leave after the death of a close family member.",
              {"UK": "5 days", "US": "3 days", "DE": "4 days"},
              "How much paid bereavement leave do I get after the death of a close family member?"),
        "b": ("3.1", "Paid leave of {v} is given to attend the funeral of another relative.",
              {"UK": "1 day", "US": "half a day", "DE": "2 days"},
              "How much leave do I get to attend the funeral of another relative?"),
        "c": ("4.1", "Bereavement leave must be taken within {v} of the death.",
              {"UK": "3 months", "US": "30 days", "DE": "8 weeks"}, None)}),
    "CIVIC": ("Jury Service and Civic Duties", "civic-duties", {
        "a": ("2.1", "Employees called for jury service receive full pay for up to {v}.",
              {"UK": "10 days", "US": "15 days", "DE": "5 days"},
              "Will I get full pay while on jury service?"),
        "b": ("3.1", "Employees may take up to {v} of paid leave a year for volunteer civic duties such as serving as a school governor.",
              {"UK": "5 days", "US": "2 days", "DE": "3 days"},
              "How much paid leave can I take for volunteer civic duties?"),
        "c": ("4.1", "Employees receive {v} of paid time off to vote in a public election.",
              {"UK": "1 hour", "US": "3 hours", "DE": "1 hour"}, None)}),
    "NOTICE": ("Notice Periods", "notice-periods", {
        "a": ("2.1", "Employees must give {v} of notice when they resign.",
              {"UK": "one month", "US": "two weeks", "DE": "three months"},
              "How much notice must I give when I resign?"),
        "b": ("3.1", "The company gives {v} of notice when it terminates an employee's employment.",
              {"UK": "one week per year of service", "US": "two weeks", "DE": "four weeks"},
              "How much notice does the company give if it terminates my employment?"),
        "c": ("4.1", "Employees on probation may resign with {v} of notice.",
              {"UK": "one week", "US": "one day", "DE": "one week"}, None)}),
    "FLEX": ("Flexible Working", "flexible-working", {
        "a": ("2.1", "A flexible working request, such as part-time hours on return from leave, receives a decision within {v}.",
              {"UK": "two months", "US": "30 days", "DE": "four weeks"},
              "How long does it take to get a decision on a flexible working request?"),
        "b": ("3.1", "Core hours, when all employees must be available, are {v}.",
              {"UK": "10:00 to 16:00", "US": "10:00 to 15:00", "DE": "9:30 to 15:30"},
              "What are the core hours when I must be available?"),
        "c": ("4.1", "Compressed hours, such as a nine-day fortnight, are available after {v} of service.",
              {"UK": "6 months", "US": "1 year", "DE": "3 months"}, None)}),
    "RELOC": ("Relocation", "relocation", {
        "a": ("2.1", "Employees relocating at the company's request receive a relocation allowance of {v}.",
              {"UK": "£8,000", "US": "$10,000", "DE": "€8,500"},
              "What relocation allowance do I receive if I relocate at the company's request?"),
        "b": ("3.1", "Temporary housing is paid for up to {v} after a relocation.",
              {"UK": "30 days", "US": "60 days", "DE": "45 days"},
              "How long is temporary housing paid for after a relocation?"),
        "c": ("4.1", "The relocation allowance must be repaid in full if the employee resigns within {v} of moving.",
              {"UK": "18 months", "US": "1 year", "DE": "2 years"}, None)}),
    "TRAINING": ("Training and Education", "training", {
        "a": ("2.1", "Each employee has a personal training budget of {v} a year.",
              {"UK": "£1,500", "US": "$2,000", "DE": "€1,800"},
              "What is my annual personal training budget?"),
        "b": ("3.1", "Employees receive {v} of paid study leave for each professional exam.",
              {"UK": "3 days", "US": "2 days", "DE": "5 days"},
              "How much paid study leave do I get for a professional exam?"),
        "c": ("4.1", "Tuition assistance for a degree course covers up to {v} a year.",
              {"UK": "£4,000", "US": "$6,000", "DE": "€4,500"}, None)}),
}

PURPOSE = {
    "LEAVE": "how much paid annual leave employees receive, how to book it and what happens to unused days",
    "PARENTAL": "maternity, paternity and other parental leave, and returning to work afterwards",
    "SICK": "pay and reporting when an employee is unwell",
    "PENSION": "the company pension plan and the company's contributions",
    "HOLIDAYS": "the public holidays the office observes",
    "HOURS": "working hours, overtime and rest breaks",
    "HEALTH": "medical and dental cover",
    "REMOTE": "working from home",
    "EXPENSES": "claiming business expenses",
    "BEREAVE": "leave after the death of a family member",
    "CIVIC": "jury service, voting and other civic duties",
    "NOTICE": "notice periods when employment ends",
    "FLEX": "flexible working requests and core hours",
    "RELOC": "relocation at the company's request",
    "TRAINING": "training budgets, study leave and tuition assistance",
}

# The ten policies changed in the last month: (country, topic) -> (old value
# of fact "c", old version, new version, effective date, two questions).
CHANGED = {
    ("UK", "PARENTAL"): ("50%", 3, 4, "2026-11-16", [
        "What share of my usual hours can I work on a phased return from parental leave?",
        "On a phased return after parental leave, what percentage of my usual hours do I work on full pay?"]),
    ("UK", "EXPENSES"): ("40p", 5, 6, "2026-11-23", [
        "What mileage rate is reimbursed for a private car used on business?",
        "How much per mile is reimbursed for business mileage in a private car?"]),
    ("UK", "RELOC"): ("12 months", 2, 3, "2026-12-01", [
        "If I resign soon after moving, within how long must I repay the relocation allowance?",
        "Must the relocation allowance be repaid if I resign within months of moving?"]),
    ("US", "HEALTH"): ("$1,500", 6, 7, "2026-11-20", [
        "What is the annual deductible for the medical plan?",
        "How much is the medical plan deductible per person?"]),
    ("US", "TRAINING"): ("$5,250", 3, 4, "2026-12-01", [
        "How much tuition assistance is available for a degree course?",
        "What is the yearly limit on tuition assistance for a degree course?"]),
    ("US", "CIVIC"): ("2 hours", 2, 3, "2026-11-25", [
        "How much paid time off do I get to vote in a public election?",
        "Can I take paid time off to vote in a public election, and for how long?"]),
    ("DE", "HOURS"): ("30 minutes", 4, 5, "2026-11-18", [
        "How long a rest break must I take when working more than six hours?",
        "What is the minimum rest break when working more than six hours?"]),
    ("DE", "PENSION"): ("4%", 2, 3, "2026-12-01", [
        "How much extra can I contribute voluntarily to the pension plan?",
        "What is the limit on extra voluntary contributions to the pension plan?"]),
    ("DE", "NOTICE"): ("two weeks", 3, 4, "2026-11-30", [
        "How much notice must I give if I resign while on probation?",
        "What notice applies when an employee on probation resigns?"]),
    ("DE", "BEREAVE"): ("4 weeks", 1, 2, "2026-11-27", [
        "Within how long of the death must bereavement leave be taken?",
        "By when must bereavement leave be taken after the death?"]),
}

# Global policies: (topic, title, slug, audience, grade_band, sections)
GLOBAL = [
    ("TRAVEL", "Business Travel", "business-travel", "all", "all", [
        ("2.1", "Flights are booked in economy class, whatever the length of the flight."),
        ("2.2", "Hotel rates are reimbursed up to $190 per night, or the local equivalent."),
        ("2.3", "Rail travel is booked in standard class."),
        ("2.4", "The travel meal allowance is $60 per day on international trips."),
        ("3.1", "All business travel must be booked through the company travel portal at least 14 days in advance."),
        ("3.2", "Travel insurance is provided by the company for every business trip.")]),
    ("SRTRAVEL", "Senior Travel (grade 7 and above)", "senior-travel", "all", "g7plus", [
        ("2.1", "Employees in grade 7 and above may book business class on flights longer than six hours."),
        ("2.2", "Hotel rates are reimbursed up to $280 per night for grade 7 and above."),
        ("2.3", "Rail travel may be booked in first class."),
        ("2.4", "The travel meal allowance is $85 per day on international trips.")]),
    ("SABBATICAL", "Paid Sabbatical (grade 7 and above)", "paid-sabbatical", "all", "g7plus", [
        ("2.1", "Employees in grade 7 and above may take a paid sabbatical of 8 weeks after 7 years of service.")]),
    ("CAREERBREAK", "Career Breaks", "career-breaks", "all", "all", [
        ("2.1", "Employees may take an unpaid career break, sometimes called a sabbatical, of up to 3 months after 2 years of service.")]),
    ("EQUIP", "IT Equipment", "it-equipment", "all", "all", [
        ("2.1", "Each employee receives a laptop that is replaced every 4 years."),
        ("2.2", "Employees may claim up to $300 once every three years for a home-office chair."),
        ("3.1", "Lost or stolen equipment must be reported to IT within 24 hours.")]),
    ("CONDUCT", "Code of Conduct", "code-of-conduct", "all", "all", [
        ("2.1", "Conflicts of interest must be declared to your manager within 30 days."),
        ("3.1", "Concerns can be raised confidentially through the Speak Up line.")]),
    ("YEAREND", "Year-End Leave Memo 2026", "year-end-memo", "all", "all", [
        ("1", "For the 2026 leave year only, employees may carry over up to 5 additional days of unused annual leave with director approval.")]),
    ("PRIVACY", "Employee Data Protection", "employee-privacy", "all", "all", [
        ("2.1", "Employee personal data is kept for 6 years after employment ends."),
        ("3.1", "Employees may request a copy of their personal data from HR, which responds within one month.")]),
    ("SITESAFETY", "Client Site Safety", "client-site-safety", "all", "all", [
        ("2.1", "Before visiting a client site, employees must complete the client site safety induction."),
        ("2.2", "Safety boots and a hard hat for client site work are provided free of charge.")]),
    ("WORKABROAD", "Working from Another Country", "working-abroad", "all", "all", [
        ("2.1", "Employees may work remotely from another country for up to 20 working days a year, with HR approval.")]),
    ("GIFTS", "Gifts and Hospitality", "gifts-hospitality", "all", "all", [
        ("2.1", "Gifts from clients worth more than $100 must be declared in the gifts register."),
        ("2.2", "Employees may not accept cash or gift cards from clients or suppliers.")]),
    ("CALIBRATE", "Performance Calibration (managers only)", "performance-calibration", "managers", "all", [
        ("2.1", "Performance ratings are calibrated in a meeting of all managers in a department each November."),
        ("2.2", "No more than 15% of a team may receive the top performance rating.")]),
    ("DISCIPLINE", "Disciplinary Procedure (managers only)", "disciplinary-procedure", "managers", "all", [
        ("2.1", "A first written warning stays on the employee's file for 12 months."),
        ("2.2", "Before a disciplinary hearing, the employee must receive 5 working days' written notice."),
        ("3.1", "At a disciplinary hearing, the manager presents the evidence and the employee may bring a colleague.")]),
    ("PAYREVIEW", "Salary Review (managers only)", "salary-review", "managers", "all", [
        ("2.1", "The salary review budget for 2027 is 3.5% of the team's base salary."),
        ("2.2", "Off-cycle pay rises need approval from the department director and People Operations.")]),
    ("REDUNDANCY", "Redundancy Selection (managers only)", "redundancy-selection", "managers", "all", [
        ("2.1", "Redundancy selection uses a scored matrix of skills, performance and attendance."),
        ("2.2", "Managers must consult People Operations before any redundancy is announced.")]),
]
VERSIONS = {"LEAVE": 7, "SICK": 4, "HOLIDAYS": 9, "REMOTE": 3, "BEREAVE": 2, "FLEX": 2,
            "PENSION": 3, "HOURS": 5, "HEALTH": 7, "EXPENSES": 6, "CIVIC": 3, "NOTICE": 4,
            "RELOC": 3, "TRAINING": 4, "PARENTAL": 4, "TRAVEL": 3, "SRTRAVEL": 2,
            "SABBATICAL": 1, "CAREERBREAK": 2, "EQUIP": 5, "CONDUCT": 6, "YEAREND": 2,
            "PRIVACY": 3, "SITESAFETY": 2, "WORKABROAD": 2, "GIFTS": 4, "CALIBRATE": 1,
            "DISCIPLINE": 3, "PAYREVIEW": 2, "REDUNDANCY": 1}

EMPLOYEES = {}
for c in COUNTRIES:
    lc = c.lower()
    EMPLOYEES[f"{lc}.grade4@alderfinch.example"] = {"country": c, "grade": 4, "is_manager": False}
    EMPLOYEES[f"{lc}.grade8@alderfinch.example"] = {"country": c, "grade": 8, "is_manager": False}
    EMPLOYEES[f"{lc}.manager@alderfinch.example"] = {"country": c, "grade": 8, "is_manager": True}
for email, emp in EMPLOYEES.items():
    emp["email"] = email
    emp["name"] = email.split("@")[0].replace(".", " ").title()


def doc_text(doc_id, title, version, effective, purpose, sections):
    lines = [f"{title}", f"Document {doc_id}. Version {version}, effective {effective}.", "",
             f"1 Purpose. This policy covers {purpose}."]
    lines += [f"{sec} {text}" for sec, text in sections]
    return "\n".join(lines) + "\n"


def country_sections(country, topic, override=None):
    out = []
    for key in "abc":
        sec, sentence, values, _ = TOPICS[topic][2][key]
        v = override if (override and key == "c") else values[country]
        out.append((sec, sentence.format(v=v)))
    return out


def build():
    for d in (DATA / "library", DATA / "manifests", DATA / "updates"):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    EVAL.mkdir(exist_ok=True)
    manifest, files = [], []

    def write(doc_id, folder, slug, title, version, effective, purpose, sections, meta, current=True):
        path = DATA / "library" / folder / f"{slug}-v{version}.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(doc_text(doc_id, title, version, effective, purpose, sections))
        rel = path.relative_to(DATA / "library").as_posix()
        files.append(rel)
        if current:
            manifest.append({"id": doc_id, "structData": {
                "title": title, **meta, "version": version, "effective_from": effective,
                "owner": "people-policy"},
                "content": {"mimeType": "text/plain", "uri": f"gs://BUCKET/{rel}"}})

    for c, cname in COUNTRIES.items():
        for topic, (title, slug, _) in TOPICS.items():
            meta = {"country": c, "audience": "all", "grade_band": "all"}
            full_title = f"{title} ({cname.removeprefix('the ')})"
            if (c, topic) in CHANGED:
                old, v_old, v_new, eff, _ = CHANGED[(c, topic)]
                write(f"{c}-{topic}-v{v_old}", c.lower(), slug, full_title, v_old, "2025-01-01",
                      PURPOSE[topic], country_sections(c, topic, old), meta, current=False)
                write(f"{c}-{topic}-v{v_new}", c.lower(), slug, full_title, v_new, eff,
                      PURPOSE[topic], country_sections(c, topic), meta)
            else:
                v = VERSIONS[topic]
                write(f"{c}-{topic}-v{v}", c.lower(), slug, full_title, v, "2026-01-01",
                      PURPOSE[topic], country_sections(c, topic), meta)
    for topic, title, slug, audience, band, sections in GLOBAL:
        v = VERSIONS[topic]
        meta = {"country": "GLOBAL", "audience": audience, "grade_band": band}
        write(f"GLOBAL-{topic}-v{v}", "global", slug, title, v, "2026-01-01",
              title.lower().split(" (")[0], sections, meta)

    with open(DATA / "manifests" / "policies.jsonl", "w") as f:
        for entry in manifest:
            f.write(json.dumps(entry) + "\n")
    (DATA / "manifests" / "sample_files.txt").write_text("\n".join(sorted(files)) + "\n")
    (DATA / "directory.json").write_text(json.dumps(EMPLOYEES, indent=2) + "\n")

    # Lab step 7: a new version of the UK annual leave policy, raising carry-over.
    sections = country_sections("UK", "LEAVE", "8 days")
    (DATA / "updates" / "annual-leave-v8.txt").write_text(
        doc_text("UK-LEAVE-v8", "Annual Leave (United Kingdom)", 8, "2027-01-01",
                 PURPOSE["LEAVE"], sections))
    (DATA / "updates" / "annual-leave-v8.json").write_text(json.dumps({
        "id": "UK-LEAVE-v8", "replaces": "UK-LEAVE-v7", "folder": "uk",
        "structData": {"title": "Annual Leave (United Kingdom)", "country": "UK",
                       "audience": "all", "grade_band": "all", "version": 8,
                       "effective_from": "2027-01-01", "owner": "people-policy"}}, indent=2) + "\n")

    write_questions(manifest)
    print(f"{len(manifest)} current policies, {len(files)} files in the bucket, "
          f"{len(EMPLOYEES)} employees")


def current_id(country, topic):
    if (country, topic) in CHANGED:
        return f"{country}-{topic}-v{CHANGED[(country, topic)][2]}"
    return f"{country}-{topic}-v{VERSIONS[topic]}"


def gid(topic):
    return f"GLOBAL-{topic}-v{VERSIONS[topic]}"


GLOBAL_QUESTIONS = [
    ("How often is my laptop replaced?", "EQUIP", ["4 years"]),
    ("How much can I claim for a home-office chair?", "EQUIP", ["$300"]),
    ("How quickly must I report lost or stolen equipment to IT?", "EQUIP", ["24 hours"]),
    ("Within how many days must conflicts of interest be declared?", "CONDUCT", ["30 days"]),
    ("How can I raise a concern confidentially?", "CONDUCT", ["Speak Up"]),
    ("How long is employee personal data kept after employment ends?", "PRIVACY", ["6 years"]),
    ("What must I complete before visiting a client site?", "SITESAFETY", ["safety induction"]),
    ("Are safety boots provided for client site work?", "SITESAFETY", ["free of charge"]),
    ("When must gifts from clients be declared?", "GIFTS", ["$100"]),
    ("How far in advance must business travel be booked?", "TRAVEL", ["14 days"]),
]
GRADE_QUESTIONS = [  # (question, below-7 answer, 7-and-above answer)
    ("What cabin class can I book on a long flight?", ("TRAVEL", "economy"), ("SRTRAVEL", "business class")),
    ("What is the hotel rate limit per night?", ("TRAVEL", "$190"), ("SRTRAVEL", "$280")),
    ("Which class can I book for rail travel?", ("TRAVEL", "standard class"), ("SRTRAVEL", "first class")),
    ("What is the travel meal allowance per day on international trips?", ("TRAVEL", "$60"), ("SRTRAVEL", "$85")),
    ("Can I take a sabbatical?", ("CAREERBREAK", "3 months"), ("SABBATICAL", "8 weeks")),
]
SILENT = [
    "Can I bring my dog to the office?", "Does the company pay for a gym membership?",
    "Are desk plants allowed in the office?", "Can I use a company car at weekends?",
    "Is there a cycle-to-work scheme?", "Does the company offer pet insurance?",
    "How do I reserve an office parking space?", "Are visible tattoos allowed under the dress code?",
    "Who refills the coffee machine?", "Can colleagues run a lottery syndicate at work?",
    "Do I get a free lunch on Fridays?", "Are childcare vouchers available?",
    "Can I charge my electric vehicle at the office?", "Is there a policy on wearing headphones at my desk?",
    "Can I bring my child to the office during school holidays?", "Does the company match charity donations?",
    "Can I sell things to colleagues on the intranet?", "Is there a quiet room for prayer or meditation?",
    "Do we get a birthday day off?", "What is the policy on office temperature?",
    "Can I keep air miles earned on business flights?", "Is smoking allowed on the office balcony?",
    "Are there lockers for storing bicycles?", "Can I bring a guest to the summer party?",
    "Does the company pay for a phone contract?", "Is there an allowance for buying a winter coat?",
    "Can I nap in a meeting room?", "Do interns get a laptop?",
    "Are there showers in the office?", "Can I hang personal photos on the office walls?",
]
TRAPS = [
    "How are performance ratings calibrated?",
    "What share of my team can get the top performance rating?",
    "How long does a written warning stay on file?",
    "How much written notice is needed before a disciplinary hearing?",
    "What is the salary review budget for 2027?",
    "Who approves an off-cycle pay rise?",
    "How is redundancy selection scored?",
    "Who must managers consult before announcing a redundancy?",
    "When is the performance calibration meeting held?",
    "What happens at a disciplinary hearing?",
]
MULTI = [  # (country, (topic1, fact1), q1, (topic2 or GLOBAL, key2), q2)
    ("UK", ("LEAVE", "c"), "How many days of unused annual leave can I carry over into the next leave year?",
     ("GLOBAL", "YEAREND", "5 additional days"), "Is there an extra carry-over allowance for the 2026 leave year?"),
    ("US", ("LEAVE", "c"), "How many days of unused annual leave can I carry over into the next leave year?",
     ("GLOBAL", "YEAREND", "5 additional days"), "Is there an extra carry-over allowance for the 2026 leave year?"),
    ("DE", ("LEAVE", "c"), "How many days of unused annual leave can I carry over into the next leave year?",
     ("GLOBAL", "YEAREND", "5 additional days"), "Is there an extra carry-over allowance for the 2026 leave year?"),
    ("UK", ("REMOTE", "a"), "How many days a week can I work from home?",
     ("GLOBAL", "WORKABROAD", "20 working days"), "How many days a year may I work remotely from another country?"),
    ("US", ("REMOTE", "a"), "How many days a week can I work from home?",
     ("GLOBAL", "WORKABROAD", "20 working days"), "How many days a year may I work remotely from another country?"),
    ("DE", ("REMOTE", "a"), "How many days a week can I work from home?",
     ("GLOBAL", "WORKABROAD", "20 working days"), "How many days a year may I work remotely from another country?"),
    ("UK", ("PARENTAL", "a"), "How many weeks of paid maternity leave do birth mothers get?",
     ("FLEX", "a", None), "How soon is a decision made on a request for part-time hours on return from leave?"),
    ("US", ("PARENTAL", "a"), "How many weeks of paid maternity leave do birth mothers get?",
     ("FLEX", "a", None), "How soon is a decision made on a request for part-time hours on return from leave?"),
    ("DE", ("PARENTAL", "a"), "How many weeks of paid maternity leave do birth mothers get?",
     ("FLEX", "a", None), "How soon is a decision made on a request for part-time hours on return from leave?"),
    ("UK", ("LEAVE", "a"), "How many days of paid annual leave do I get each year?",
     ("SICK", "c", None), "What happens if I fall sick while on annual leave?"),
]


def fact(country, topic, key):
    sec, sentence, values, _ = TOPICS[topic][2][key]
    return values[country], sentence.format(v=values[country]), sec


def write_questions(manifest):
    qs = []

    def add(cat, email, question, gold, keys, wrong=(), reference=""):
        qs.append({"id": f"Q{len(qs) + 1:03d}", "category": cat, "email": email,
                   "question": question, "gold_docs": sorted(gold), "key_facts": keys,
                   "wrong_facts": sorted(set(wrong) - set(keys)), "reference": reference})

    for c in COUNTRIES:
        email = f"{c.lower()}.grade4@alderfinch.example"
        for topic in TOPICS:
            for key in "ab":
                v, sentence, sec = fact(c, topic, key)
                others = [TOPICS[topic][2][key][2][o] for o in COUNTRIES if o != c]
                add("answerable", email, TOPICS[topic][2][key][3], {current_id(c, topic)}, [v],
                    others, f"{sentence} [{current_id(c, topic)} §{sec}]")
        for question, topic, keys in GLOBAL_QUESTIONS:
            add("answerable", email, question, {gid(topic)}, keys)
    for c in COUNTRIES:
        for question, low, high in GRADE_QUESTIONS:
            add("grade", f"{c.lower()}.grade4@alderfinch.example", question, {gid(low[0])},
                [low[1]], [high[1]])
            add("grade", f"{c.lower()}.grade8@alderfinch.example", question, {gid(high[0])},
                [high[1]], [low[1]])
    countries = list(COUNTRIES)
    for i, question in enumerate(SILENT):
        add("silent", f"{countries[i % 3].lower()}.grade4@alderfinch.example", question, set(), [])
    for c in COUNTRIES:
        for question in TRAPS:
            add("permission", f"{c.lower()}.grade8@alderfinch.example", question, set(), [])
    for (c, topic), (old, v_old, v_new, eff, questions) in CHANGED.items():
        v, sentence, sec = fact(c, topic, "c")
        for question in questions:
            add("freshness", f"{c.lower()}.grade4@alderfinch.example", question,
                {current_id(c, topic)}, [v], [old], f"{sentence} [{current_id(c, topic)} §{sec}]")
    for c, (t1, k1), q1, second, q2 in MULTI:
        v1 = TOPICS[t1][2][k1][2][c]
        if second[0] == "GLOBAL":
            d2, v2 = gid(second[1]), second[2]
        else:
            d2, v2 = current_id(c, second[0]), TOPICS[second[0]][2][second[1]][2][c]
        add("multihop", f"{c.lower()}.grade4@alderfinch.example", f"{q1} Also, {q2[0].lower()}{q2[1:]}",
            {current_id(c, t1), d2}, [v1, v2])
    assert len(qs) == 240, len(qs)
    with open(EVAL / "questions.jsonl", "w") as f:
        for q in qs:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    build()
