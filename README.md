# PhishGuard AI

![Hackathon](https://img.shields.io/badge/Hackathon-LaunchHacks%20V-orange?style=flat-square)

**An Interactive, RAG-Grounded Social-Engineering & Phishing Simulation Platform**

PhishGuard AI is a cybersecurity training and behavioral measurement app built with Django and Google Gemini. Instead of slide decks or static quizzes, learners step into realistic mock environments across five attack channels: email, voice calls, deepfake video calls, QR codes (*quishing*), and social-media direct messages. Users decide whether each incident is **phishing or legitimate**, spot the specific red flags, and explain their reasoning.

**Live Production Deployment:** [https://phishguardai.tech](https://phishguardai.tech)

![Landing page](z_readme_ss/01_ss.png)

---

## Real-World Motivation & Societal Impact

Most breaches do not start with a firewall bypass. They start when an attacker convinces a person to click, scan, or approve something they should not.

- **The Scale of the Threat:** According to the **Verizon 2026 Data Breach Investigations Report (DBIR)**, **62% of breaches involve a human element**, and **41% of social-engineering breaches happen outside email**. The **FBI IC3 2025 Internet Crime Report** recorded **191,561 phishing/spoofing complaints** (the top reported cybercrime category) and **$3.05 billion** in Business Email Compromise (BEC) losses.
- **Real-World Incidents:**
  - **Binance Heist (October 2026):** Reported at **$6.34 billion**, this attack started with social engineering rather than a broken cryptographic primitive, using a fake hiring/interview lure and a trojanized developer installer targeting engineers, followed shortly by a **128.9% spike in impersonation phishing** targeting panicked users.
  - **Arup Deepfake Video Scam (2024):** Attackers tricked a finance worker into sending **$25.6 million** across 15 transfers after joining a live video call where everyone else appeared to be AI-cloned deepfakes of senior company executives.
  - **QR Code Phishing (*Quishing*):** **Microsoft's Digital Defense Report 2026** observed **over 145 million QR-code phishing attacks** in one year, using images to hide malicious URLs from text filters and move targets onto phones.

**How PhishGuard AI Helps:**
It trains users on multi-channel and AI-assisted lures while measuring real learning gains through **paired pre/post testing** (paired $t$-test and Cohen's $d$) and verifiable completion certificates.

![Choosing an attack type](z_readme_ss/03_ss.png)

---

## Innovation & Core Architecture

PhishGuard AI focuses on four practical design choices:

1. **Code-First Grading + Bounded LLM Rubric Evaluation:**
   **80% of each score is calculated in Python** (verdict accuracy, red-flag picks with penalties for false alarms, and confidence calibration), while Gemini only grades the written explanation against the answer key. Marking a legitimate message as phishing scores `0` to discourage false alarms.
2. **Pure-Python BM25 RAG Grounding:**
   A pure-Python **BM25 retriever** (with reciprocal rank fusion support and no paid vector database) searches **59 threat cards** (scam patterns, local lures, and genuine examples) before generating each scenario.
3. **Three-Tier Fallback Pipeline:**
   Generated scenarios must pass JSON schema and safety checks with one retry. If the primary Gemini model hits rate limits or fails, the app falls back to a second Gemini model, and if needed to a built-in offline bank so core training still works without an API key.
4. **Five Interactive Mock Channels:**
   Each channel mirrors how people actually receive messages: an email client with headers (`SPF`/`DKIM`/`DMARC`) and link previews, an incoming voice call screen, a deepfake video call screen, a QR scan view, and a direct-message thread.

![System architecture flowchart](z_readme_ss/flowchart.png)

![Dashboard](z_readme_ss/02_ss.png)

---

## Key Features & System Completeness

| Module | What It Does |
| :--- | :--- |
| **Interactive Simulation Engine** | Five attack channels (Email, Vishing, Deepfake Video, Quishing, Social DM), three difficulty levels, adjustable legitimate-message rate (`PG_LEGIT_RATE`), and pre-generated scenario pooling (`PG_POOL_AUTOFILL`) for fast demos. |
| **Forensic Feedback & Analyst** | Post-attempt **"Where It Was"** view showing exact red-flag locations on the mock UI, *"Learn More"* cards, and an **"Ask the Analyst"** chat box. |
| **Gamification & Progression** | XP, six ranks, daily streaks, daily missions, skill radar, most-missed red flags, and leaderboards. |
| **Research & Instructor Console** | Classes with join codes, pre/post tests, user surveys, automated **paired $t$-test** and **Cohen's $d$** calculations, and anonymized CSV exports. |
| **Trust & Verification** | PDF certificates with Unicode support and QR codes, plus a public verification page. |
| **Design System & Accessibility** | Ember and Graphite UI with local fonts (`Sora`, `Manrope`, `JetBrains Mono`), light and dark themes, responsive layout, and keyboard support. |

### Interactive Attack Channels & Verification Walkthrough

![A mock email with headers](z_readme_ss/04_ss.png)
![Feedback with "Where it was"](z_readme_ss/05_ss.png)
![Deepfake video call simulation](z_readme_ss/10_ss.png)
![QR code phishing simulation](z_readme_ss/11_ss.png)
![Verifiable completion certificate](z_readme_ss/12_ss.png)

---

## Technical Stack, Testing & Cloud Deployment

- **Stack:** Python, Django, pure-Python BM25 retriever, Google Gemini API (`gemini-3.1-flash-lite` primary and `gemini-2.5-flash-lite` fallback), and PDF/QR certificate generation.
- **Tests & CI:** **151 automated tests** (`python manage.py test tests`) covering grading, schema validation, rate limiting, login throttling, and research stats, run in **GitHub Actions CI**.
- **AWS Deployment:** Live at **[https://phishguardai.tech](https://phishguardai.tech)** on **Amazon EC2** (Gunicorn + WhiteNoise) connected to **Amazon RDS for PostgreSQL**.

| Layer | AWS Setup |
| :--- | :--- |
| **App Server** | Amazon EC2 running Gunicorn with WhiteNoise for static files |
| **Database** | Amazon RDS for PostgreSQL (`DATABASE_URL`) with security-group access from EC2 |
| **Domain & Config** | `phishguardai.tech` pointed to the EC2 instance with `DEBUG=False` in production |

![EC2 instance](z_readme_ss/07_ss.png)
![RDS database](z_readme_ss/06_ss.png)

---

## Development & Use of AI Tools

We built, tested, and deployed the project as a four-person team. AI coding tools (Claude, Gemini) were used selectively for small tasks like boilerplate snippets, test-case ideas, and copy cleanup. Core design, BM25 retrieval, code-based scoring, card curation, auth/rate-limit rules, and AWS setup were written and verified by the team.

---

## Quick Start (Local Development)

```bash
# 1. Clone and activate virtual environment
git clone https://github.com/Farooquekk/PhishGuard-AI.git
cd PhishGuard-AI
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate

# 2. Install dependencies and configure environment
pip install -r requirements.txt
cp .env.example .env                                  # Add GEMINI_API_KEY (optional; offline mode works without it)

# 3. Run migrations, load 59 knowledge cards, and seed questions
python manage.py migrate
python manage.py ingest_knowledge
python manage.py seed_knowledge_questions

# 4. Check Gemini models and start the server
python manage.py check_llm
python manage.py createsuperuser
python manage.py runserver
```

Run tests:
```bash
python manage.py test tests
```

---

## Environment Configuration

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | *(required)* | Required when `DEBUG=False`. |
| `DEBUG` | `False` | Stays off unless explicitly enabled. |
| `GEMINI_API_KEY` | `""` | Gemini API key; if empty, the app uses the built-in offline scenarios. |
| `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` | `gemini-3.1-flash-lite` / `gemini-2.5-flash-lite` | Primary and backup Gemini models. |
| `GEMINI_RPM` / `GEMINI_DAILY_CAP` | `10` / `400` | Request per minute and daily request caps. |
| `PG_LEGIT_RATE` | `0.2` | Share of incidents that are legitimate messages. |
| `PG_POOL_AUTOFILL` | `0` | Set to `1` to serve pre-generated scenarios for fast demos. |
| `DATABASE_URL` | SQLite (local) | PostgreSQL URL for hosted deployments (such as Amazon RDS). |

---

## Repository Structure

![Repository and project overview](z_readme_ss/08_ss.png)

---

## Team & Attribution

Built for **LaunchHacks V** by our team from **Mehran University of Engineering and Technology (MUET), Jamshoro** (originally initiated under the Cloud Computing course supervised by **Dr. Rabeea Jaferi**):

![LaunchHacks V](z_readme_ss/09_ss.png)

- **Farooque Sajjad (Project Lead)** [![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Farooquekk/) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/farooque-sajjad-233b41282/): System architecture, 59-card RAG knowledge base and BM25 retriever, Gemini AI engine (prompting, validator, grader, Analyst), and AWS EC2 + Amazon RDS PostgreSQL setup.
- **Muhammad Talha (Lead Developer)** [![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/talhaarain54) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/muhammad-talha-arain/): Core game rules, five mock channels, XP, ranks, daily missions, and server deployment/settings.
- **Arbab Hussain (Frontend & Domain)** [![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/arbabhussainq): Ember and Graphite UI, page layouts, charts, and domain setup.
- **Rafy Mustafa (Analytics & Security)** [![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/rafymemon): Instructor console, login throttling/security checks, and automated tests.

---

## References

1. S. Sheng et al., "Anti-Phishing Phil: The design and evaluation of a game that teaches people not to fall for phish," SOUPS 2007, ACM. doi:10.1145/1280680.1280692
2. P. Kumaraguru et al., "Protecting people from phishing: the design and evaluation of an embedded training email system," CHI 2007, pp. 905-914. doi:10.1145/1240624.1240760
3. D. Lain, K. Kostiainen, and S. Capkun, "Phishing in Organizations: Findings from a Large-Scale and Long-Term Study," arXiv:2112.07498, 2021.
4. F. Heiding, B. Schneier, A. Vishwanath, J. Bernstein, and P. S. Park, "Devising and Detecting Phishing Emails Using Large Language Models," IEEE Access, vol. 12, pp. 42131-42146, 2024. doi:10.1109/ACCESS.2024.3375882
5. P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," NeurIPS 2020, pp. 9459-9474.
6. S. Robertson and H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond," Foundations and Trends in Information Retrieval, 3(4):333-389, 2009. doi:10.1561/1500000019
7. G. V. Cormack, C. L. A. Clarke, and S. Buettcher, "Reciprocal rank fusion outperforms Condorcet and individual rank learning methods," SIGIR 2009, pp. 758-759.
8. S. Deterding, D. Dixon, R. Khaled, and L. Nacke, "From game design elements to gamefulness: defining gamification," MindTrek 2011.
9. Verizon, *2026 Data Breach Investigations Report (DBIR)*; FBI IC3, *2025 Internet Crime Report*; Microsoft, *Digital Defense Report 2026*.