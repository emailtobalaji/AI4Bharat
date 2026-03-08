import { useState, useEffect, useRef } from 'react'
import ChatWindow from '../components/Chat/ChatWindow'
import ChatInput from '../components/Chat/ChatInput'
import ResultsDashboard from '../components/Results/ResultsDashboard'
import { sendMessage, getPipelineResults } from '../services/api'

function ChatPage({ session, sessionLoading, language, onSessionUpdate }) {
  const [messages, setMessages] = useState([])
  const [stage, setStage] = useState('INTAKE')
  const [progress, setProgress] = useState(0)
  const [isLoading, setIsLoading] = useState(false)
  const [results, setResults] = useState(null)
  const [isComplete, setIsComplete] = useState(false)
  const [pendingFields, setPendingFields] = useState([])
  const isLoadingRef = useRef(false)

  useEffect(() => {
    if (session) {
      setMessages(session.messages || [])
      setStage(session.stage || 'INTAKE')
      setIsComplete(session.is_complete || false)

      if (session.is_complete && session.session_id) {
        loadResults(session.session_id)
      }
    }
  }, [session])

  const loadResults = async (sessionId) => {
    try {
      const data = await getPipelineResults(sessionId)
      setResults(data)
    } catch (err) {
      console.error('Failed to load results:', err)
    }
  }

  const handleSendMessage = async (text, isVoice = false) => {
    if (!session?.session_id || isLoadingRef.current) return

    isLoadingRef.current = true
    setIsLoading(true)

    // Add user message immediately
    const userMessage = {
      role: 'user',
      content: text,
      timestamp: new Date().toISOString()
    }
    setMessages((prev) => [...prev, userMessage])

    try {
      const response = await sendMessage(session.session_id, text, language, isVoice)

      // Add assistant response
      const assistantMessage = {
        role: 'assistant',
        content: response.response,
        timestamp: new Date().toISOString(),
        status: response.status,
        pendingFields: response.pending_fields,
        metadata: response.metadata
      }
      setMessages((prev) => [...prev, assistantMessage])

      // Update stage and progress
      setStage(response.stage)
      setProgress(response.progress)

      // Track pending fields (for UI hints)
      if (response.pending_fields) {
        setPendingFields(response.pending_fields)
      }

      // Check if complete - handle both old and new response format
      const complete = response.status === 'COMPLETE' || response.is_complete
      if (complete) {
        setIsComplete(true)

        // If response contains results directly, use them
        if (response.final_schemes || response.total_benefit) {
          setResults({
            final_schemes: response.final_schemes || [],
            total_benefit: response.total_benefit || 0,
            documents_required: response.documents_required || [],
            roadmap_steps: response.roadmap_steps || [],
            near_miss_schemes: response.near_miss_schemes || [],
            explanation: response.response,
            profile: response.metadata?.profile
          })
        } else {
          // Otherwise load from API
          loadResults(session.session_id)
        }
      }

      // Update session state
      if (onSessionUpdate) {
        onSessionUpdate((prev) => ({
          ...prev,
          messages: [...(prev?.messages || []), userMessage, assistantMessage],
          stage: response.stage,
          is_complete: complete
        }))
      }

    } catch (err) {
      console.error('Failed to send message:', err)

      // Show error message
      const errorMessage = {
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date().toISOString(),
        isError: true
      }
      setMessages((prev) => [...prev, errorMessage])

    } finally {
      isLoadingRef.current = false
      setIsLoading(false)
    }
  }

  const handleQuickChipClick = (message) => {
    handleSendMessage(message)
  }

  const handleVoiceInput = (text) => {
    if (text) {
      handleSendMessage(text, true)
    }
  }

  const handleStartOver = () => {
    setMessages([])
    setStage('INTAKE')
    setProgress(0)
    setIsComplete(false)
    setResults(null)
    setPendingFields([])
  }

  return (
    <div className="h-[calc(100vh-4rem)] flex flex-col">
      {isComplete && results ? (
        <ResultsDashboard
          results={results}
          onStartOver={handleStartOver}
          sessionId={session?.session_id}
        />
      ) : (
        <>
          <ChatWindow
            messages={messages}
            stage={stage}
            progress={progress}
            language={language}
            onQuickChipClick={handleQuickChipClick}
            isLoading={isLoading}
            pendingFields={pendingFields}
          />
          <ChatInput
            onSend={handleSendMessage}
            onVoiceInput={handleVoiceInput}
            language={language}
            disabled={isLoading || !session || sessionLoading}
          />
        </>
      )}
    </div>
  )
}

export default ChatPage
