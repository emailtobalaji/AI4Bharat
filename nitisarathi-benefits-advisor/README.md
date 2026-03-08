# NitiSarathi - Personal Government Benefits Advisor

AI-powered multi-agent system helping rural Indian families discover and apply for government schemes.

## Overview

NitiSarathi ("Policy Friend" in Hindi) is a conversational AI assistant that helps families understand their eligibility for 50+ government welfare schemes across India. It uses a multi-agent architecture powered by LangGraph to guide users through a comprehensive eligibility assessment and provide personalized application roadmaps.

## Features

- **Multilingual Support**: Hindi, Marathi, and English
- **Voice Input/Output**: Speak naturally in your preferred language
- **50+ Government Schemes**: Central and state-level schemes covering health, housing, education, agriculture, and more
- **Personalized Eligibility Assessment**: AI evaluates family profile against scheme criteria
- **Conflict Resolution**: Automatically resolves overlapping or mutually exclusive schemes
- **Benefit Stacking**: Identifies complementary scheme bundles for maximum benefit
- **Actionable Roadmaps**: Step-by-step application guidance with document checklists

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          CloudFront                              │
│                    (CDN + HTTPS termination)                     │
└─────────────────────────────────────────────────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                │                               │
                ▼                               ▼
┌───────────────────────┐         ┌───────────────────────┐
│   S3 (React Frontend) │         │   API Gateway (REST)  │
│                       │         │                       │
└───────────────────────┘         └───────────────────────┘
                                              │
                                              ▼
                                  ┌───────────────────────┐
                                  │   Lambda (FastAPI)    │
                                  │   - /api/chat         │
                                  │   - /api/pipeline     │
                                  │   - /api/schemes      │
                                  │   - /api/voice        │
                                  └───────────────────────┘
                                              │
                    ┌─────────────────────────┼─────────────────────────┐
                    │                         │                         │
                    ▼                         ▼                         ▼
        ┌───────────────────┐     ┌───────────────────┐     ┌───────────────────┐
        │  AWS Bedrock      │     │    DynamoDB       │     │        S3         │
        │  (Claude/GPT)     │     │  (Sessions/Users) │     │   (Scheme Data)   │
        └───────────────────┘     └───────────────────┘     └───────────────────┘
```

### Multi-Agent Pipeline

```
INTAKE → SCHEME_RETRIEVAL → ELIGIBILITY → STACKING → DOCUMENT → EXPLANATION
```

1. **Intake Agent**: Conversational profile collection (location, family, income)
2. **Scheme Retrieval Agent**: Filters schemes by state and characteristics
3. **Eligibility Agent**: Evaluates each scheme's criteria against profile
4. **Stacking Agent**: Resolves conflicts and identifies benefit bundles
5. **Document Agent**: Consolidates required documents across schemes
6. **Explanation Agent**: Generates human-friendly summary and roadmap

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | React 18, Vite, TailwindCSS |
| Backend | FastAPI, LangGraph, Mangum (Lambda adapter) |
| AI/ML | AWS Bedrock (Claude 3, GPT-4o via custom endpoint) |
| Database | DynamoDB (sessions, users) |
| Storage | S3 (scheme data, documents) |
| Infrastructure | AWS SAM, CloudFormation |
| Voice | AWS Transcribe, Polly |

## Quick Start

### Prerequisites

- AWS CLI configured with appropriate credentials
- SAM CLI installed (`pip install aws-sam-cli`)
- Node.js 18+
- Python 3.11+

### Local Development

```bash
# Clone and setup
cd nitisarathi-benefits-advisor

# Backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Frontend
cd frontend-react
npm install
npm run dev
```

### Deploy to AWS

```bash
# Deploy everything
./scripts/deploy-all.sh

# Or separately:
./scripts/deploy-backend.sh   # Lambda + API Gateway
./scripts/deploy-frontend.sh  # React to S3 + CloudFront
```

## Project Structure

```
nitisarathi-benefits-advisor/
├── agents/                   # Multi-agent pipeline
│   ├── supervisor.py         # LangGraph orchestrator
│   ├── intake.py             # Profile collection
│   ├── eligibility.py        # Scheme evaluation
│   ├── stacking.py           # Conflict resolution
│   ├── document.py           # Document consolidation
│   └── explanation.py        # Summary generation
├── backend/
│   ├── app.py                # FastAPI application
│   └── routers/              # API endpoints
│       ├── auth.py           # Authentication
│       ├── chat.py           # Conversational API
│       ├── pipeline.py       # Full pipeline orchestration
│       ├── schemes.py        # Scheme queries
│       └── voice.py          # Voice processing
├── config/
│   ├── settings.py           # Application settings
│   └── prompts.py            # LLM prompt templates
├── data/
│   ├── schemes/              # Scheme JSON files
│   ├── stacking_map.json     # Benefit stack definitions
│   └── document_registry.json
├── frontend-react/
│   ├── src/
│   │   ├── components/       # React components
│   │   ├── contexts/         # React contexts
│   │   ├── services/         # API client
│   │   └── pages/            # Page components
│   └── vite.config.js
├── models/                   # Pydantic models
├── utils/                    # Utility modules
│   ├── bedrock_client.py     # AWS Bedrock integration
│   ├── dynamodb_client.py    # DynamoDB client
│   └── s3_client.py          # S3 operations
├── scripts/                  # Deployment scripts
├── template.yaml             # SAM template
└── requirements.txt
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | Conversational interaction |
| POST | `/api/pipeline/orchestrate` | Full eligibility pipeline |
| GET | `/api/schemes` | Browse available schemes |
| GET | `/api/schemes/{id}` | Get scheme details |
| POST | `/api/voice/transcribe` | Transcribe audio to text |
| POST | `/api/voice/synthesize` | Text to speech |
| POST | `/api/auth/signup` | User registration |
| POST | `/api/auth/login` | User login |
| POST | `/api/auth/request-otp` | Request Aadhaar OTP |
| POST | `/api/auth/verify-otp` | Verify Aadhaar OTP |

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `AWS_REGION` | AWS region | `us-east-1` |
| `SESSIONS_TABLE` | DynamoDB sessions table | `nitisarathi-sessions` |
| `USERS_TABLE` | DynamoDB users table | `nitisarathi-users` |
| `DATA_BUCKET` | S3 bucket for scheme data | `nitisarathi-data` |
| `BEDROCK_MODEL_ID` | Claude model ID | `anthropic.claude-3-sonnet` |

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

## Support

For issues and feature requests, please use the GitHub issue tracker.
