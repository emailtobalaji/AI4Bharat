# Design Document: NitiSarathi Benefits Advisor

## Overview

NitiSarathi is a multi-agent AI system built on Amazon Bedrock that helps rural Indian families discover and apply for government welfare schemes. The system uses a supervisor-orchestrated architecture with 6 specialized agents that work together to transform conversational family data into actionable benefit roadmaps.

### Key Design Principles

1. **Contract-Driven Orchestration**: Every agent returns `{status, data, required_fields}` enabling deterministic flow control
2. **Deterministic Eligibility**: Use code-based rule execution for verifiable scheme matching, with LLM reasoning only for explanation
3. **Dynamic Flowback**: MISSING_INFO status loops back to Intake agent for additional data collection
4. **Family-Centric Optimization**: Evaluate eligibility across all family members and optimize applicant assignment to maximize total benefits
5. **Conversational Accessibility**: Support voice and text input in Hindi, Marathi, and English to serve low-literacy rural users
6. **Serverless Scalability**: Use AWS Lambda and managed services to handle variable load across 5.3L+ CSC centers
7. **Explainable Decisions**: Maintain audit trails for all eligibility determinations and agent decisions

### System Context

The system addresses a critical gap in India's welfare delivery: while 700+ schemes exist with Rs 15L+ crore annual outlay, utilization is under 40%. Rural families leave Rs 1.5-3L/year unclaimed due to lack of awareness. NitiSarathi bridges this gap by providing personalized, family-wide scheme discovery with actionable roadmaps.

## Architecture

### High-Level Architecture

```mermaid
graph TB
    User[User: CSC Operator/Rural Citizen]
    Frontend[Streamlit Frontend]
    API[API Gateway]
    Supervisor[Supervisor Agent - Lambda]
    
    Intake[Agent 1: Intake - Lambda]
    Logic[Agent 2: Logic - Lambda]
    Strategist[Agent 3: Strategist - Lambda]
    DocOpt[Agent 4: Doc Optimizer - Lambda]
    Output[Agent 5: Output - Lambda]
    
    Bedrock[Amazon Bedrock]
    BedrockKB[Bedrock Knowledge Base]
    S3[S3: Scheme Rules & Docs]
    DDB[DynamoDB: Session State]
    OpenSearch[OpenSearch Serverless]
    Bhashini[Bhashini API]
    Transcribe[Amazon Transcribe]
    Polly[Amazon Polly]
    Q[Amazon Q]
    
    User -->|Voice/Text| Frontend
    Frontend -->|REST| API
    API --> Supervisor
    
    Supervisor -->|1. Start| Intake
    Supervisor -->|2. Evaluate| Logic
    Supervisor -->|3. Optimize| Strategist
    Supervisor -->|4. Documents| DocOpt
    Supervisor -->|5. Generate| Output
    
    Intake -->|Hindi/Marathi ASR| Bhashini
    Intake -->|Fallback ASR| Transcribe
    Intake -->|TTS| Polly
    Intake -->|Store Family Graph| DDB
    
    Logic -->|Load Rules| S3
    Logic -->|Query Schemes| BedrockKB
    Logic -->|LLM Reasoning| Bedrock
    Logic -->|Store Results| DDB
    
    Strategist -->|Load Stacking Map| S3
    Strategist -->|LLM Optimization| Bedrock
    Strategist -->|Store Roadmap| DDB
    
    DocOpt -->|Load Doc Registry| S3
    DocOpt -->|Store Checklist| DDB
    
    Output -->|Generate PDFs| S3
    Output -->|Store Outputs| DDB
    
    BedrockKB -->|RAG| OpenSearch
    BedrockKB -->|Retrieve| S3
    
    Supervisor -->|FAQ Fallback| Q
    
    Output -->|Return Results| API
    API -->|Display| Frontend
```


### Contract-Driven Agent Orchestration (v2)

The system uses a **contract-driven orchestration** pattern where every agent returns a standardized response contract:

```python
@dataclass
class AgentResponse:
    status: AgentStatus  # SUCCESS | MISSING_INFO | ERROR | RETRY
    data: Dict[str, Any]
    required_fields: List[str]  # Fields needed to proceed
    reason: Optional[str]
```

**Orchestrator Loop:**
```
while session.stage != COMPLETE:
    INTAKE → SCHEME_RETRIEVAL → ELIGIBILITY → STACKING → DOCUMENT → EXPLANATION

    if result.status == MISSING_INFO:
        session.stage = INTAKE  # Loop back for more data
        return question for required_fields
    elif result.status == SUCCESS:
        session.stage = NEXT_STAGE
```

**Stage Transitions:**
| Stage | Next Stage | Progress |
|-------|------------|----------|
| INTAKE | SCHEME_RETRIEVAL | 20% |
| SCHEME_RETRIEVAL | ELIGIBILITY | 35% |
| ELIGIBILITY | STACKING | 50% |
| STACKING | DOCUMENT | 65% |
| DOCUMENT | EXPLANATION | 80% |
| EXPLANATION | COMPLETE | 100% |

**6 Agents:**
1. **Intake Agent** - Conversational data collection, profile extraction (LLM)
2. **Scheme Retrieval Agent** - Pre-filter by state/category (NO LLM)
3. **Eligibility Agent** - Deterministic rule evaluation (Code + LLM reasoning)
4. **Stacking Agent** - Conflict resolution, benefit calculation (NO LLM)
5. **Document Agent** - Document consolidation + guidance (Code + LLM)
6. **Explanation Agent** - Summary generation, roadmap (LLM)

Each agent stores intermediate results in DynamoDB with a session ID. The orchestrator handles MISSING_INFO flowback and asked_fields tracking to prevent infinite loops.

### Legacy Agent Orchestration Flow

The original Supervisor Agent orchestrates a sequential pipeline:

1. **Intake Phase**: Collect family data via conversation → Build Family Graph JSON
2. **Logic Phase**: Load scheme rules → Execute eligibility checks → Identify matches and near-misses
3. **Strategy Phase**: Detect scheme stacking → Identify prerequisites → Optimize applicants → Sequence applications → Quantify benefits
4. **Document Phase**: Extract document requirements → Deduplicate → Map to schemes → Pre-validate
5. **Output Phase**: Generate Benefit Card PDF → Generate Roadmap PDF → Generate text summary

Each agent stores intermediate results in DynamoDB with a session ID. The Supervisor handles error recovery and zero-match re-routing.

### Technology Stack Mapping

| Component | AWS Service | Purpose |
|-----------|-------------|---------|
| Agent Runtime | AWS Lambda | Serverless compute for all 6 agents |
| Agent Framework | Amazon Bedrock Agents | Multi-agent orchestration and communication |
| LLM Reasoning | Amazon Bedrock (GPT OSS 120B) | Conversational AI, profile extraction, eligibility reasoning |
| LLM Model ID | `openai.gpt-oss-120b-1:0` | Via Bedrock Converse API |
| Scheme Knowledge | Bedrock Knowledge Base | RAG over scheme rules and FAQs |
| Vector Search | OpenSearch Serverless | Semantic search over scheme data |
| Scheme Storage | Amazon S3 | Scheme rules (JSON), stacking map, document registry |
| Session State | Amazon DynamoDB | Family graphs, intermediate results, outputs |
| API Layer | API Gateway | REST endpoints for frontend |
| Voice Input (Primary) | Bhashini API | Hindi/Marathi ASR and translation |
| Voice Input (Fallback) | Amazon Transcribe | English ASR, fallback for Bhashini |
| Voice Output | Amazon Polly | Text-to-speech in Hindi/Marathi/English |
| FAQ System | Amazon Q | Fallback for scheme questions |
| Frontend | React.js + Vite + TailwindCSS | Chat UI and results dashboard |
| Logging | CloudWatch Logs | Audit trails and debugging |

## Components and Interfaces

### Agent 1: Intake Agent

**Responsibility**: Conduct conversational data collection and build the Family Graph JSON.

**Inputs**:
- User voice/text input (Hindi/Marathi/English)
- Session ID from Supervisor

**Outputs**:
- Family Graph JSON stored in DynamoDB
- Session ID returned to Supervisor

**Key Functions**:

```python
def handle_user_input(session_id: str, input_data: dict) -> dict:
    """
    Process user input (voice or text) and update Family Graph.
    
    Args:
        session_id: Unique session identifier
        input_data: {
            "type": "voice" | "text",
            "content": str | bytes,
            "language": "hi" | "mr" | "en"
        }
    
    Returns:
        {
            "response": str,  # Agent's next question or confirmation
            "family_graph_complete": bool,
            "family_graph": dict  # If complete
        }
    """
    pass

def transcribe_voice(audio_bytes: bytes, language: str) -> str:
    """
    Transcribe voice input using Bhashini (primary) or Transcribe (fallback).
    """
    pass

def build_family_graph(conversation_history: list) -> dict:
    """
    Extract structured family data from conversation using LLM.
    
    Returns Family Graph JSON with schema:
    {
        "family_id": str,
        "location": {
            "state": str,
            "district": str,
            "block": str,
            "village": str,
            "pin_code": str
        },
        "members": [
            {
                "member_id": str,
                "name": str,
                "age": int,
                "gender": str,
                "relationship": str,
                "education": str,
                "occupation": str,
                "documents_held": [str]
            }
        ],
        "household": {
            "income_sources": [{"source": str, "amount": float, "frequency": str}],
            "total_annual_income": float,
            "assets": {
                "land_acres": float,
                "livestock": [str],
                "vehicles": [str],
                "housing_type": str
            }
        }
    }
    """
    pass

def synthesize_speech(text: str, language: str) -> bytes:
    """
    Convert text response to speech using Amazon Polly.
    """
    pass
```

**Interface with Bedrock**:
- Uses Bedrock LLM (Claude 3) for conversational flow and entity extraction
- Prompt engineering to guide conversation and extract structured data

**Interface with DynamoDB**:
- Store conversation history: `sessions/{session_id}/conversation`
- Store Family Graph: `sessions/{session_id}/family_graph`


### Agent 2: Logic Agent

**Responsibility**: Execute deterministic eligibility checks against 50-80 government schemes.

**Inputs**:
- Family Graph JSON from DynamoDB
- Session ID from Supervisor

