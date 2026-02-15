# Requirements Document: NitiSarathi Benefits Advisor

## Introduction

NitiSarathi is an AI-powered multi-agent system that acts as a personal government benefits advisor for rural Indian families. The system addresses the critical problem that while India has 700+ welfare schemes with Rs 15L+ crore annual outlay, utilization remains under 40%. Rural families leave Rs 1.5-3L per year unclaimed because they lack awareness of schemes they qualify for.

The system uses conversational AI (supporting Hindi, Marathi, and English via voice and text) to build comprehensive family profiles, runs deterministic eligibility checks against 50-80 government schemes, and generates actionable roadmaps with sequenced application steps, document checklists, and benefit quantification.

## Glossary

- **NitiSarathi_System**: The complete multi-agent benefits advisor platform
- **Family_Graph**: JSON representation of family structure, demographics, income, assets, and documents
- **Intake_Agent**: Agent 1 - Handles conversational data collection and Family Graph construction
- **Logic_Agent**: Agent 2 - Executes deterministic eligibility checks against scheme rules
- **Strategist_Agent**: Agent 3 - Performs scheme stacking, sequencing, optimization, and benefit quantification
- **Doc_Optimizer_Agent**: Agent 4 - Handles document deduplication, source mapping, and pre-validation
- **Output_Agent**: Agent 5 - Generates Benefit Card PDF, roadmap PDF, and text summaries
- **Supervisor_Agent**: Agent 6 - Orchestrates the multi-agent pipeline and handles error routing
- **Scheme_Rule**: Codified eligibility criteria for a government welfare scheme
- **Scheme_Stacking**: Identifying multiple schemes a family can apply for simultaneously
- **Near_Miss**: A scheme where the family is one document or criterion away from qualifying
- **Prerequisite_Chain**: Schemes that require approval from other schemes first
- **Benefit_Card**: PDF output summarizing eligible schemes and total benefit value
- **Bedrock_KB**: Amazon Bedrock Knowledge Base for RAG over scheme data
- **CSC_Operator**: Common Service Centre operator serving rural citizens
- **MyScheme**: Government portal myscheme.gov.in for scheme discovery

## Requirements

### Requirement 1: Multilingual Conversational Intake

**User Story:** As a rural citizen or CSC operator, I want to provide family information through natural conversation in Hindi, Marathi, or English via voice or text, so that I can easily share details without filling complex forms.

#### Acceptance Criteria

1. WHEN a user initiates a session, THE Intake_Agent SHALL support Hindi, Marathi, and English input
2. WHEN voice input is provided, THE Intake_Agent SHALL use Bhashini API for Hindi and Marathi ASR and translation
3. WHEN Bhashini API fails, THE Intake_Agent SHALL fall back to Amazon Transcribe for voice recognition
4. WHEN text input is provided, THE Intake_Agent SHALL process it directly without transcription
5. WHEN the Intake_Agent responds, THE Intake_Agent SHALL use Amazon Polly for text-to-speech output
6. WHEN collecting family information, THE Intake_Agent SHALL ask conversational questions to build the Family Graph
7. WHEN a user provides incomplete information, THE Intake_Agent SHALL ask follow-up questions to fill gaps
8. WHEN language is ambiguous, THE Intake_Agent SHALL detect and confirm the preferred language

### Requirement 2: Family Graph Construction

**User Story:** As the system, I want to build a comprehensive JSON representation of the family structure, so that I can accurately assess eligibility across all family members.

#### Acceptance Criteria

1. WHEN the Intake_Agent collects family data, THE Intake_Agent SHALL construct a Family_Graph in JSON format
2. THE Family_Graph SHALL include family member demographics (age, gender, relationship, education, occupation)
3. THE Family_Graph SHALL include household income details (sources, amounts, frequency)
4. THE Family_Graph SHALL include asset information (land, livestock, vehicles, housing)
5. THE Family_Graph SHALL include existing documents held by family members (Aadhaar, ration card, caste certificate, etc.)
6. THE Family_Graph SHALL include location data (state, district, block, village, pin code)
7. WHEN the Family_Graph is complete, THE Intake_Agent SHALL store it in Amazon DynamoDB with a unique session ID
8. WHEN the Family_Graph is stored, THE Intake_Agent SHALL pass the session ID to the Supervisor_Agent

