# Privacy-First Multi-Agent AI Document Auditor

## Overview

A privacy-first multi-agent AI system designed to audit documents against versioned policies.

The system uses Retrieval-Augmented Generation (RAG), multiple AI agents, evidence-based compliance checking, and explainable reports.

## Key Features

- Multi-agent document auditing
- Versioned policy management
- RAG-based policy retrieval
- Evidence-based compliance verdicts
- Explainable audit reports
- Human review and approval
- Role-based access control
- Encrypted clause storage
- Audit logging
- CSV report export

## Technologies Used

- Python
- Flask
- SQLite
- HTML
- CSS
- Retrieval-Augmented Generation (RAG)
- Multi-Agent AI

## Installation and Execution

1. Clone the repository.
2. Create a virtual environment.
3. Install dependencies:

   pip install -r requirements.txt

4. Run the application:

   python app.py

5. Open http://127.0.0.1:5000 in your browser.

## Project Structure

- app.py – Main Flask application
- agents.py – AI auditing agents
- db.py – Database management
- docparse.py – Document parsing
- templates/ – HTML pages
- static/ – CSS files
- sample_data/ – Sample documents

## Privacy and Security

The application stores sensitive data locally and uses encrypted clause storage.

Demo account passwords should be configured through environment variables.

## Project Status

Baseline research prototype.