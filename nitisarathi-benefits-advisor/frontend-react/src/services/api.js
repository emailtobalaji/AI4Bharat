/**
 * API service for NitiSarathi backend
 * Handles communication with the contract-driven orchestrator
 */
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json'
  },
  timeout: 60000 // 60 second timeout for LLM calls
})

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Extract meaningful error message
    const message = error.response?.data?.detail ||
                   error.response?.data?.message ||
                   error.message ||
                   'An error occurred'

    console.error('API Error:', message)
    return Promise.reject(new Error(message))
  }
)

// Session Management
export async function createSession(language = 'hi', userId = null) {
  const response = await api.post('/chat/session', {
    language,
    user_id: userId
  })
  return response.data
}

export async function getSession(sessionId) {
  const response = await api.get(`/chat/session/${sessionId}`)
  return response.data
}

export async function listSessions(limit = 20) {
  const response = await api.get('/chat/sessions', { params: { limit } })
  return response.data
}

export async function deleteSession(sessionId) {
  const response = await api.delete(`/chat/session/${sessionId}`)
  return response.data
}

/**
 * Send a chat message and get response from the orchestrator
 *
 * Response format (new contract-driven):
 * {
 *   status: 'PENDING' | 'COMPLETE' | 'ERROR',
 *   response: string,          // Question or explanation text
 *   stage: string,             // INTAKE, ELIGIBILITY, STACKING, DOCUMENT, COMPLETE
 *   progress: number,          // 0-100
 *   is_complete: boolean,      // Legacy compatibility
 *   pending_fields: string[],  // Fields needed (for PENDING status)
 *   final_schemes: array,      // Final schemes (for COMPLETE status)
 *   total_benefit: number,     // Total benefit amount (for COMPLETE status)
 *   documents_required: array, // Required documents (for COMPLETE status)
 *   roadmap_steps: array,      // Application steps (for COMPLETE status)
 *   near_miss_schemes: array   // Additional schemes user can qualify for
 * }
 */
export async function sendMessage(sessionId, message, language = 'hi', isVoice = false) {
  const response = await api.post('/chat/message', {
    session_id: sessionId,
    message,
    language,
    is_voice: isVoice
  })

  // Normalize response for both old and new formats
  const data = response.data
  return {
    status: data.status || (data.is_complete ? 'COMPLETE' : 'PENDING'),
    response: data.response || '',
    stage: data.stage || 'INTAKE',
    progress: data.progress || 0,
    is_complete: data.is_complete || data.status === 'COMPLETE',
    pending_fields: data.pending_fields || [],
    intake_progress: data.intake_progress || data.metadata?.intake_progress || null,
    final_schemes: data.final_schemes || null,
    total_benefit: data.total_benefit || null,
    documents_required: data.documents_required || null,
    roadmap_steps: data.roadmap_steps || null,
    near_miss_schemes: data.near_miss_schemes || null,
    alternate_schemes: data.alternate_schemes || null,
    benefit_breakdown: data.benefit_breakdown || null,
    application_plan: data.application_plan || null,
    optimization_summary: data.optimization_summary || null,
    metadata: data.metadata || {}
  }
}

// Schemes
export async function getSchemes({ category, level, search, page = 1, pageSize = 20 } = {}) {
  const params = new URLSearchParams()
  if (category) params.append('category', category)
  if (level) params.append('level', level)
  if (search) params.append('search', search)
  params.append('page', page)
  params.append('page_size', pageSize)

  const response = await api.get(`/schemes?${params.toString()}`)
  return response.data
}

export async function getScheme(schemeId) {
  const response = await api.get(`/schemes/${schemeId}`)
  return response.data
}

export async function getCategories() {
  const response = await api.get('/schemes/categories')
  return response.data
}

export async function checkSchemeEligibility(schemeId, sessionId) {
  const response = await api.get(`/schemes/${schemeId}/eligibility`, {
    params: { session_id: sessionId }
  })
  return response.data
}

// Voice
export async function transcribeAudio(audioBase64, language = 'hi', format = 'webm') {
  const response = await api.post('/voice/transcribe', {
    audio_base64: audioBase64,
    language,
    format
  })
  return response.data
}

export async function synthesizeSpeech(text, language = 'hi', voice = 'female') {
  const response = await api.post('/voice/synthesize', {
    text,
    language,
    voice
  })
  return response.data
}

export async function getSupportedLanguages() {
  const response = await api.get('/voice/languages')
  return response.data
}

// Pipeline (Legacy endpoints - kept for backward compatibility)
export async function runPipeline(sessionId, startStage = 'LOGIC') {
  const response = await api.post('/pipeline/run', {
    session_id: sessionId,
    start_stage: startStage
  })
  return response.data
}

export async function runPipelineAsync(sessionId, startStage = 'LOGIC') {
  const response = await api.post('/pipeline/run-async', {
    session_id: sessionId,
    start_stage: startStage
  })
  return response.data
}

export async function getPipelineStatus(sessionId) {
  const response = await api.get(`/pipeline/status/${sessionId}`)
  return response.data
}

/**
 * Get pipeline results for a completed session
 * Works with both old and new response formats
 */
export async function getPipelineResults(sessionId) {
  try {
    // Try the session endpoint first (which now includes results for complete sessions)
    const session = await getSession(sessionId)

    if (session.results || session.is_complete) {
      return {
        final_schemes: session.results?.final_schemes || [],
        total_benefit: session.results?.total_benefit || 0,
        documents_required: session.results?.documents_required || [],
        roadmap_steps: session.results?.roadmap_steps || [],
        near_miss_schemes: session.results?.near_miss_schemes || [],
        alternate_schemes: session.results?.alternate_schemes || [],
        benefit_breakdown: session.results?.benefit_breakdown || {},
        application_plan: session.results?.application_plan || [],
        optimization_summary: session.results?.optimization_summary || {},
        explanation: session.results?.explanation || '',
        profile: session.profile
      }
    }

    // Fall back to pipeline results endpoint
    const response = await api.get(`/pipeline/results/${sessionId}`)
    return response.data
  } catch (error) {
    console.error('Failed to get pipeline results:', error)
    throw error
  }
}

// Health Check
export async function healthCheck() {
  const response = await api.get('/health')
  return response.data
}

// Document Upload
export async function uploadDocument(sessionId, documentType, files) {
  const formData = new FormData()
  formData.append('session_id', sessionId)
  formData.append('document_type', documentType)

  // Handle both single file and array of files
  const fileArray = Array.isArray(files) ? files : [files]
  fileArray.forEach(file => {
    formData.append('files', file)
  })

  const response = await api.post('/documents/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
  return response.data
}

export async function getDocumentStatus(sessionId) {
  const response = await api.get(`/documents/status/${sessionId}`)
  return response.data
}

export async function deleteDocument(sessionId, documentType) {
  const response = await api.delete(`/documents/${sessionId}/${documentType}`)
  return response.data
}

export default api