### Requirement 3: Deterministic Eligibility Engine

**User Story:** As the system, I want to execute deterministic eligibility checks against government scheme rules, so that I can provide accurate and verifiable scheme matches.

#### Acceptance Criteria

1. WHEN the Logic_Agent receives a Family_Graph, THE Logic_Agent SHALL load Scheme_Rules from Amazon S3
2. THE Logic_Agent SHALL evaluate eligibility for 50-80 government schemes (central and Maharashtra state)
3. WHEN evaluating eligibility, THE Logic_Agent SHALL execute deterministic code-based rules
4. WHEN code-based rules are insufficient, THE Logic_Agent SHALL use LLM reasoning via Amazon Bedrock
5. WHEN a family member qualifies for a scheme, THE Logic_Agent SHALL record the match with the specific family member ID
6. WHEN a family member does not qualify, THE Logic_Agent SHALL record the reason for ineligibility
7. WHEN eligibility evaluation is complete, THE Logic_Agent SHALL return a list of eligible schemes with matched family members
8. THE Logic_Agent SHALL ensure all eligibility determinations are auditable and explainable

### Requirement 4: Near-Miss Detection

**User Story:** As a rural citizen, I want to know which schemes I almost qualify for, so that I can obtain missing documents and become eligible.

#### Acceptance Criteria

1. WHEN the Logic_Agent evaluates eligibility, THE Logic_Agent SHALL identify Near_Miss schemes
2. WHEN a scheme is a Near_Miss, THE Logic_Agent SHALL determine which single document or criterion is missing
3. WHEN a Near_Miss is detected, THE Logic_Agent SHALL record the missing requirement
4. WHEN Near_Miss detection is complete, THE Logic_Agent SHALL return a list of Near_Miss schemes with missing requirements
5. THE Logic_Agent SHALL prioritize Near_Miss schemes where the missing document is commonly available

### Requirement 5: Scheme Stacking and Prerequisite Detection

**User Story:** As the Strategist Agent, I want to identify schemes that can be applied for simultaneously and detect prerequisite chains, so that I can maximize family benefits and sequence applications correctly.

#### Acceptance Criteria

1. WHEN the Strategist_Agent receives eligible schemes, THE Strategist_Agent SHALL load the scheme stacking map from Amazon S3
2. WHEN analyzing schemes, THE Strategist_Agent SHALL identify schemes that can be applied for simultaneously
3. WHEN analyzing schemes, THE Strategist_Agent SHALL detect Prerequisite_Chain relationships
4. WHEN a Prerequisite_Chain is detected, THE Strategist_Agent SHALL record the dependency order
5. WHEN scheme stacking is identified, THE Strategist_Agent SHALL group compatible schemes together
6. THE Strategist_Agent SHALL ensure prerequisite schemes are sequenced before dependent schemes

### Requirement 6: Family-Level Applicant Optimization

**User Story:** As a rural family, I want the system to determine which family member should apply for each scheme, so that I can maximize total benefits and avoid conflicts.

#### Acceptance Criteria

1. WHEN multiple family members qualify for the same scheme, THE Strategist_Agent SHALL determine the optimal applicant
2. WHEN optimizing applicants, THE Strategist_Agent SHALL consider benefit amounts per family member
3. WHEN optimizing applicants, THE Strategist_Agent SHALL consider scheme exclusivity rules
4. WHEN optimizing applicants, THE Strategist_Agent SHALL consider document availability per family member
5. WHEN optimization is complete, THE Strategist_Agent SHALL assign each scheme to a specific family member
6. THE Strategist_Agent SHALL maximize total family benefit value across all scheme assignments

### Requirement 7: Application Sequencing and Roadmap Generation

**User Story:** As a rural citizen or CSC operator, I want a sequenced roadmap of which schemes to apply for in what order, so that I can efficiently navigate the application process.

#### Acceptance Criteria

1. WHEN the Strategist_Agent sequences applications, THE Strategist_Agent SHALL consider application deadlines
2. WHEN the Strategist_Agent sequences applications, THE Strategist_Agent SHALL consider Prerequisite_Chain dependencies
3. WHEN the Strategist_Agent sequences applications, THE Strategist_Agent SHALL group schemes by government office location
4. WHEN the Strategist_Agent sequences applications, THE Strategist_Agent SHALL prioritize high-value schemes
5. WHEN sequencing is complete, THE Strategist_Agent SHALL generate a step-by-step roadmap
6. THE roadmap SHALL include scheme name, applicant name, office location, deadline, and estimated benefit value
7. THE roadmap SHALL order applications to minimize travel and maximize efficiency

