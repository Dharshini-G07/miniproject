# Privacy-First Multi-Agent AI Document Auditor

## Overview

The Privacy-First Multi-Agent AI Document Auditor is an AI-powered system designed to audit documents against predefined and versioned privacy policies.

The system combines Multi-Agent AI, Retrieval-Augmented Generation (RAG), evidence-based compliance checking, and explainable decision-making to identify potential privacy and compliance issues in documents.

It also provides human review capabilities to ensure that audit decisions can be verified and controlled by authorized users.

## Key Features

- **Multi-Agent Document Auditing:** Uses multiple AI agents to analyse document clauses.
- **Versioned Policy Management:** Supports policy registration, approval, and version tracking.
- **RAG-Based Policy Retrieval:** Retrieves relevant policy information for document auditing.
- **Evidence-Based Compliance Checking:** Provides evidence and justification for audit decisions.
- **Explainable Audit Reports:** Displays compliance verdicts, severity, and explanations.
- **Human Review:** Allows reviewers to approve, reject, or edit audit results.
- **Role-Based Access Control:** Supports Owner, Officer, and Reviewer roles.
- **Encrypted Clause Storage:** Protects stored document clause information.
- **Audit Logging:** Records important user activities.
- **CSV Export:** Allows audit results to be exported as CSV files.
- **Re-Audit Support:** Supports authorized re-auditing when policy versions change.

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Document Upload]
    B --> C[Document Parsing]
    C --> D[Policy Database]
    D --> E[RAG Policy Retrieval]
    E --> F[Multi-Agent Audit System]
    F --> G[Compliance Evaluation]
    G --> H[Explainable Audit Report]
    H --> I[Human Review]
    I --> J[Approve / Reject / Edit]
    J --> K[Audit Logs]
    J --> L[CSV Export]
```

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Flask | Web application framework |
| SQLite | Database management |
| HTML | Web page structure |
| CSS | User interface styling |
| RAG | Relevant policy retrieval |
| Multi-Agent AI | Document analysis and auditing |
| Werkzeug | Password hashing |

## Project Structure

```text
privacy_auditor/
│
├── app.py
├── agents.py
├── db.py
├── docparse.py
├── requirements.txt
├── README.md
│
├── sample_data/
│   ├── sample_contract.txt
│   ├── sample_policy.txt
│   └── sample_policy_v2.txt
│
├── static/
│   └── style.css
│
└── templates/
    ├── audit.html
    ├── base.html
    ├── dashboard.html
    ├── login.html
    ├── logs.html
    ├── policies.html
    ├── policy_new.html
    └── upload.html
```

## Installation and Execution

### 1. Clone the Repository

```bash
git clone https://github.com/Dharshini-G07/miniproject.git
cd miniproject
```

### 2. Create a Virtual Environment

**Windows:**

```bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Demo User Passwords

Set the following environment variables with your own passwords before starting the application:

**Windows PowerShell:**

```powershell
$env:AUDITOR_OWNER_PASSWORD="your_owner_password"
$env:AUDITOR_OFFICER_PASSWORD="your_officer_password"
$env:AUDITOR_REVIEWER_PASSWORD="your_reviewer_password"
```

### 5. Run the Application

```bash
python app.py
```

### 6. Open in Browser

```text
http://127.0.0.1:5000
```

## Working Process

1. The user logs into the application using an authorized account.
2. The user uploads a document for auditing.
3. The document parsing module extracts the document content.
4. The system retrieves the relevant approved policy version.
5. RAG retrieves relevant policy sections for comparison.
6. Multiple AI agents analyse the document clauses.
7. The system evaluates compliance and generates verdicts.
8. Evidence, severity, and explanations are presented in the audit report.
9. The reviewer can approve, reject, or edit the audit results.
10. Audit activities are recorded, and reports can be exported as CSV.

## User Roles

| Role | Responsibility |
|---|---|
| Owner | Policy registration and authorized management |
| Officer | Policy approval and authorized operations |
| Reviewer | Document auditing and result review |

## Privacy and Security

- Sensitive application data is stored locally.
- Document clause text is encrypted before storage.
- User passwords are stored as password hashes.
- Role-based access control restricts authorized operations.
- Audit logs maintain records of important activities.
- Demo passwords are configured through environment variables instead of being hardcoded in the source code.

## Sample Data

The project includes sample files for demonstrating document auditing:

- `sample_contract.txt` – Sample contract for auditing.
- `sample_policy.txt` – Initial privacy policy.
- `sample_policy_v2.txt` – Updated policy version.

## Future Enhancements

- Advanced AI-based policy learning.
- Improved document understanding using advanced language models.
- More comprehensive explainability and evidence tracking.
- Support for additional document formats.
- Enhanced privacy and compliance evaluation.

## Project Status

**Baseline Research Prototype**

This project demonstrates a privacy-focused multi-agent approach to document auditing, policy-based compliance evaluation, and explainable human-reviewed decisions.

---

**Developed as an Academic Research Project**