**Outputs**:
- Eligible schemes list with matched family members
- Near-miss schemes list with missing requirements
- Ineligibility reasons for non-matching schemes
- Stored in DynamoDB

**Key Functions**:

```python
def evaluate_eligibility(family_graph: dict) -> dict:
    """
    Evaluate family against all scheme rules.
    
    Returns:
    {
        "eligible_schemes": [
            {
                "scheme_id": str,
                "scheme_name": str,
                "matched_member_id": str,
                "benefit_amount": float,
                "benefit_type": "one_time" | "recurring" | "in_kind",
                "eligibility_rationale": str
            }
        ],
        "near_miss_schemes": [
            {
                "scheme_id": str,
                "scheme_name": str,
                "potential_member_id": str,
                "missing_requirement": str,
                "missing_document": str | None
            }
        ],
        "ineligible_schemes": [
            {
                "scheme_id": str,
                "reason": str
            }
        ]
    }
    """
    pass

def load_scheme_rules() -> list:
    """
    Load scheme rules from S3.
    
    Each rule is a JSON object:
    {
        "scheme_id": str,
        "scheme_name": str,
        "category": str,
        "eligibility_code": str,  # Python code for deterministic check
        "eligibility_criteria": str,  # Natural language for LLM fallback
        "benefit_amount": float | str,
        "benefit_type": str,
        "required_documents": [str],
        "application_deadline": str | None,
        "office_location": str
    }
    """
    pass

def execute_rule_code(rule_code: str, family_graph: dict, member: dict) -> bool:
    """
    Execute deterministic eligibility code.
    
    Example rule_code:
    "member['age'] >= 60 and household['total_annual_income'] < 100000"
    """
    pass

def llm_eligibility_check(criteria: str, family_graph: dict, member: dict) -> dict:
    """
    Use Bedrock LLM for ambiguous eligibility criteria.
    
    Returns:
    {
        "eligible": bool,
        "confidence": float,
        "rationale": str
    }
    """
    pass

def detect_near_miss(rule: dict, family_graph: dict) -> dict | None:
    """
    Identify if family is one document/criterion away from qualifying.
    """
    pass
```

**Scheme Rule Storage (S3)**:
- Path: `s3://nitisarathi-schemes/rules/{scheme_id}.json`
- Central schemes: `s3://nitisarathi-schemes/rules/central/`
- Maharashtra schemes: `s3://nitisarathi-schemes/rules/maharashtra/`

**Interface with Bedrock Knowledge Base**:
- Query for scheme details when rule code is insufficient
- Retrieve scheme FAQs for ambiguous criteria

**Deterministic vs LLM Decision Logic**:
1. Try executing rule code first (deterministic)
2. If rule code throws exception or returns uncertain → Use LLM reasoning
3. Log which method was used for audit trail


### Agent 3: Strategist Agent

**Responsibility**: Perform scheme stacking, prerequisite detection, applicant optimization, application sequencing, and benefit quantification.

**Inputs**:
- Eligible schemes list from Logic Agent
- Family Graph from DynamoDB
- Session ID from Supervisor

**Outputs**:
- Optimized scheme assignments (which member applies for which scheme)
- Sequenced application roadmap
- Total benefit quantification
- Stored in DynamoDB

**Key Functions**:

```python
def optimize_scheme_assignments(eligible_schemes: list, family_graph: dict) -> dict:
    """
    Determine optimal family member for each scheme to maximize total benefits.
    
    Uses constraint optimization:
    - Maximize: sum(benefit_amounts)
    - Subject to: scheme exclusivity rules, document availability
    
    Returns:
    {
        "assignments": [
            {
                "scheme_id": str,
                "assigned_member_id": str,
                "benefit_amount": float,
                "rationale": str
            }
        ],
        "total_benefit": float
    }
    """
    pass

def detect_scheme_stacking(eligible_schemes: list) -> list:
    """
    Identify schemes that can be applied for simultaneously.
    
    Loads stacking map from S3:
    {
        "compatible_groups": [
            ["scheme_id_1", "scheme_id_2", "scheme_id_3"],
            ["scheme_id_4", "scheme_id_5"]
        ],
        "mutually_exclusive": [
            ["scheme_id_6", "scheme_id_7"]
        ]
    }
    
    Returns list of compatible scheme groups.
    """
    pass

def detect_prerequisites(eligible_schemes: list) -> dict:
    """
    Identify prerequisite chains (scheme A must be approved before scheme B).
    
    Returns:
    {
        "chains": [
            {
                "prerequisite_scheme_id": str,
                "dependent_scheme_id": str,
                "reason": str
            }
        ]
    }
    """
    pass

def sequence_applications(assignments: list, prerequisites: dict, family_graph: dict) -> list:
    """
    Order applications by:
    1. Prerequisites first
    2. Deadlines (urgent first)
    3. Office location grouping (minimize travel)
    4. Benefit amount (high-value first within groups)
    
    Returns:
    [
        {
            "step": int,
            "scheme_id": str,
            "scheme_name": str,
            "applicant_name": str,
            "applicant_member_id": str,
            "benefit_amount": float,
            "deadline": str | None,
            "office_location": str,
            "required_documents": [str],
            "prerequisite_of": [str]  # List of dependent scheme IDs
        }
    ]
    """
    pass

def quantify_benefits(assignments: list) -> dict:
    """
    Calculate total monetary value of benefits.
    
    Returns:
    {
        "total_one_time": float,
        "total_annual_recurring": float,
        "total_in_kind_equivalent": float,
        "grand_total": float,
        "breakdown_by_category": {
            "health": float,
            "education": float,
            "agriculture": float,
            ...
        }
    }
    """
    pass
```

**Stacking Map Storage (S3)**:
- Path: `s3://nitisarathi-schemes/stacking_map.json`
- Contains compatibility matrix and exclusivity rules

**Optimization Approach**:
- Use integer linear programming (ILP) for applicant assignment
- Objective: Maximize total benefit value
- Constraints: One applicant per scheme, respect exclusivity rules, document availability


### Agent 4: Document Optimizer Agent

**Responsibility**: Deduplicate documents, map to schemes, pre-validate, and generate consolidated checklist.

**Inputs**:
- Sequenced roadmap from Strategist Agent
- Family Graph from DynamoDB
- Session ID from Supervisor

**Outputs**:
- Consolidated document checklist with status
- Document-to-scheme mapping
- Validation results
- Stored in DynamoDB

**Key Functions**:

```python
def generate_document_checklist(roadmap: list, family_graph: dict) -> dict:
    """
    Extract and deduplicate documents across all schemes.
    
    Returns:
    {
        "documents": [
            {
                "document_name": str,
                "required_for_schemes": [str],  # List of scheme IDs
                "held_by_member": str | None,  # Member ID if already held
                "status": "held" | "missing",
                "where_to_obtain": str | None,  # If missing
                "validation_status": "valid" | "invalid" | "not_checked",
                "validation_notes": str | None
            }
        ],
        "total_documents_needed": int,
        "documents_already_held": int,
        "documents_to_obtain": int
    }
    """
    pass

def deduplicate_documents(document_list: list) -> list:
    """
    Remove duplicate documents and merge requirements.
    
    Example: "Aadhaar Card" required by 5 schemes → Single entry with 5 scheme IDs
    """
    pass

def validate_document(document_name: str, member: dict, scheme_requirements: dict) -> dict:
    """
    Pre-validate that held document meets scheme requirements.
    
    Checks:
    - Document not expired
    - Document type matches requirement (e.g., "Caste Certificate" must be from competent authority)
    - Document belongs to correct family member
    
    Returns:
    {
        "valid": bool,
        "issues": [str],  # List of validation failures
        "corrective_action": str | None
    }
    """
    pass

def load_document_registry() -> dict:
    """
    Load document metadata from S3.
    
    Registry contains:
    {
        "documents": [
            {
                "document_name": str,
                "issuing_authority": str,
                "validity_period": str | None,
                "where_to_obtain": str,
                "typical_processing_time": str,
                "cost": float | None
            }
        ]
    }
    """
    pass
```

**Document Registry Storage (S3)**:
- Path: `s3://nitisarathi-schemes/document_registry.json`
- Contains metadata for all government documents

**Deduplication Logic**:
1. Normalize document names (e.g., "Aadhar", "Aadhaar Card" → "Aadhaar Card")
2. Group by normalized name
3. Merge scheme requirements into single entry
4. Check family graph for document availability


### Agent 5: Output Agent

**Responsibility**: Generate Benefit Card PDF, Roadmap PDF, and text summary.

**Inputs**:
- Sequenced roadmap from Strategist Agent
- Document checklist from Doc Optimizer Agent
- Benefit quantification from Strategist Agent
- Family Graph from DynamoDB
- Session ID from Supervisor

**Outputs**:
- Benefit Card PDF stored in S3
- Roadmap PDF stored in S3
- Text summary returned to Supervisor
- Output metadata stored in DynamoDB

**Key Functions**:

```python
def generate_benefit_card(family_graph: dict, roadmap: list, benefits: dict) -> bytes:
    """
    Generate visual Benefit Card PDF.
    
    Layout:
    - Header: Family name, location
    - Total benefit value (large, prominent)
    - Scheme list with icons by category
    - QR code linking to detailed roadmap
    
    Returns PDF bytes.
    """
    pass

def generate_roadmap_pdf(roadmap: list, checklist: dict, family_graph: dict) -> bytes:
    """
    Generate detailed roadmap PDF.
    
    Sections:
    1. Executive Summary (total benefits, timeline)
    2. Step-by-step application sequence
    3. Document checklist with status
    4. Office contact information
    5. Important deadlines
    
    Returns PDF bytes.
    """
    pass

def generate_text_summary(roadmap: list, benefits: dict) -> str:
    """
    Generate concise text summary for voice output.
    
    Format:
    - Total benefit value
    - Number of eligible schemes
    - Top 3 priority schemes
    - Next steps
    
    Max 500 words, suitable for text-to-speech.
    """
    pass

def upload_to_s3(session_id: str, file_type: str, content: bytes) -> str:
    """
    Upload generated file to S3 and return URL.
    
    Path: s3://nitisarathi-outputs/{session_id}/{file_type}.pdf
    """
    pass
```