### Requirement 8: Benefit Quantification

**User Story:** As a rural family, I want to know the total monetary value of benefits I can receive, so that I understand the financial impact of applying for schemes.

#### Acceptance Criteria

1. WHEN the Strategist_Agent evaluates eligible schemes, THE Strategist_Agent SHALL calculate the monetary benefit for each scheme
2. WHEN benefits are one-time payments, THE Strategist_Agent SHALL record the lump sum amount
3. WHEN benefits are recurring, THE Strategist_Agent SHALL calculate annual value
4. WHEN benefits are in-kind, THE Strategist_Agent SHALL estimate monetary equivalent value
5. WHEN quantification is complete, THE Strategist_Agent SHALL sum total family benefits across all schemes
6. THE Strategist_Agent SHALL present benefit values in Indian Rupees (Rs)

### Requirement 9: Document Deduplication and Optimization

**User Story:** As a rural family, I want a consolidated list of unique documents needed across all schemes, so that I can gather documents efficiently without duplication.

#### Acceptance Criteria

1. WHEN the Doc_Optimizer_Agent receives eligible schemes, THE Doc_Optimizer_Agent SHALL extract document requirements for each scheme
2. WHEN extracting documents, THE Doc_Optimizer_Agent SHALL deduplicate identical documents across schemes
3. WHEN documents are deduplicated, THE Doc_Optimizer_Agent SHALL map each document to the schemes that require it
4. WHEN the family already holds a document, THE Doc_Optimizer_Agent SHALL mark it as available
5. WHEN a document is missing, THE Doc_Optimizer_Agent SHALL mark it as required and indicate where to obtain it
6. WHEN optimization is complete, THE Doc_Optimizer_Agent SHALL generate a consolidated document checklist
7. THE checklist SHALL indicate which documents are already held and which need to be obtained

### Requirement 10: Document Pre-Validation

**User Story:** As a CSC operator, I want the system to validate that documents meet scheme requirements, so that I can avoid application rejections due to invalid documents.

#### Acceptance Criteria

1. WHEN the Doc_Optimizer_Agent processes documents, THE Doc_Optimizer_Agent SHALL load document validation rules from Amazon S3
2. WHEN a document is marked as held, THE Doc_Optimizer_Agent SHALL check if it meets scheme-specific requirements
3. WHEN a document fails validation, THE Doc_Optimizer_Agent SHALL flag the issue and suggest corrective action
4. WHEN validation is complete, THE Doc_Optimizer_Agent SHALL mark documents as valid or invalid
5. THE Doc_Optimizer_Agent SHALL provide specific reasons for document invalidity

### Requirement 11: Benefit Card Generation

**User Story:** As a rural citizen, I want a visual summary card showing all schemes I qualify for and total benefits, so that I can quickly understand my eligibility.

#### Acceptance Criteria

1. WHEN the Output_Agent receives eligible schemes, THE Output_Agent SHALL generate a Benefit_Card in PDF format
2. THE Benefit_Card SHALL display family name and location
3. THE Benefit_Card SHALL list all eligible schemes with benefit amounts
4. THE Benefit_Card SHALL display total benefit value in large, prominent text
5. THE Benefit_Card SHALL include scheme categories (health, education, agriculture, housing, etc.)
6. THE Benefit_Card SHALL be formatted for printing on A4 paper
7. THE Benefit_Card SHALL use visual elements (icons, colors) for easy comprehension
8. WHEN the Benefit_Card is generated, THE Output_Agent SHALL store it in Amazon S3 with the session ID

### Requirement 12: Detailed Roadmap PDF Generation

**User Story:** As a rural citizen or CSC operator, I want a detailed PDF roadmap with step-by-step application instructions, so that I can follow the process systematically.

#### Acceptance Criteria

