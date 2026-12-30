# Privacy-First Multi-Agent AI Document Auditor (baseline prototype)

Implements the architecture from the research paper: document analysis -> versioned policy base ->
RAG retrieval -> five agents + orchestrator -> evidence-checked verdict -> explainable report -> human review.
Everything runs locally; nothing is sent to an external service.

## Run (Windows / macOS / Linux)
1. Install Python 3.10+ and VS Code (with the "Python" extension).
2. VS Code: File > Open Folder > select `privacy_auditor`.
3. Terminal > New Terminal, then:
   - Windows:  `python -m venv venv`  then  `venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv venv`  then  `source venv/bin/activate`
4. `pip install -r requirements.txt`
5. Ctrl+Shift+P > "Python: Select Interpreter" > choose the `venv` one.
6. `python app.py`  (or press F5) and open http://127.0.0.1:5000



## Demo walk-through
1. Login `owner` > Policies > Register policy version: ID `DP-001`, version `1`, any date, paste or upload `sample_data/sample_policy.txt` > Submit > Validate > Approve.
2. Logout, login `officer` > Policies > Approve (status becomes *operational*).
3. Logout, login `reviewer` > New audit > upload `sample_data/sample_contract.txt`, choose DP-001 v1 > Start audit.
4. Review each clause: Approve / Reject / Edit with a reason. Export CSV. Erase clause text.
5. Register `sample_data/sample_policy_v2.txt` as version `2` and approve with owner and officer: v1 becomes *superseded*.
6. Login `officer` > Dashboard shows "outdated policy" > Authorise re-audit (never automatic).
7. Officer > Audit log shows actions and references only.