**PDF Generation**:
- Use ReportLab or WeasyPrint for PDF generation
- Include visual elements: icons for scheme categories, color coding for priority
- Ensure Hindi/Marathi text rendering support

**Output Storage (S3)**:
- Benefit Card: `s3://nitisarathi-outputs/{session_id}/benefit_card.pdf`
- Roadmap: `s3://nitisarathi-outputs/{session_id}/roadmap.pdf`
- Retention: 90 days


### Agent 6: Supervisor Agent

**Responsibility**: Orchestrate the multi-agent pipeline, handle errors, and manage zero-match re-routing.

**Inputs**:
- User request from API Gateway
- Session ID (new or existing)

**Outputs**:
- Final outputs (Benefit Card URL, Roadmap URL, text summary)
- Error messages if pipeline fails

**Key Functions**:

```python
def orchestrate_pipeline(session_id: str) -> dict:
    """
    Execute the complete agent pipeline.
    
    Flow:
    1. Invoke Intake Agent → Get Family Graph
    2. Invoke Logic Agent → Get eligible schemes
    3. Check for zero matches → Re-route if needed
    4. Invoke Strategist Agent → Get optimized roadmap
    5. Invoke Doc Optimizer Agent → Get document checklist
    6. Invoke Output Agent → Get final outputs
    
    Returns:
    {
        "status": "success" | "error",
        "benefit_card_url": str,
        "roadmap_url": str,
        "text_summary": str,
        "error_message": str | None
    }
    """
    pass

def handle_zero_matches(session_id: str, family_graph: dict, near_misses: list) -> dict:
    """
    Handle case where no schemes match.
    
    Actions:
    1. Check if Family Graph is complete
    2. If incomplete → Re-invoke Intake Agent for more info
    3. If complete → Present near-miss schemes
    4. If no near-misses → Provide general guidance
    
    Returns guidance message.
    """
    pass

def handle_agent_error(agent_name: str, error: Exception, session_id: str) -> dict:
    """
    Handle agent failures with retry logic.
    
    Retry strategy:
    - Retry up to 3 times with exponential backoff
    - Log error to CloudWatch
    - If all retries fail → Return error to user
    """
    pass

def update_session_state(session_id: str, agent_name: str, data: dict) -> None:
    """
    Store intermediate results in DynamoDB.
    
    Schema:
    {
        "session_id": str (partition key),
        "timestamp": str (sort key),
        "agent": str,
        "data": dict,
        "status": "in_progress" | "complete" | "failed"
    }
    """
    pass

def invoke_agent(agent_name: str, input_data: dict) -> dict:
    """
    Invoke a Lambda function for a specific agent using Bedrock Agents framework.
    """
    pass
```

**Error Handling Strategy**:
- Transient errors (timeouts, throttling) → Retry with exponential backoff
- Data errors (invalid Family Graph) → Return to Intake Agent
- Service unavailability (Bedrock, S3) → Use cached data or inform user
- Zero matches → Re-route to gather more info or present near-misses

**Session State Management (DynamoDB)**:
- Table: `nitisarathi-sessions`
- Partition key: `session_id`
- Sort key: `timestamp`
- Attributes: `agent`, `data`, `status`, `error_message`
- TTL: 90 days


## Data Models

### Family Graph Schema

```json
{
  "family_id": "string (UUID)",
  "session_id": "string (UUID)",
  "created_at": "ISO 8601 timestamp",
  "location": {
    "state": "string",
    "district": "string",
    "block": "string",
    "village": "string",
    "pin_code": "string (6 digits)"
  },
  "members": [
    {
      "member_id": "string (UUID)",
      "name": "string",
      "age": "integer",
      "gender": "male | female | other",
      "relationship": "self | spouse | child | parent | sibling | other",
      "education": "illiterate | primary | secondary | higher_secondary | graduate | postgraduate",
      "occupation": "farmer | laborer | student | unemployed | employed | self_employed",
      "documents_held": [
        "string (document names)"
      ],
      "disability": "boolean",
      "disability_type": "string | null"
    }
  ],
  "household": {
    "income_sources": [
      {
        "source": "agriculture | wage_labor | business | pension | other",
        "amount": "float (INR)",
        "frequency": "daily | monthly | annual"
      }
    ],
    "total_annual_income": "float (INR)",
    "assets": {
      "land_acres": "float",
      "irrigated_land_acres": "float",
      "livestock": [
        "string (animal types)"
      ],
      "vehicles": [
        "string (vehicle types)"
      ],
      "housing_type": "kuccha | semi_pucca | pucca",
      "electricity_connection": "boolean",
      "toilet": "boolean"
    },
    "ration_card_type": "APL | BPL | Antyodaya | None",
    "caste_category": "General | OBC | SC | ST"
  }
}
```

### Scheme Rule Schema

```json
{
  "scheme_id": "string (UUID)",
  "scheme_name": "string",
  "scheme_name_hi": "string (Hindi)",
  "scheme_name_mr": "string (Marathi)",
  "category": "health | education | agriculture | housing | employment | social_security | women_child",
  "level": "central | state",
  "state": "string | null (for state schemes)",
  "description": "string",
  "eligibility_code": "string (Python code)",
  "eligibility_criteria_text": "string (natural language)",
  "benefit_amount": "float | string (if variable)",
  "benefit_type": "one_time | recurring | in_kind",
  "benefit_frequency": "string | null (for recurring)",
  "required_documents": [
    "string (document names)"
  ],
  "application_deadline": "string | null (ISO 8601 or 'ongoing')",
  "office_location": "string (office type: Gram Panchayat, Tehsil, District)",
  "office_contact": {
    "phone": "string",
    "email": "string",
    "address": "string"
  },
  "prerequisites": [
    "string (scheme IDs that must be approved first)"
  ],
  "mutually_exclusive_with": [
    "string (scheme IDs that cannot be combined)"
  ],
  "source_url": "string (official scheme page)",
  "last_updated": "ISO 8601 timestamp"
}
```

### Eligibility Result Schema

```json
{
  "session_id": "string (UUID)",
  "evaluated_at": "ISO 8601 timestamp",
  "eligible_schemes": [
    {
      "scheme_id": "string",
      "scheme_name": "string",
      "matched_member_id": "string",
      "matched_member_name": "string",
      "benefit_amount": "float",
      "benefit_type": "string",
      "eligibility_method": "code | llm",
      "eligibility_rationale": "string",
      "confidence": "float (0-1, for LLM method)"
    }
  ],
  "near_miss_schemes": [
    {
      "scheme_id": "string",
      "scheme_name": "string",
      "potential_member_id": "string",
      "missing_requirement": "string",
      "missing_document": "string | null",
      "how_to_obtain": "string"
    }
  ],
  "ineligible_schemes": [
    {
      "scheme_id": "string",
      "scheme_name": "string",
      "reason": "string"
    }
  ]
}
```

### Roadmap Schema

```json
{
  "session_id": "string (UUID)",
  "generated_at": "ISO 8601 timestamp",
  "total_benefit": {
    "one_time": "float (INR)",
    "annual_recurring": "float (INR)",
    "in_kind_equivalent": "float (INR)",
    "grand_total": "float (INR)"
  },
  "steps": [
    {
      "step_number": "integer",
      "scheme_id": "string",
      "scheme_name": "string",
      "applicant_member_id": "string",
      "applicant_name": "string",
      "benefit_amount": "float (INR)",
      "benefit_type": "string",
      "deadline": "string | null",
      "priority": "high | medium | low",
      "office_location": "string",
      "office_contact": {
        "phone": "string",
        "address": "string"
      },
      "required_documents": [
        "string"
      ],
      "prerequisite_of": [
        "string (scheme IDs)"
      ],
      "estimated_processing_time": "string"
    }
  ],
  "document_checklist": {
    "documents": [
      {
        "document_name": "string",
        "required_for_schemes": ["string"],
        "held_by_member": "string | null",
        "status": "held | missing",
        "where_to_obtain": "string | null",
        "validation_status": "valid | invalid | not_checked",
        "validation_notes": "string | null"
      }
    ],
    "total_documents_needed": "integer",
    "documents_already_held": "integer",
    "documents_to_obtain": "integer"
  }
}
```

### Session State Schema (DynamoDB)

```json
{
  "session_id": "string (partition key)",
  "timestamp": "string (sort key, ISO 8601)",
  "agent": "intake | logic | strategist | doc_optimizer | output | supervisor",
  "status": "in_progress | complete | failed",
  "data": "object (agent-specific data)",
  "error_message": "string | null",
  "ttl": "integer (Unix timestamp for 90-day expiry)"
}
```


## API Specifications

### REST API Endpoints

The NitiSarathi system exposes a REST API via Amazon API Gateway for frontend and external system integration.

#### Base URL
```
https://api.nitisarathi.gov.in/v1
```

#### Authentication
All endpoints require API key authentication via `x-api-key` header.

#### Endpoint 1: Start New Session

**POST** `/sessions`

Creates a new session and returns a session ID.

**Request:**
```json
{
  "language": "hi | mr | en",
  "interface_type": "voice | text"
}
```

**Response (200 OK):**
```json
{
  "session_id": "uuid",
  "status": "active",
  "created_at": "ISO 8601 timestamp",
  "message": "Session started. Please provide family information."
}
```

**Error Responses:**
- 400 Bad Request: Invalid language or interface type
- 500 Internal Server Error: Session creation failed

#### Endpoint 2: Submit User Input

**POST** `/sessions/{session_id}/input`

Submits user input (voice or text) to the Intake Agent.

**Request (Text Input):**
```json
{
  "type": "text",
  "content": "मेरे परिवार में 5 सदस्य हैं",
  "language": "hi"
}
```

**Request (Voice Input):**
```json
{
  "type": "voice",
  "content": "base64-encoded audio bytes",
  "language": "hi",
  "audio_format": "wav | mp3 | ogg"
}
```

**Response (200 OK):**
```json
{
  "session_id": "uuid",
  "agent_response": "धन्यवाद। कृपया प्रत्येक सदस्य की उम्र बताएं।",
  "agent_response_audio": "base64-encoded audio (if voice interface)",
  "family_graph_complete": false,
  "next_action": "continue_intake"
}
```

**Error Responses:**
- 404 Not Found: Session ID not found
- 400 Bad Request: Invalid input format
- 500 Internal Server Error: Processing failed