1. WHEN the Output_Agent generates the roadmap, THE Output_Agent SHALL create a PDF document
2. THE roadmap PDF SHALL include a sequenced list of schemes to apply for
3. FOR each scheme, THE roadmap SHALL include scheme name, applicant name, benefit amount, deadline, office location, and required documents
4. THE roadmap SHALL group schemes by office location where applicable
5. THE roadmap SHALL highlight prerequisite schemes that must be completed first
6. THE roadmap SHALL include contact information for relevant government offices
7. WHEN the roadmap PDF is generated, THE Output_Agent SHALL store it in Amazon S3 with the session ID

### Requirement 13: Text Summary Generation

**User Story:** As a rural citizen using voice interface, I want a concise text summary of my eligible schemes, so that I can hear the key information without reading documents.

#### Acceptance Criteria

1. WHEN the Output_Agent generates outputs, THE Output_Agent SHALL create a text summary
2. THE text summary SHALL list eligible schemes with benefit amounts
3. THE text summary SHALL state total benefit value
4. THE text summary SHALL mention top 3 priority schemes to apply for first
5. THE text summary SHALL be concise (under 500 words)
6. WHEN the text summary is generated, THE Output_Agent SHALL return it to the Supervisor_Agent for voice output

### Requirement 14: Multi-Agent Pipeline Orchestration

**User Story:** As the system, I want a supervisor agent to orchestrate the multi-agent pipeline, so that data flows correctly between agents and errors are handled gracefully.

#### Acceptance Criteria

1. WHEN a session starts, THE Supervisor_Agent SHALL invoke the Intake_Agent
2. WHEN the Intake_Agent completes, THE Supervisor_Agent SHALL invoke the Logic_Agent with the Family_Graph
3. WHEN the Logic_Agent completes, THE Supervisor_Agent SHALL invoke the Strategist_Agent with eligible schemes
4. WHEN the Strategist_Agent completes, THE Supervisor_Agent SHALL invoke the Doc_Optimizer_Agent with the roadmap
5. WHEN the Doc_Optimizer_Agent completes, THE Supervisor_Agent SHALL invoke the Output_Agent with all data
6. WHEN the Output_Agent completes, THE Supervisor_Agent SHALL return final outputs to the user
7. WHEN any agent fails, THE Supervisor_Agent SHALL log the error and attempt recovery
8. THE Supervisor_Agent SHALL maintain session state in Amazon DynamoDB throughout the pipeline

### Requirement 15: Zero-Match Re-Routing

**User Story:** As a rural citizen who doesn't qualify for any schemes, I want the system to provide helpful guidance, so that I understand why and what I can do.

#### Acceptance Criteria

1. WHEN the Logic_Agent finds zero eligible schemes, THE Supervisor_Agent SHALL detect the zero-match condition
2. WHEN zero matches are detected, THE Supervisor_Agent SHALL invoke the Intake_Agent to verify Family_Graph completeness
3. WHEN the Family_Graph is incomplete, THE Supervisor_Agent SHALL request additional information
4. WHEN the Family_Graph is complete and zero matches remain, THE Supervisor_Agent SHALL provide Near_Miss schemes
5. WHEN Near_Miss schemes exist, THE Supervisor_Agent SHALL explain what is needed to qualify
6. WHEN no Near_Miss schemes exist, THE Supervisor_Agent SHALL provide general guidance on scheme eligibility

### Requirement 16: Scheme Data Management via RAG

**User Story:** As the system, I want to retrieve scheme information using RAG over a knowledge base, so that I can access up-to-date scheme details and answer user questions.

#### Acceptance Criteria

1. THE NitiSarathi_System SHALL store scheme rules, descriptions, and FAQs in Amazon S3
2. THE NitiSarathi_System SHALL index scheme data in Amazon OpenSearch Serverless
3. THE NitiSarathi_System SHALL use Bedrock_KB for retrieval-augmented generation over scheme data
4. WHEN an agent needs scheme information, THE agent SHALL query the Bedrock_KB
5. WHEN a user asks a question about a scheme, THE NitiSarathi_System SHALL use Bedrock_KB to retrieve relevant information
6. WHEN scheme data is updated in S3, THE NitiSarathi_System SHALL re-index it in OpenSearch Serverless

### Requirement 17: Scheme FAQ Fallback

**User Story:** As a user with questions about schemes, I want to get answers from a FAQ system, so that I can understand scheme details without manual research.

#### Acceptance Criteria

