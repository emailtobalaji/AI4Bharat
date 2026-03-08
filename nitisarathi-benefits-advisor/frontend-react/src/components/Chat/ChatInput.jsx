import { useState } from 'react'
import { Send, Mic, MicOff, Loader2 } from 'lucide-react'
import VoiceRecorder from './VoiceRecorder'

const placeholders = {
  en: 'Type your message...',
  hi: 'अपना संदेश टाइप करें...',
  mr: 'तुमचा संदेश टाइप करा...'
}

function ChatInput({ onSend, onVoiceInput, language, disabled }) {
  const [message, setMessage] = useState('')
  const [isRecording, setIsRecording] = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (message.trim() && !disabled) {
      onSend(message.trim())
      setMessage('')
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  const handleVoiceResult = (text) => {
    if (text) {
      onVoiceInput(text)
    }
    setIsRecording(false)
  }

  const placeholder = placeholders[language] || placeholders.en

  return (
    <div className="border-t border-border-light bg-white p-4">
      <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
        <div className="flex items-end gap-3">
          {/* Voice Recorder */}
          <VoiceRecorder
            isRecording={isRecording}
            onStart={() => setIsRecording(true)}
            onStop={handleVoiceResult}
            onCancel={() => setIsRecording(false)}
            language={language}
            disabled={disabled}
          />

          {/* Text Input */}
          <div className="flex-1 relative">
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              disabled={disabled || isRecording}
              rows={1}
              className="w-full px-4 py-3 pr-12 border border-border-light rounded-xl resize-none
                         focus:outline-none focus:border-primary-orange focus:ring-1 focus:ring-primary-orange
                         placeholder:text-text-light disabled:bg-gray-50 disabled:cursor-not-allowed"
              style={{ maxHeight: '120px' }}
            />
          </div>

          {/* Send Button */}
          <button
            type="submit"
            disabled={!message.trim() || disabled}
            className="w-12 h-12 bg-primary-orange text-white rounded-xl flex items-center justify-center
                       hover:bg-primary-orange-dark transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {disabled ? (
              <Loader2 size={20} className="animate-spin" />
            ) : (
              <Send size={20} />
            )}
          </button>
        </div>

        {/* Recording indicator */}
        {isRecording && (
          <div className="mt-2 text-center text-sm text-primary-orange animate-pulse">
            Recording... Speak now
          </div>
        )}
      </form>
    </div>
  )
}

export default ChatInput