#### Endpoint 3: Get Session Status

**GET** `/sessions/{session_id}/status`

Retrieves the current status of a session.

**Response (200 OK):**
```json
{
  "session_id": "uuid",
  "status": "intake | processing | complete | failed",
  "current_agent": "intake | logic | strategist | doc_optimizer | output",
  "progress_percentage": 60,
  "created_at": "ISO 8601 timestamp",
  "updated_at": "ISO 8601 timestamp",
  "error_message": null
}
```

**Error Responses:**
- 404 Not Found: Session ID not found

#### Endpoint 4: Trigger Pipeline Execution

**POST** `/sessions/{session_id}/execute`

Triggers the multi-agent pipeline after intake is complete.

**Request:**
```json
{
  "confirm_family_graph": true
}
```

**Response (202 Accepted):**
```json
{
  "session_id": "uuid",
  "status": "processing",
  "message": "Pipeline execution started. Check status for updates."
}
```

**Error Responses:**
- 404 Not Found: Session ID not found
- 400 Bad Request: Family graph incomplete
- 500 Internal Server Error: Pipeline execution failed

#### Endpoint 5: Get Results

**GET** `/sessions/{session_id}/results`

Retrieves final outputs (Benefit Card, Roadmap, Summary).

**Response (200 OK):**
```json
{
  "session_id": "uuid",
  "status": "complete",
  "results": {
    "benefit_card_url": "https://s3.amazonaws.com/nitisarathi-outputs/{session_id}/benefit_card.pdf",
    "roadmap_url": "https://s3.amazonaws.com/nitisarathi-outputs/{session_id}/roadmap.pdf",
    "text_summary": "आपका परिवार 12 योजनाओं के लिए पात्र है। कुल लाभ: ₹2,45,000...",
    "total_benefit": {
      "one_time": 150000,
      "annual_recurring": 95000,
      "grand_total": 245000
    },
    "eligible_schemes_count": 12,
    "near_miss_schemes_count": 3,
    "top_priority_schemes": [
      {
        "scheme_name": "प्रधानमंत्री आवास योजना",
        "benefit_amount": 120000,
        "applicant_name": "राम कुमार"
      }
    ]
  }
}
```

**Error Responses:**
- 404 Not Found: Session ID not found
- 425 Too Early: Results not ready yet (status != complete)
- 500 Internal Server Error: Result retrieval failed

#### Endpoint 6: Ask FAQ Question

**POST** `/faq`

Queries the FAQ system (Amazon Q) for scheme-related questions.

**Request:**
```json
{
  "question": "प्रधानमंत्री आवास योजना के लिए आवेदन कैसे करें?",
  "language": "hi"
}
```

**Response (200 OK):**
```json
{
  "answer": "प्रधानमंत्री आवास योजना के लिए आवेदन...",
  "source_documents": [
    {
      "title": "PMAY Application Guide",
      "url": "https://pmaymis.gov.in/..."
    }
  ],
  "confidence": 0.92
}
```

**Error Responses:**
- 400 Bad Request: Invalid question format
- 404 Not Found: No answer found
- 500 Internal Server Error: FAQ system unavailable

#### Endpoint 7: Delete Session

**DELETE** `/sessions/{session_id}`

Deletes a session and all associated data.

**Response (204 No Content)**

**Error Responses:**
- 404 Not Found: Session ID not found
- 500 Internal Server Error: Deletion failed

### API Gateway Configuration

**Throttling:**
- Rate limit: 1000 requests per second
- Burst limit: 2000 requests

**CORS:**
- Allowed origins: `https://nitisarathi.gov.in`, `https://app.nitisarathi.gov.in`
- Allowed methods: GET, POST, DELETE
- Allowed headers: Content-Type, x-api-key

**Request Validation:**
- Enable request body validation against JSON schemas
- Reject malformed requests with 400 Bad Request

**Response Caching:**
- Cache GET `/sessions/{session_id}/status` for 5 seconds
- Cache GET `/faq` responses for 1 hour
- No caching for other endpoints

**Logging:**
- Enable CloudWatch Logs for all requests
- Log level: INFO
- Include request ID, IP address, user agent, response time


## Deployment Architecture

### AWS Infrastructure Overview

The system uses a serverless architecture deployed across multiple AWS services in the `ap-south-1` (Mumbai) region for low latency to Indian users.

### Lambda Function Configurations

#### Intake Agent Lambda
- **Function Name:** `nitisarathi-intake-agent`
- **Runtime:** Python 3.11
- **Memory:** 1024 MB
- **Timeout:** 60 seconds
- **Concurrency:** Reserved 50, Max 500
- **Environment Variables:**
  - `BEDROCK_MODEL_ID`: `anthropic.claude-3-sonnet-20240229-v1:0`
  - `BHASHINI_API_KEY`: (from Secrets Manager)
  - `DYNAMODB_TABLE`: `nitisarathi-sessions`
  - `S3_BUCKET`: `nitisarathi-schemes`
- **Layers:** 
  - AWS SDK for Python (boto3)
  - Audio processing libraries (pydub, librosa)
- **VPC:** No VPC (public internet access for Bhashini API)

#### Logic Agent Lambda
- **Function Name:** `nitisarathi-logic-agent`
- **Runtime:** Python 3.11
- **Memory:** 2048 MB
- **Timeout:** 120 seconds
- **Concurrency:** Reserved 50, Max 500
- **Environment Variables:**
  - `BEDROCK_MODEL_ID`: `anthropic.claude-3-sonnet-20240229-v1:0`
  - `BEDROCK_KB_ID`: (Knowledge Base ID)
  - `DYNAMODB_TABLE`: `nitisarathi-sessions`
  - `S3_BUCKET`: `nitisarathi-schemes`
  - `SCHEME_RULES_PREFIX`: `rules/`
- **Layers:**
  - AWS SDK for Python (boto3)
  - NumPy, Pandas for data processing
- **VPC:** No VPC

#### Strategist Agent Lambda
- **Function Name:** `nitisarathi-strategist-agent`
- **Runtime:** Python 3.11
- **Memory:** 2048 MB
- **Timeout:** 90 seconds
- **Concurrency:** Reserved 50, Max 500
- **Environment Variables:**
  - `BEDROCK_MODEL_ID`: `anthropic.claude-3-sonnet-20240229-v1:0`
  - `DYNAMODB_TABLE`: `nitisarathi-sessions`
  - `S3_BUCKET`: `nitisarathi-schemes`
  - `STACKING_MAP_KEY`: `stacking_map.json`
- **Layers:**
  - AWS SDK for Python (boto3)
  - OR-Tools for optimization
- **VPC:** No VPC

#### Document Optimizer Agent Lambda
- **Function Name:** `nitisarathi-doc-optimizer-agent`
- **Runtime:** Python 3.11
- **Memory:** 1024 MB
- **Timeout:** 60 seconds
- **Concurrency:** Reserved 50, Max 500
- **Environment Variables:**
  - `DYNAMODB_TABLE`: `nitisarathi-sessions`
  - `S3_BUCKET`: `nitisarathi-schemes`
  - `DOC_REGISTRY_KEY`: `document_registry.json`
- **Layers:**
  - AWS SDK for Python (boto3)
- **VPC:** No VPC

#### Output Agent Lambda
- **Function Name:** `nitisarathi-output-agent`
- **Runtime:** Python 3.11
- **Memory:** 2048 MB
- **Timeout:** 90 seconds
- **Concurrency:** Reserved 50, Max 500
- **Environment Variables:**
  - `DYNAMODB_TABLE`: `nitisarathi-sessions`
  - `S3_OUTPUT_BUCKET`: `nitisarathi-outputs`
- **Layers:**
  - AWS SDK for Python (boto3)
  - ReportLab for PDF generation
  - Pillow for image processing
- **VPC:** No VPC

#### Supervisor Agent Lambda
- **Function Name:** `nitisarathi-supervisor-agent`
- **Runtime:** Python 3.11
- **Memory:** 1024 MB
- **Timeout:** 300 seconds (5 minutes for full pipeline)
- **Concurrency:** Reserved 100, Max 1000
- **Environment Variables:**
  - `DYNAMODB_TABLE`: `nitisarathi-sessions`
  - `INTAKE_LAMBDA`: `nitisarathi-intake-agent`
  - `LOGIC_LAMBDA`: `nitisarathi-logic-agent`
  - `STRATEGIST_LAMBDA`: `nitisarathi-strategist-agent`
  - `DOC_OPTIMIZER_LAMBDA`: `nitisarathi-doc-optimizer-agent`
  - `OUTPUT_LAMBDA`: `nitisarathi-output-agent`
  - `MAX_RETRIES`: `3`
- **Layers:**
  - AWS SDK for Python (boto3)
- **VPC:** No VPC

### IAM Roles and Policies

#### Lambda Execution Role: `NitiSarathiLambdaExecutionRole`

**Managed Policies:**
- `AWSLambdaBasicExecutionRole` (CloudWatch Logs)