1. WHEN a user asks a question not answered by the primary agents, THE Supervisor_Agent SHALL route the query to Amazon Q
2. WHEN Amazon Q receives a query, THE Amazon Q SHALL search the scheme FAQ knowledge base
3. WHEN Amazon Q finds an answer, THE Amazon Q SHALL return it to the Supervisor_Agent
4. WHEN the Supervisor_Agent receives an answer, THE Supervisor_Agent SHALL present it to the user
5. WHEN Amazon Q cannot answer, THE Supervisor_Agent SHALL inform the user and suggest contacting a CSC operator

### Requirement 18: Session State Management

**User Story:** As the system, I want to persist session state across the multi-agent pipeline, so that I can resume sessions and maintain data consistency.

#### Acceptance Criteria

1. WHEN a session starts, THE Supervisor_Agent SHALL create a unique session ID
2. WHEN any agent processes data, THE agent SHALL store intermediate results in Amazon DynamoDB with the session ID
3. WHEN an agent needs previous data, THE agent SHALL retrieve it from DynamoDB using the session ID
4. WHEN a session completes, THE Supervisor_Agent SHALL mark the session as complete in DynamoDB
5. WHEN a session fails, THE Supervisor_Agent SHALL mark the session as failed and store error details
6. THE NitiSarathi_System SHALL retain session data for 90 days for audit and debugging

### Requirement 19: REST API Interface

**User Story:** As a frontend application or external system, I want to interact with NitiSarathi via a REST API, so that I can integrate the benefits advisor into various interfaces.

#### Acceptance Criteria

1. THE NitiSarathi_System SHALL expose a REST API via Amazon API Gateway
2. THE API SHALL provide an endpoint to start a new session
3. THE API SHALL provide an endpoint to submit user input (voice or text)
4. THE API SHALL provide an endpoint to retrieve session status
5. THE API SHALL provide an endpoint to retrieve final outputs (Benefit Card, roadmap, summary)
6. THE API SHALL authenticate requests using API keys
7. THE API SHALL return responses in JSON format
8. WHEN an API request fails, THE API SHALL return appropriate HTTP status codes and error messages

### Requirement 20: Streamlit Frontend Interface

**User Story:** As a CSC operator or rural citizen, I want a web-based chat interface to interact with NitiSarathi, so that I can easily provide information and view results.

#### Acceptance Criteria

1. THE NitiSarathi_System SHALL provide a Streamlit-based web frontend
2. THE frontend SHALL display a chat interface for conversational input
3. THE frontend SHALL support text input in Hindi, Marathi, and English
4. THE frontend SHALL support voice input via browser microphone
5. THE frontend SHALL display agent responses in the chat interface
6. WHEN outputs are ready, THE frontend SHALL display the Benefit Card and roadmap in a results dashboard
7. THE frontend SHALL allow users to download the Benefit Card PDF and roadmap PDF
8. THE frontend SHALL display total benefit value prominently
9. THE frontend SHALL show the document checklist with status indicators

### Requirement 21: Serverless Compute Architecture

**User Story:** As a system administrator, I want the system to use serverless compute, so that it scales automatically and minimizes operational overhead.

#### Acceptance Criteria

1. THE NitiSarathi_System SHALL implement all agents as AWS Lambda functions
2. WHEN an agent is invoked, THE Lambda function SHALL execute the agent logic
3. WHEN Lambda functions need to communicate, THE Lambda functions SHALL use Amazon Bedrock Agents framework
4. THE Lambda functions SHALL have appropriate IAM roles for accessing S3, DynamoDB, Bedrock, and other AWS services
5. THE Lambda functions SHALL log execution details to Amazon CloudWatch
6. THE Lambda functions SHALL have timeout configurations appropriate for agent tasks

### Requirement 22: Scheme Coverage

**User Story:** As a rural citizen in Maharashtra, I want the system to cover both central and state schemes, so that I can discover all benefits I'm eligible for.

#### Acceptance Criteria

1. THE Logic_Agent SHALL evaluate eligibility for at least 50 central government schemes
2. THE Logic_Agent SHALL evaluate eligibility for at least 30 Maharashtra state schemes
3. THE scheme coverage SHALL include schemes across categories: health, education, agriculture, housing, employment, social security, and women/child welfare
4. WHEN new schemes are launched, THE NitiSarathi_System SHALL support adding them to the Scheme_Rule repository
5. THE NitiSarathi_System SHALL maintain scheme metadata including launch date, last updated date, and source URL

