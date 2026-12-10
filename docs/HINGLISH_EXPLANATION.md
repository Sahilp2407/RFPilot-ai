# RFPilot AI — Hinglish Project Explanation Script

> **Use this script for a 3–4 minute college project presentation or viva explanation.**

"Namaste Sir/Ma'am, aaj main apna project **RFPilot AI** present karne ja raha hoon, jo ek enterprise-inspired **RFP Response Draft Agent** hai.

**Problem kya hai?**  
Badi IT aur consulting companies ko har mahine hundreds of RFPs (Requests for Proposals) milte hain. Sales teams ko manually poora RFP padhna padta hai, purane winning proposals aur case studies dhoondhne padte hain, company capabilities verify karni padti hain, aur phir draft likhna padta hai. Ye process kaafi slow aur error-prone hota hai.

**Humne kya banaya hai?**  
Humne **RFPilot AI** banaya hai ek fictional company **TechNova Solutions** ke synthetic demonstration data ke saath. Jab user koi PDF ya DOCX RFP upload karta hai, hamara **7-node LangGraph workflow** execute hota hai:
1. **`parse_rfp`**: Pehle backend input validation hota hai (file type, size, malformed file ya prompt injection check), phir PDF/DOCX text extract hota hai.
2. **`extract_sections`**: **Pydantic AI** agent RFP se structured sections aur requirements nikalta hai, aur team-scope guardrail check karta hai ki RFP user ki practice (`cloud`, `data_ai`, `cybersecurity`, `erp`) ke scope mein hai ya nahi.
3. **`retrieve_past_wins`**: LangGraph hamare custom **MCP Server** (`stdio` protocol, official Python MCP SDK) ko call karta hai, jo **ChromaDB** se section-aware RAG ke through past wins, past losses, case studies, aur capabilities fetch karta hai — strict `PUBLIC`, `INTERNAL`, `RESTRICTED` clearance filters ke saath.
4. **`extract_win_themes`**: Agent past wins aur past loss post-mortems se win themes aur avoid karne wale pitfalls nikalta hai.
5. **`draft_response`**: Har section ke liye source-grounded draft generate hota hai jisme har claim ke saath `[doc_id]` citation aur missing info ke liye explicit `ResponseGap` hota hai.
6. **`validate_response`**: Hamare **7 backend guardrails** check karte hain ki koi fake citation, unsupported capability claim (jaise `FedRAMP High`), ya restricted document leak toh nahi hua. Agar violation milta hai, toh LangGraph automatically `draft_response` par retry karta hai.
7. **`sales_review`**: Execution LangGraph `interrupt()` par pause ho jaata hai. Human reviewer Streamlit UI mein draft edit, approve, reject, ya revision request kar sakta hai. Jab tak saare sections approve nahi hote, DOCX aur PDF export locked rehta hai.

**Testing & Verification:**  
Humne 18 synthetic TechNova PDF/DOCX documents aur 5 evaluation RFPs ke saath complete unit, integration, aur end-to-end tests likhe hain, aur saare **31 pytest cases** pass hue hain. Thank you!"