**Inline Policy: `NitiSarathiLambdaPolicy`**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:Retrieve"
      ],
      "Resource": [
        "arn:aws:bedrock:ap-south-1::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0",
        "arn:aws:bedrock:ap-south-1:ACCOUNT_ID:knowledge-base/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::nitisarathi-schemes/*",
        "arn:aws:s3:::nitisarathi-outputs/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:Query",
        "dynamodb:DeleteItem"
      ],
      "Resource": "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/nitisarathi-sessions"
    },
    {
      "Effect": "Allow",
      "Action": [
        "lambda:InvokeFunction"
      ],
      "Resource": "arn:aws:lambda:ap-south-1:ACCOUNT_ID:function:nitisarathi-*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "transcribe:StartStreamTranscription"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "polly:SynthesizeSpeech"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue"
      ],
      "Resource": "arn:aws:secretsmanager:ap-south-1:ACCOUNT_ID:secret:nitisarathi/*"
    }
  ]
}
```

### DynamoDB Configuration

**Table 1: `nitisarathi-sessions`**

**Attributes:**
- `session_id` (String, Partition Key)
- `timestamp` (String, Sort Key)
- `agent` (String)
- `status` (String)
- `data` (Map)
- `error_message` (String)
- `ttl` (Number, TTL attribute)

**Capacity:**
- Billing Mode: On-Demand (auto-scaling)
- Read/Write capacity: Auto-scaled based on load

**TTL:**
- Enabled on `ttl` attribute
- Automatic deletion after 90 days

**Global Secondary Indexes:**
- None (queries by partition key only)

**Encryption:**
- Encryption at rest: Enabled (AWS managed key)

**Table 2: `nitisarathi-schemes`**

**Purpose:** Fast access to scheme data for UI display and eligibility checks.

**Attributes:**
- `scheme_id` (String, Partition Key)
- All scheme fields from JSON (name, category, eligibility, benefits, etc.)

**Capacity:**
- Billing Mode: On-Demand (PAY_PER_REQUEST)

**Operations (via `utils/scheme_db.py`):**
- `save_scheme_to_db()`: Save/update scheme
- `get_scheme()`: Fast lookup by ID
- `list_schemes()`: List all with optional category filter
- `sync_s3_to_dynamodb()`: Sync from S3 to DynamoDB
- `create_schemes_table()`: Create table if not exists

**Sync Strategy:**
- Primary source: S3 JSON files
- Sync to DynamoDB for fast queries
- Can scrape and enrich from myscheme.gov.in using `utils/scheme_scraper.py`

### S3 Bucket Configuration

#### Bucket 1: `nitisarathi-schemes`
- **Purpose:** Store scheme rules, stacking map, document registry
- **Versioning:** Enabled
- **Encryption:** SSE-S3 (AES-256)
- **Lifecycle Policy:** None (permanent storage)
- **Public Access:** Blocked
- **CORS:** Not required

#### Bucket 2: `nitisarathi-outputs`
- **Purpose:** Store generated PDFs (Benefit Cards, Roadmaps)
- **Versioning:** Disabled
- **Encryption:** SSE-S3 (AES-256)
- **Lifecycle Policy:** Delete objects after 90 days
- **Public Access:** Blocked (pre-signed URLs for access)
- **CORS:** Enabled for frontend access

### Amazon Bedrock Configuration

**Foundation Model:**
- Model ID: `anthropic.claude-3-sonnet-20240229-v1:0`
- Region: `ap-south-1`
- Model access: Enabled via AWS Console

**Knowledge Base:**
- Name: `nitisarathi-scheme-kb`
- Data Source: S3 bucket `nitisarathi-schemes/kb-data/`
- Embedding Model: `amazon.titan-embed-text-v1`
- Vector Store: OpenSearch Serverless
- Chunking Strategy: Fixed-size (300 tokens, 20% overlap)
- Sync Schedule: Daily at 2 AM IST

### OpenSearch Serverless Configuration

**Collection Name:** `nitisarathi-vectors`
**Collection Type:** Vector search
**Capacity:** Auto-scaled (0.5-10 OCUs)
**Encryption:** AWS managed key
**Network Access:** VPC endpoints (not required for Lambda in public subnet)
**Data Access Policy:** Allow Bedrock Knowledge Base to read/write

### Secrets Manager

**Secret Name:** `nitisarathi/bhashini-api-key`
**Secret Type:** Other type of secret
**Secret Value:** JSON with key `api_key`
**Rotation:** Manual (no auto-rotation)

### Deployment Process

**Infrastructure as Code:** AWS CDK (Python)

**Deployment Steps:**
1. Deploy S3 buckets and upload scheme data
2. Deploy DynamoDB table with TTL enabled
3. Deploy OpenSearch Serverless collection
4. Create Bedrock Knowledge Base and sync data
5. Deploy Lambda functions with layers
6. Configure IAM roles and policies
7. Deploy API Gateway with endpoints
8. Configure CloudWatch alarms and dashboards
9. Deploy Streamlit frontend to EC2 or ECS Fargate

**CI/CD Pipeline:**
- Source: GitHub repository
- Build: AWS CodeBuild
- Deploy: AWS CodePipeline
- Stages: Dev → Staging → Production
- Approval: Manual approval before production deployment

**Environment Variables Management:**
- Store in AWS Systems Manager Parameter Store
- Inject into Lambda functions at deployment time
- Separate parameters for dev/staging/prod environments


## Security & Privacy

### Data Protection Measures

**Encryption at Rest:**
- DynamoDB: AWS managed encryption (AES-256)
- S3: Server-side encryption (SSE-S3)
- OpenSearch Serverless: AWS managed encryption
- Lambda environment variables: Encrypted with AWS KMS

**Encryption in Transit:**
- All API calls use HTTPS/TLS 1.2+
- Inter-service communication within AWS uses TLS
- Bhashini API calls use HTTPS

**Data Retention:**
- Session data: 90 days (automatic deletion via DynamoDB TTL)
- Generated PDFs: 90 days (S3 lifecycle policy)
- CloudWatch Logs: 1 year retention
- Audit logs: 1 year retention

**Data Deletion:**
- Users can request immediate deletion via DELETE `/sessions/{session_id}`
- Deletion removes all data from DynamoDB, S3, and CloudWatch Logs
- Soft delete: Mark as deleted, hard delete after 7 days

### PII Handling

**PII Data Collected:**
- Family member names
- Ages and dates of birth
- Aadhaar numbers (if provided)
- Income details
- Asset information
- Location (village, district, state)

**PII Protection:**
- No PII stored in CloudWatch Logs (redacted before logging)
- Aadhaar numbers masked in logs (show only last 4 digits)
- No PII sent to third-party services except Bhashini (voice transcription only)
- Bedrock LLM calls: PII included but not stored by AWS (per Bedrock data policy)

**PII Minimization:**
- Collect only necessary data for eligibility checks
- Do not store full Aadhaar numbers (store hash for verification)
- Do not collect biometric data

**Consent:**
- Users must accept privacy policy before starting session
- Clear disclosure of data usage and retention
- Option to delete data at any time

### Access Control

**API Authentication:**
- API Gateway requires `x-api-key` header for all requests
- API keys issued to authorized CSC operators and frontend applications
- API keys rotated every 90 days
- Rate limiting per API key (1000 req/sec)

**IAM Policies:**
- Least privilege principle for all Lambda functions
- No cross-account access
- No public access to S3 buckets or DynamoDB tables
- Service-to-service authentication via IAM roles

**Frontend Access:**
- Streamlit app requires login (username/password)
- Session-based authentication (JWT tokens)
- Role-based access: CSC Operator, Admin, Auditor
- Admin role: Can view all sessions, manage scheme data
- Auditor role: Read-only access to audit logs

**Audit Logging:**
- All API requests logged to CloudWatch
- Log includes: timestamp, session ID, endpoint, IP address, user agent, response status
- Eligibility decisions logged with rationale
- Admin actions logged (scheme data updates, user management)

### Compliance

**Data Residency:**
- All data stored in AWS `ap-south-1` (Mumbai) region
- No cross-region data transfer
- Complies with Indian data localization requirements

**Regulatory Compliance:**
- IT Act 2000 (Information Technology Act)
- SPDI Rules 2011 (Sensitive Personal Data or Information)
- Aadhaar Act 2016 (if Aadhaar data is collected)
- Digital Personal Data Protection Act 2023 (when enforced)

**Security Best Practices:**
- OWASP Top 10 mitigation
- Regular security audits and penetration testing
- Vulnerability scanning of Lambda functions and dependencies
- Dependency updates for security patches

**Incident Response:**
- Security incident response plan documented
- Breach notification within 72 hours (per DPDP Act)
- Incident logging and post-mortem analysis
- Contact: security@nitisarathi.gov.in


## Performance Requirements

### Latency Targets

**API Endpoints:**
- POST `/sessions`: < 500ms (p95)
- POST `/sessions/{session_id}/input`: < 3 seconds (p95) for text, < 5 seconds (p95) for voice
- GET `/sessions/{session_id}/status`: < 200ms (p95)
- POST `/sessions/{session_id}/execute`: < 30 seconds (p95) for full pipeline
- GET `/sessions/{session_id}/results`: < 1 second (p95)
- POST `/faq`: < 2 seconds (p95)

**Agent Execution Times:**
- Intake Agent: < 3 seconds per interaction
- Logic Agent: < 10 seconds for 80 schemes
- Strategist Agent: < 8 seconds for optimization
- Doc Optimizer Agent: < 5 seconds
- Output Agent: < 10 seconds for PDF generation
- Supervisor Agent: < 30 seconds for full pipeline orchestration

**Voice Processing:**
- Audio format conversion: WebM/OGG to WAV (browser audio to Transcribe format)
- Bhashini ASR: < 2 seconds for 10-second audio clip
- Amazon Transcribe (fallback): < 3 seconds for 10-second audio clip
- Amazon Polly TTS: < 1 second for 100-word response
- Supported input formats: WebM, OGG, MP3, WAV, M4A (auto-detected)

### Throughput Expectations

**Concurrent Sessions:**
- Target: 100 concurrent sessions (baseline)
- Peak: 1000 concurrent sessions (during campaign periods)
- Sessions per hour: 1000 (baseline), 10,000 (peak)

**API Request Rate:**
- Baseline: 100 requests/second
- Peak: 1000 requests/second
- Burst: 2000 requests/second (handled by API Gateway throttling)

**Lambda Concurrency:**
- Supervisor Agent: 100 reserved, 1000 max
- Other Agents: 50 reserved, 500 max each
- Total concurrent Lambda executions: 3100 max

**DynamoDB Throughput:**
- On-Demand mode: Auto-scales to handle load
- Expected: 100 WCU, 200 RCU (baseline)
- Peak: 1000 WCU, 2000 RCU

**S3 Request Rate:**
- Scheme data reads: 100 requests/second
- PDF uploads: 50 requests/second
- PDF downloads: 100 requests/second

### Scalability Considerations

**Horizontal Scaling:**
- Lambda functions scale automatically based on invocation rate
- No manual intervention required for scaling
- API Gateway handles request distribution

**Vertical Scaling:**
- Lambda memory can be increased if needed (up to 10 GB)
- DynamoDB on-demand mode scales capacity automatically
- OpenSearch Serverless scales OCUs based on load

**Bottleneck Mitigation:**
- Bedrock API rate limits: 100 requests/minute per model
  - Mitigation: Implement exponential backoff and retry logic
  - Mitigation: Request quota increase from AWS if needed
- Bhashini API rate limits: Unknown (external service)
  - Mitigation: Fallback to Amazon Transcribe
  - Mitigation: Cache common transcriptions
- Lambda cold starts: 1-3 seconds
  - Mitigation: Reserved concurrency keeps functions warm
  - Mitigation: Provisioned concurrency for critical functions (Supervisor)

**Load Testing:**
- Conduct load tests before production launch
- Simulate 1000 concurrent sessions
- Identify and address bottlenecks
- Test failover scenarios (Bhashini → Transcribe)

### Cost Optimization

**Lambda:**
- Use ARM64 architecture (Graviton2) for 20% cost savings
- Right-size memory allocation based on profiling
- Minimize cold starts with reserved concurrency

**Bedrock:**
- Use Claude 3 Sonnet (mid-tier) instead of Opus for cost efficiency
- Implement prompt caching for repeated queries
- Batch requests where possible

**S3:**
- Use S3 Intelligent-Tiering for scheme data (infrequent access)
- Lifecycle policy to delete old outputs after 90 days
- Compress PDFs to reduce storage costs

**DynamoDB:**
- On-Demand mode for variable load (no over-provisioning)
- Use TTL for automatic deletion (no manual cleanup costs)

**OpenSearch Serverless:**
- Right-size OCU allocation based on query volume
- Use efficient indexing strategies to minimize storage

**Estimated Monthly Cost (1000 sessions/day):**
- Lambda: $200
- Bedrock: $500
- DynamoDB: $50
- S3: $20
- OpenSearch: $100
- API Gateway: $30
- CloudWatch: $20
- **Total: ~$920/month**


## Monitoring & Observability

### CloudWatch Metrics

#### Lambda Metrics (per function)
- **Invocations:** Count of function invocations
- **Duration:** Execution time (p50, p95, p99)
- **Errors:** Count of failed invocations
- **Throttles:** Count of throttled invocations
- **ConcurrentExecutions:** Number of concurrent executions
- **IteratorAge:** Age of last record processed (for stream-based invocations)

#### Custom Metrics
- **SessionsStarted:** Count of new sessions created (per hour)
- **SessionsCompleted:** Count of sessions that completed successfully
- **SessionsFailed:** Count of sessions that failed
- **EligibleSchemesFound:** Average number of eligible schemes per session
- **ZeroMatchSessions:** Count of sessions with zero eligible schemes
- **PipelineExecutionTime:** End-to-end pipeline duration (p50, p95, p99)
- **BhashiniAPILatency:** Bhashini API response time
- **BhashiniAPIFailures:** Count of Bhashini API failures (triggers fallback)
- **BedrockAPILatency:** Bedrock API response time
- **BedrockAPIThrottles:** Count of Bedrock API throttles

#### API Gateway Metrics
- **Count:** Total number of API requests
- **4XXError:** Count of client errors (400-499)
- **5XXError:** Count of server errors (500-599)
- **Latency:** API response time (p50, p95, p99)
- **IntegrationLatency:** Backend (Lambda) response time

#### DynamoDB Metrics
- **ConsumedReadCapacityUnits:** Read capacity consumed
- **ConsumedWriteCapacityUnits:** Write capacity consumed
- **UserErrors:** Count of client-side errors (e.g., validation failures)
- **SystemErrors:** Count of server-side errors
- **ThrottledRequests:** Count of throttled requests

#### S3 Metrics
- **NumberOfObjects:** Total objects in buckets
- **BucketSizeBytes:** Total storage used
- **AllRequests:** Total S3 API requests
- **4xxErrors:** Client errors
- **5xxErrors:** Server errors

### CloudWatch Alarms

#### Critical Alarms (PagerDuty notification)
1. **HighErrorRate:** Lambda error rate > 5% for 5 minutes
2. **PipelineFailures:** SessionsFailed > 10 in 5 minutes
3. **APIGateway5XXErrors:** 5XX errors > 10 in 5 minutes
4. **DynamoDBThrottling:** ThrottledRequests > 5 in 5 minutes
5. **BedrockAPIFailures:** Bedrock API errors > 10 in 5 minutes

#### Warning Alarms (Email notification)
1. **HighLatency:** Pipeline execution time > 45 seconds (p95) for 10 minutes
2. **LowEligibilityRate:** EligibleSchemesFound < 3 (average) for 30 minutes
3. **HighZeroMatchRate:** ZeroMatchSessions > 20% of total sessions for 30 minutes
4. **BhashiniAPIHighFailureRate:** Bhashini failures > 30% for 10 minutes
5. **LambdaColdStarts:** Cold start duration > 5 seconds for 10 minutes
6. **DynamoDBHighLatency:** DynamoDB query latency > 100ms (p95) for 10 minutes

### CloudWatch Dashboards

#### Dashboard 1: System Overview
- Total sessions (today, this week, this month)
- Success rate (completed / started)
- Average eligible schemes per session
- Pipeline execution time (p50, p95, p99)
- API request rate (requests/minute)
- Error rate (errors/minute)

#### Dashboard 2: Agent Performance
- Invocation count per agent (bar chart)
- Execution time per agent (line chart)
- Error rate per agent (line chart)
- Concurrent executions per agent (line chart)

#### Dashboard 3: Infrastructure Health
- Lambda concurrent executions (all functions)
- DynamoDB consumed capacity (read/write)
- S3 request rate and error rate
- Bedrock API latency and throttles
- API Gateway latency and error rate

#### Dashboard 4: Business Metrics
- Sessions by language (Hindi, Marathi, English)
- Sessions by interface type (voice, text)
- Top 10 most matched schemes
- Average benefit amount per session
- Zero-match sessions (count and percentage)
- Near-miss schemes (most common missing requirements)

### Logging Strategy

**Log Levels:**
- **ERROR:** Unrecoverable errors, exceptions
- **WARN:** Recoverable errors, fallback triggers, retries
- **INFO:** Normal operations, agent invocations, eligibility decisions
- **DEBUG:** Detailed execution traces (disabled in production)

**Structured Logging:**
- Use JSON format for all logs
- Include: timestamp, session_id, agent_name, log_level, message, metadata
- Example:
```json
{
  "timestamp": "2024-01-15T10:30:45Z",
  "session_id": "abc-123",
  "agent": "logic",
  "level": "INFO",
  "message": "Eligibility check completed",
  "metadata": {
    "eligible_schemes": 12,
    "near_miss_schemes": 3,
    "execution_time_ms": 8500
  }
}
```

**Log Retention:**
- Application logs: 1 year
- Audit logs: 1 year
- Debug logs: 7 days (if enabled)

### Distributed Tracing

**AWS X-Ray Integration:**
- Enable X-Ray tracing for all Lambda functions
- Trace API Gateway → Lambda → Bedrock → DynamoDB → S3
- Visualize end-to-end request flow
- Identify bottlenecks and latency sources

**Trace Annotations:**
- session_id: Unique session identifier
- agent_name: Current agent executing
- scheme_count: Number of schemes evaluated
- eligibility_method: code | llm

**Trace Sampling:**
- Sample 100% of requests in dev/staging
- Sample 10% of requests in production (reduce costs)
- Sample 100% of failed requests

### Alerting and Notifications

**Notification Channels:**
- **Critical Alarms:** PagerDuty (24/7 on-call)
- **Warning Alarms:** Email to ops team
- **Daily Reports:** Email summary of key metrics

**Escalation Policy:**
1. Critical alarm triggers PagerDuty alert
2. On-call engineer acknowledges within 15 minutes
3. If not acknowledged, escalate to senior engineer
4. If not resolved within 1 hour, escalate to engineering manager


## Error Scenarios

### Agent-Specific Error Handling

#### Intake Agent Errors

**Error 1: Voice Transcription Failure (Bhashini API)**
- **Cause:** Bhashini API timeout, rate limit, or service unavailable
- **Detection:** HTTP 5XX response or timeout after 10 seconds
- **Handling:**
  1. Log warning: "Bhashini API failed, falling back to Amazon Transcribe"
  2. Retry with Amazon Transcribe
  3. If Transcribe also fails, ask user to switch to text input
  4. Increment `BhashiniAPIFailures` metric
- **User Message:** "Voice recognition is temporarily unavailable. Please type your response or try again."

**Error 2: Incomplete Family Graph**
- **Cause:** User provides insufficient information, LLM fails to extract entities
- **Detection:** Family Graph validation fails (missing required fields)
- **Handling:**
  1. Identify missing fields
  2. Ask targeted follow-up questions
  3. Retry entity extraction with clarified information
  4. If still incomplete after 3 attempts, inform user
- **User Message:** "I need a bit more information. Can you tell me [specific missing field]?"

**Error 3: Language Detection Failure**
- **Cause:** Mixed language input, unclear language
- **Detection:** Language confidence score < 0.7
- **Handling:**
  1. Ask user to confirm language preference
  2. Default to Hindi if no response
  3. Log warning with detected language and confidence
- **User Message:** "Which language would you prefer? Hindi, Marathi, or English?"

#### Logic Agent Errors

**Error 4: Scheme Rules Load Failure**
- **Cause:** S3 bucket unavailable, corrupted JSON files
- **Detection:** S3 GetObject fails or JSON parsing error
- **Handling:**
  1. Retry S3 read with exponential backoff (3 attempts)
  2. If all retries fail, use cached rules from previous load (if available)
  3. If no cache, return error to Supervisor
  4. Log error with scheme file path
- **User Message:** "We're experiencing technical difficulties. Please try again in a few minutes."

**Error 5: Rule Execution Exception**
- **Cause:** Malformed rule code, unexpected Family Graph structure
- **Detection:** Python exception during `exec()` or `eval()`
- **Handling:**
  1. Log error with rule ID and exception details
  2. Fall back to LLM-based eligibility check
  3. Mark eligibility result as "llm_fallback"
  4. Alert ops team to fix rule code
- **User Message:** (No user-facing message, handled transparently)

**Error 6: Bedrock API Throttling**
- **Cause:** Exceeded Bedrock API rate limits (100 req/min)
- **Detection:** HTTP 429 response from Bedrock
- **Handling:**
  1. Implement exponential backoff (1s, 2s, 4s, 8s)
  2. Retry up to 5 times
  3. If all retries fail, return partial results with warning
  4. Increment `BedrockAPIThrottles` metric
- **User Message:** "Processing is taking longer than usual. Please wait..."

**Error 7: Zero Eligible Schemes**
- **Cause:** Family doesn't qualify for any schemes
- **Detection:** `eligible_schemes` list is empty
- **Handling:**
  1. Check if Family Graph is complete
  2. If incomplete, return to Intake Agent for more info
  3. If complete, present near-miss schemes
  4. If no near-misses, provide general guidance
  5. Increment `ZeroMatchSessions` metric
- **User Message:** "Based on the information provided, we couldn't find eligible schemes. However, you're close to qualifying for [near-miss schemes]. You need [missing requirement]."

#### Strategist Agent Errors

**Error 8: Optimization Failure**
- **Cause:** Infeasible constraint problem, OR-Tools solver timeout
- **Detection:** Solver returns INFEASIBLE or times out after 30 seconds
- **Handling:**
  1. Log error with constraint details
  2. Fall back to greedy heuristic (assign highest-value schemes first)
  3. Mark result as "heuristic_fallback"
  4. Alert ops team to review constraints
- **User Message:** (No user-facing message, handled transparently)

**Error 9: Stacking Map Load Failure**
- **Cause:** S3 unavailable, corrupted stacking map JSON
- **Detection:** S3 GetObject fails or JSON parsing error
- **Handling:**
  1. Retry S3 read (3 attempts)
  2. If all retries fail, assume no stacking constraints (conservative)
  3. Log warning
- **User Message:** (No user-facing message, handled transparently)

#### Document Optimizer Agent Errors

**Error 10: Document Registry Load Failure**
- **Cause:** S3 unavailable, corrupted registry JSON
- **Detection:** S3 GetObject fails or JSON parsing error
- **Handling:**
  1. Retry S3 read (3 attempts)
  2. If all retries fail, skip document metadata (no "where to obtain" info)
  3. Log warning
- **User Message:** "Document details are temporarily unavailable. Please check with your local office."

**Error 11: Document Validation Failure**
- **Cause:** Invalid document format, missing validation rules
- **Detection:** Validation function throws exception
- **Handling:**
  1. Log error with document name and exception
  2. Mark document as "not_checked"
  3. Continue processing other documents
- **User Message:** (No user-facing message, document marked as not validated)

#### Output Agent Errors

**Error 12: PDF Generation Failure**
- **Cause:** ReportLab exception, missing fonts, memory limit
- **Detection:** Exception during PDF generation
- **Handling:**
  1. Log error with stack trace
  2. Retry with simplified PDF template (no images, basic formatting)
  3. If still fails, generate plain text output instead
  4. Alert ops team
- **User Message:** "PDF generation failed. Here's a text summary instead: [summary]"

**Error 13: S3 Upload Failure**
- **Cause:** S3 bucket unavailable, permission denied, network timeout
- **Detection:** S3 PutObject fails
- **Handling:**
  1. Retry upload with exponential backoff (3 attempts)
  2. If all retries fail, store PDF in DynamoDB as base64 (temporary)
  3. Background job retries S3 upload later
  4. Log error and alert ops team
- **User Message:** "Your results are ready, but download links are temporarily unavailable. Please try again in a few minutes."

#### Supervisor Agent Errors

**Error 14: Agent Invocation Timeout**
- **Cause:** Agent Lambda function times out (exceeds configured timeout)
- **Detection:** Lambda invocation returns timeout error
- **Handling:**
  1. Log error with agent name and timeout duration
  2. Retry agent invocation (up to 2 retries)
  3. If all retries fail, mark session as failed
  4. Increment `SessionsFailed` metric
  5. Alert ops team if timeout rate > 5%
- **User Message:** "Processing is taking longer than expected. Please try again later."

**Error 15: DynamoDB Write Failure**
- **Cause:** DynamoDB unavailable, throttling, validation error
- **Detection:** DynamoDB PutItem/UpdateItem fails
- **Handling:**
  1. Retry with exponential backoff (5 attempts)
  2. If all retries fail, log error and continue (data loss risk)
  3. Alert ops team immediately
- **User Message:** "We're experiencing technical difficulties. Your session may not be saved."

### System-Wide Error Handling

**Error 16: Bedrock Knowledge Base Unavailable**
- **Cause:** OpenSearch Serverless down, Bedrock KB sync failure
- **Detection:** Bedrock Retrieve API returns error
- **Handling:**
  1. Fall back to direct S3 reads for scheme data
  2. Use cached scheme data if available
  3. Log error and alert ops team
  4. Continue with degraded functionality
- **User Message:** (No user-facing message, handled transparently)

**Error 17: Lambda Cold Start Timeout**
- **Cause:** Lambda initialization takes > 10 seconds (large dependencies)
- **Detection:** Lambda invocation duration > timeout
- **Handling:**
  1. Use reserved concurrency to keep functions warm
  2. Optimize Lambda package size (remove unused dependencies)
  3. Use Lambda layers for common dependencies
  4. Monitor cold start metrics
- **User Message:** "Processing is starting. Please wait..."

**Error 18: API Gateway Rate Limit Exceeded**
- **Cause:** Client exceeds 1000 req/sec rate limit
- **Detection:** API Gateway returns 429 Too Many Requests
- **Handling:**
  1. Return 429 with Retry-After header
  2. Log client IP and API key
  3. If repeated violations, temporarily block API key
- **User Message:** "Too many requests. Please wait and try again."

### Error Recovery Strategies

**Retry Logic:**
- Transient errors (timeouts, throttling): Exponential backoff (1s, 2s, 4s, 8s, 16s)
- Max retries: 3 for data operations, 5 for API calls
- Jitter: Add random delay (0-1s) to prevent thundering herd

**Circuit Breaker:**
- If Bhashini API fails > 50% for 5 minutes, open circuit (use Transcribe only)
- If Bedrock API fails > 50% for 5 minutes, open circuit (use cached data)
- Circuit closes after 10 minutes of no failures

**Graceful Degradation:**
- If PDF generation fails, provide text summary
- If optimization fails, use greedy heuristic
- If Knowledge Base unavailable, use direct S3 reads
- If voice processing fails, fall back to text input

**Dead Letter Queue (DLQ):**
- Configure DLQ for all Lambda functions
- Failed invocations sent to SQS DLQ
- Background job processes DLQ and retries
- Alert ops team if DLQ depth > 10

**Health Checks:**
- API Gateway health check endpoint: GET `/health`
- Returns 200 OK if all critical services are healthy
- Returns 503 Service Unavailable if any critical service is down
- Checks: DynamoDB, S3, Bedrock, Lambda


## Frontend Specifications

### React Application Architecture

**Deployment:**
- Hosted on AWS S3 + CloudFront (static SPA)
- CloudFront distribution for global CDN
- Domain: Via CloudFront URL or custom domain
- SSL/TLS: AWS Certificate Manager

**Technology Stack:**
- Framework: React 18 + Vite
- Styling: TailwindCSS with custom theme
- Language: JavaScript/JSX
- HTTP Client: Axios for API calls
- Audio Recording: Browser MediaRecorder API
- Build: Vite with production optimization

**State Management:**
- React useState/useContext for component state
- API session ID stored in localStorage
- Conversation history maintained in React state

### UI Components

#### Component 1: Language Selection Screen

**Layout:**
- Welcome message: "नमस्ते! Welcome to NitiSarathi"
- Subtitle: "Your personal government benefits advisor"
- Language selection buttons (large, prominent):
  - हिंदी (Hindi)
  - मराठी (Marathi)
  - English
- Privacy policy link (footer)

**Behavior:**
- On language selection, call POST `/sessions` with selected language
- Store session_id in session_state
- Navigate to chat interface

**Code Structure:**
```python
def render_language_selection():
    st.title("नमस्ते! Welcome to NitiSarathi")
    st.subheader("Your personal government benefits advisor")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("हिंदी", key="hindi", use_container_width=True):
            start_session("hi")
    with col2:
        if st.button("मराठी", key="marathi", use_container_width=True):
            start_session("mr")
    with col3:
        if st.button("English", key="english", use_container_width=True):
            start_session("en")