### Requirement 23: Audit and Explainability

**User Story:** As a system administrator or auditor, I want to trace how eligibility decisions were made, so that I can verify accuracy and debug issues.

#### Acceptance Criteria

1. WHEN the Logic_Agent makes an eligibility determination, THE Logic_Agent SHALL log the decision rationale
2. THE log SHALL include which Scheme_Rule was evaluated, which Family_Graph fields were used, and the outcome
3. WHEN LLM reasoning is used, THE Logic_Agent SHALL log the LLM prompt and response
4. THE NitiSarathi_System SHALL store audit logs in Amazon CloudWatch Logs
5. THE audit logs SHALL be searchable by session ID, scheme name, and family member ID
6. THE audit logs SHALL be retained for 1 year

### Requirement 24: Error Handling and Recovery

**User Story:** As a user, I want the system to handle errors gracefully and provide helpful feedback, so that I can complete my session even when issues occur.

#### Acceptance Criteria

1. WHEN an agent encounters an error, THE agent SHALL return an error code and message to the Supervisor_Agent
2. WHEN the Supervisor_Agent receives an error, THE Supervisor_Agent SHALL attempt to retry the agent invocation
3. WHEN retries fail, THE Supervisor_Agent SHALL log the error and inform the user
4. WHEN voice recognition fails, THE Intake_Agent SHALL ask the user to repeat or switch to text input
5. WHEN the Bedrock_KB is unavailable, THE agents SHALL fall back to cached scheme data in S3
6. WHEN DynamoDB is unavailable, THE Supervisor_Agent SHALL inform the user and suggest retrying later

### Requirement 25: Performance and Scalability

**User Story:** As a CSC operator serving multiple families, I want the system to respond quickly and handle concurrent sessions, so that I can serve citizens efficiently.

#### Acceptance Criteria

1. WHEN a user submits input, THE Intake_Agent SHALL respond within 3 seconds
2. WHEN the Logic_Agent evaluates eligibility, THE Logic_Agent SHALL complete within 10 seconds for 80 schemes
3. WHEN the complete pipeline executes, THE NitiSarathi_System SHALL generate outputs within 30 seconds
4. THE NitiSarathi_System SHALL support at least 100 concurrent sessions
5. WHEN load increases, THE Lambda functions SHALL scale automatically
6. THE NitiSarathi_System SHALL maintain performance under peak load (1000 sessions per hour)

### Requirement 26: Data Privacy and Security

**User Story:** As a rural citizen, I want my family data to be secure and private, so that sensitive information is protected.

#### Acceptance Criteria

1. WHEN family data is stored in DynamoDB, THE NitiSarathi_System SHALL encrypt data at rest
2. WHEN data is transmitted between services, THE NitiSarathi_System SHALL use TLS encryption
3. THE NitiSarathi_System SHALL not share family data with third parties
4. THE API SHALL require authentication for all endpoints
5. THE NitiSarathi_System SHALL implement least-privilege IAM policies for all services
6. WHEN a session is deleted, THE NitiSarathi_System SHALL remove all associated family data from DynamoDB and S3

### Requirement 27: Differentiators vs MyScheme

**User Story:** As a product owner, I want NitiSarathi to provide clear advantages over MyScheme.gov.in, so that users choose our platform.

#### Acceptance Criteria

1. THE NitiSarathi_System SHALL support conversational voice input in Hindi and Marathi, unlike MyScheme's form-based approach
2. THE NitiSarathi_System SHALL perform family-wide matching across all members, unlike MyScheme's individual-only matching
3. THE Logic_Agent SHALL use deterministic code execution for eligibility, unlike MyScheme's unverified LLM output
4. THE Strategist_Agent SHALL detect scheme stacking opportunities, which MyScheme does not provide
5. THE Strategist_Agent SHALL identify prerequisite chains, which MyScheme does not provide
6. THE Output_Agent SHALL generate a sequenced roadmap with documents, offices, and benefit values, unlike MyScheme's simple list
7. THE Strategist_Agent SHALL optimize which family member applies for each scheme, which MyScheme does not provide
8. THE Logic_Agent SHALL detect Near_Miss schemes, which MyScheme does not provide