```

#### Component 2: Chat Interface

**Layout:**
- Header: NitiSarathi logo, language indicator, session ID
- Chat container: Scrollable message history
  - Agent messages: Left-aligned, light blue background
  - User messages: Right-aligned, light green background
- Input area: Text input box + voice button + send button
- Progress indicator: Shows current agent (Intake, Logic, etc.)

**Message Format:**
- Timestamp (small, gray)
- Sender name (Agent / You)
- Message text (supports Hindi/Marathi Unicode)
- Audio playback button (for agent voice responses)

**Behavior:**
- Text input: On Enter or Send button click, call POST `/sessions/{session_id}/input`
- Voice input: On microphone button click, record audio, send as base64
- Display agent response in chat
- Auto-scroll to latest message
- Show typing indicator while waiting for response

**Code Structure:**
```python
def render_chat_interface():
    st.header("NitiSarathi Chat")
    
    # Display conversation history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if msg.get("audio"):
                st.audio(msg["audio"])
    
    # Input area
    user_input = st.chat_input("Type your message...")
    if user_input:
        send_message(user_input, "text")
    
    # Voice input button
    if st.button("🎤 Voice Input"):
        record_and_send_audio()
```

#### Component 3: Progress Indicator

**Layout:**
- Horizontal progress bar with 5 stages:
  1. Collecting Information (Intake Agent)
  2. Checking Eligibility (Logic Agent)
  3. Optimizing Benefits (Strategist Agent)
  4. Preparing Documents (Doc Optimizer Agent)
  5. Generating Results (Output Agent)
- Current stage highlighted in green
- Completed stages: checkmark icon
- Pending stages: gray

**Behavior:**
- Poll GET `/sessions/{session_id}/status` every 2 seconds
- Update progress bar based on `current_agent` field
- Show estimated time remaining

**Code Structure:**
```python
def render_progress_indicator():
    status = get_session_status()
    stages = ["Intake", "Logic", "Strategist", "Doc Optimizer", "Output"]
    current_stage = stages.index(status["current_agent"])
    
    st.progress(status["progress_percentage"] / 100)
    
    cols = st.columns(5)
    for i, stage in enumerate(stages):
        with cols[i]:
            if i < current_stage:
                st.success(f"✓ {stage}")
            elif i == current_stage:
                st.info(f"⏳ {stage}")
            else:
                st.text(f"○ {stage}")
```

#### Component 4: Results Dashboard

**Layout:**
- **Section 1: Summary Card (Top)**
  - Total benefit amount (large, prominent): ₹2,45,000
  - Number of eligible schemes: 12
  - Number of near-miss schemes: 3
  - "Download Benefit Card" button
  - "Download Roadmap" button

- **Section 2: Eligible Schemes (Tabs)**
  - Tab 1: All Schemes (list view)
  - Tab 2: By Category (health, education, agriculture, etc.)
  - Tab 3: By Priority (high, medium, low)
  
  Each scheme card shows:
  - Scheme name (Hindi/Marathi/English)
  - Benefit amount
  - Applicant name
  - Deadline (if any)
  - Required documents (collapsible)

- **Section 3: Document Checklist**
  - Table with columns: Document Name, Status, Required For, Where to Obtain
  - Status indicators: ✓ Held, ✗ Missing
  - Filter: Show All / Show Missing Only

- **Section 4: Near-Miss Schemes**
  - List of schemes family almost qualifies for
  - Missing requirement highlighted
  - "How to obtain" link

**Behavior:**
- On "Download Benefit Card" click, fetch PDF from S3 URL and trigger download
- On "Download Roadmap" click, fetch PDF from S3 URL and trigger download
- Inline PDF preview using `streamlit-pdf-viewer`
- Collapsible sections for better mobile experience

**Code Structure:**
```python
def render_results_dashboard():
    results = get_session_results()
    
    # Summary Card
    st.metric("Total Benefits", f"₹{results['total_benefit']['grand_total']:,.0f}")
    col1, col2 = st.columns(2)
    col1.metric("Eligible Schemes", results['eligible_schemes_count'])
    col2.metric("Near-Miss Schemes", results['near_miss_schemes_count'])
    
    col1, col2 = st.columns(2)
    with col1:
        st.download_button("📄 Download Benefit Card", 
                          data=fetch_pdf(results['benefit_card_url']),
                          file_name="benefit_card.pdf")
    with col2:
        st.download_button("📋 Download Roadmap", 
                          data=fetch_pdf(results['roadmap_url']),
                          file_name="roadmap.pdf")
    
    # Eligible Schemes Tabs
    tab1, tab2, tab3 = st.tabs(["All Schemes", "By Category", "By Priority"])
    with tab1:
        render_scheme_list(results['eligible_schemes'])
    with tab2:
        render_schemes_by_category(results['eligible_schemes'])
    with tab3:
        render_schemes_by_priority(results['eligible_schemes'])
    
    # Document Checklist
    st.subheader("Document Checklist")
    render_document_table(results['document_checklist'])
    
    # Near-Miss Schemes
    if results['near_miss_schemes_count'] > 0:
        st.subheader("Almost Eligible")
        render_near_miss_schemes(results['near_miss_schemes'])
```

#### Component 5: FAQ Search

**Layout:**
- Search bar: "Ask a question about schemes..."
- Search button
- Results area: Answer text + source documents

**Behavior:**
- On search, call POST `/faq` with question
- Display answer with confidence score
- Show source documents as clickable links
- If no answer found, suggest contacting CSC operator

**Code Structure:**
```python
def render_faq_search():
    st.subheader("Have a question?")
    question = st.text_input("Ask about any government scheme...")
    
    if st.button("Search"):
        with st.spinner("Searching..."):
            answer = search_faq(question)
            if answer:
                st.success(answer['answer'])
                st.caption(f"Confidence: {answer['confidence']:.0%}")
                with st.expander("Sources"):
                    for doc in answer['source_documents']:
                        st.markdown(f"- [{doc['title']}]({doc['url']})")
            else:
                st.warning("No answer found. Please contact your CSC operator.")
```

### Responsive Design

**Desktop (> 1024px):**
- Two-column layout: Chat on left (60%), Progress/Results on right (40%)
- Full-width results dashboard

**Tablet (768px - 1024px):**
- Single-column layout
- Chat interface full-width
- Results dashboard full-width below chat

**Mobile (< 768px):**
- Single-column layout
- Simplified chat interface (no sidebar)
- Collapsible sections in results dashboard
- Larger touch targets for buttons

### Accessibility

**WCAG 2.1 Level AA Compliance:**
- Color contrast ratio: Minimum 4.5:1 for text
- Keyboard navigation: All interactive elements accessible via Tab key
- Screen reader support: ARIA labels for all components
- Focus indicators: Visible focus outline on all interactive elements
- Alt text: Descriptive alt text for all images and icons

**Language Support:**
- Unicode support for Hindi (Devanagari) and Marathi scripts
- Font: Noto Sans Devanagari for Hindi/Marathi, Roboto for English
- Right-to-left (RTL) support: Not required (Hindi/Marathi are LTR)

**Voice Interface Accessibility:**
- Large microphone button for easy touch
- Visual feedback during recording (pulsing animation)
- Audio playback controls (play, pause, volume)
- Transcript display for voice responses

### Performance Optimization

**Frontend Performance:**
- Lazy loading: Load results dashboard only after pipeline completes
- Image optimization: Compress logos and icons (WebP format)
- Code splitting: Separate bundles for chat and results components
- Caching: Cache API responses in session_state (avoid redundant calls)

**API Call Optimization:**
- Debounce text input (wait 500ms after user stops typing)
- Batch status checks (poll every 2 seconds, not on every render)
- Pre-fetch PDFs in background while user views results

**Target Metrics:**
- Initial page load: < 2 seconds
- Time to interactive: < 3 seconds
- API response rendering: < 500ms


## Testing Strategy

### Testing Approach

The NitiSarathi system uses a dual testing approach combining unit tests for specific examples and edge cases with property-based tests for universal correctness properties. This ensures both concrete bug detection and general correctness verification across all inputs.

### Unit Testing

**Scope:**
- Individual agent functions
- Data model validation
- API endpoint handlers
- Error handling paths
- Integration points between agents

**Framework:** pytest 7.4+

**Coverage Target:** 80% code coverage minimum

**Test Organization:**
```
tests/
├── unit/
│   ├── test_intake_agent.py
│   ├── test_logic_agent.py
│   ├── test_strategist_agent.py
│   ├── test_doc_optimizer_agent.py
│   ├── test_output_agent.py
│   └── test_supervisor_agent.py
├── integration/
│   ├── test_pipeline_flow.py
│   ├── test_api_endpoints.py
│   └── test_error_recovery.py
└── property/
    ├── test_eligibility_properties.py
    ├── test_optimization_properties.py
    └── test_document_properties.py
```

#### Unit Test Examples

**Intake Agent Tests:**
```python
def test_build_family_graph_complete():
    """Test that complete conversation builds valid Family Graph"""
    conversation = [
        {"role": "user", "content": "मेरे परिवार में 5 सदस्य हैं"},
        {"role": "agent", "content": "कृपया उनकी उम्र बताएं"},
        {"role": "user", "content": "45, 40, 18, 15, 10"}
    ]
    graph = build_family_graph(conversation)
    assert len(graph["members"]) == 5
    assert all(m["age"] > 0 for m in graph["members"])

def test_transcribe_voice_bhashini_fallback():
    """Test fallback to Transcribe when Bhashini fails"""
    audio_bytes = load_test_audio("sample_hindi.wav")
    with mock.patch('bhashini_api.transcribe', side_effect=TimeoutError):
        text = transcribe_voice(audio_bytes, "hi")
        assert text is not None  # Transcribe should succeed
```

**Logic Agent Tests:**
```python
def test_execute_rule_code_simple():
    """Test deterministic rule execution"""
    rule_code = "member['age'] >= 60 and household['total_annual_income'] < 100000"
    family_graph = create_test_family_graph()
    member = family_graph["members"][0]  # Age 65, income 80000
    result = execute_rule_code(rule_code, family_graph, member)
    assert result == True

def test_detect_near_miss_one_document_away():
    """Test near-miss detection when one document is missing"""
    rule = load_test_scheme_rule("pmay")  # Requires income cert
    family_graph = create_test_family_graph(documents=["aadhaar", "ration_card"])
    near_miss = detect_near_miss(rule, family_graph)
    assert near_miss is not None
    assert near_miss["missing_document"] == "income_certificate"
```

**Strategist Agent Tests:**
```python
def test_optimize_scheme_assignments_max_benefit():
    """Test that optimization maximizes total benefit"""
    eligible_schemes = [
        {"scheme_id": "s1", "benefit_amount": 50000, "matched_member_id": "m1"},
        {"scheme_id": "s2", "benefit_amount": 30000, "matched_member_id": "m1"},
        {"scheme_id": "s3", "benefit_amount": 40000, "matched_member_id": "m2"}
    ]
    family_graph = create_test_family_graph(member_count=2)
    result = optimize_scheme_assignments(eligible_schemes, family_graph)
    assert result["total_benefit"] == 120000  # All schemes assigned

def test_sequence_applications_prerequisites_first():
    """Test that prerequisite schemes come before dependent schemes"""
    assignments = [
        {"scheme_id": "s1", "prerequisite_of": ["s2"]},
        {"scheme_id": "s2", "prerequisite_of": []}
    ]
    roadmap = sequence_applications(assignments, {}, create_test_family_graph())
    s1_index = next(i for i, s in enumerate(roadmap) if s["scheme_id"] == "s1")
    s2_index = next(i for i, s in enumerate(roadmap) if s["scheme_id"] == "s2")
    assert s1_index < s2_index
```

**Output Agent Tests:**
```python
def test_generate_benefit_card_pdf():
    """Test PDF generation with valid data"""
    family_graph = create_test_family_graph()
    roadmap = create_test_roadmap()
    benefits = {"grand_total": 245000}
    pdf_bytes = generate_benefit_card(family_graph, roadmap, benefits)
    assert len(pdf_bytes) > 0
    assert pdf_bytes[:4] == b'%PDF'  # Valid PDF header

def test_generate_text_summary_under_500_words():
    """Test that text summary is concise"""
    roadmap = create_test_roadmap(scheme_count=12)
    benefits = {"grand_total": 245000}
    summary = generate_text_summary(roadmap, benefits)
    word_count = len(summary.split())
    assert word_count <= 500
```
