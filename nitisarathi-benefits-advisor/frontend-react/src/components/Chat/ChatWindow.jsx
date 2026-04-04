import { useRef, useEffect } from 'react'
import MessageBubble from './MessageBubble'
import ProgressIndicator from '../Common/ProgressIndicator'
import QuickChip from '../Common/QuickChip'
import { Sparkles } from 'lucide-react'

const quickChips = [
  { icon: '🌾', label: 'I am a farmer', message: 'I am a farmer looking for agriculture benefits' },
  { icon: '🎓', label: 'I am a student', message: 'I am a student looking for education scholarships' },
  { icon: '👴', label: 'I am a senior citizen', message: 'I am a senior citizen looking for pension schemes' },
  { icon: '🏠', label: 'I need housing support', message: 'I need help with housing schemes' }
]

const welcomeMessages = {
  en: {
    greeting: "Welcome to NitiSarathi!",
    subtitle: "Your AI-powered assistant for discovering government schemes and benefits you're eligible for.",
    prompt: "Tell me about yourself to get started:"
  },
  hi: {
    greeting: "नीतिसारथी में आपका स्वागत है!",
    subtitle: "सरकारी योजनाओं और लाभों की खोज के लिए आपका AI-संचालित सहायक।",
    prompt: "शुरू करने के लिए अपने बारे में बताएं:"
  },
  mr: {
    greeting: "नीतिसारथीमध्ये आपले स्वागत आहे!",
    subtitle: "सरकारी योजना आणि फायद्यांसाठी तुमचा AI-चालित सहाय्यक।",
    prompt: "सुरू करण्यासाठी तुमच्याबद्दल सांगा:"
  }
}

function ChatWindow({ messages, stage, progress, language, onQuickChipClick, isLoading, pendingFields, intakeProgress }) {
  const messagesEndRef = useRef(null)
  const texts = welcomeMessages[language] || welcomeMessages.en

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const showWelcome = messages.length === 0

  const showNoMoreChip = !isLoading && pendingFields?.includes('other_members')
  const showCorrectionChip = !isLoading && pendingFields?.includes('correction_confirm')
  const showRelationshipChips = !isLoading && pendingFields?.includes('member_details')
  const showHouseholdSkip = !isLoading && (
    pendingFields?.includes('housing_type') || pendingFields?.includes('caste_category')
  )

  return (
    <div className="flex-1 overflow-y-auto p-6">
      {/* Progress Indicator */}
      {!showWelcome && (
        <div className="mb-6">
          <ProgressIndicator stage={stage} progress={progress} />
          {intakeProgress?.current_step && (
            <p className="text-xs text-text-muted mt-2">
              Step {intakeProgress.current_step}/{intakeProgress.total_steps}
            </p>
          )}
        </div>
      )}

      {/* Welcome Screen */}
      {showWelcome && (
        <div className="max-w-2xl mx-auto text-center py-12 animate-fade-in">
          <div className="w-20 h-20 bg-primary-orange/10 rounded-full flex items-center justify-center mx-auto mb-6">
            <Sparkles size={40} className="text-primary-orange" />
          </div>
          <h1 className="text-2xl font-semibold text-text-dark mb-3">
            {texts.greeting}
          </h1>
          <p className="text-text-muted mb-8 max-w-md mx-auto">
            {texts.subtitle}
          </p>
          <p className="text-sm text-text-muted mb-4">{texts.prompt}</p>
          <div className="flex flex-wrap justify-center gap-3">
            {quickChips.map((chip, index) => (
              <QuickChip
                key={index}
                icon={chip.icon}
                label={chip.label}
                onClick={() => onQuickChipClick(chip.message)}
              />
            ))}
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="max-w-3xl mx-auto space-y-4">
        {messages.map((message, index) => (
          <MessageBubble
            key={index}
            role={message.role}
            content={message.content}
            timestamp={message.timestamp}
            metadata={message.metadata}
          />
        ))}

        {/* Quick Actions based on stage */}
        {showNoMoreChip && (
          <div className="flex justify-center gap-3 mt-4">
            <QuickChip
              icon="✅"
              label="No more members"
              onClick={() => onQuickChipClick('no more')}
            />
          </div>
        )}
        {showCorrectionChip && (
          <div className="flex justify-center gap-3 mt-4">
            <QuickChip icon="👍" label="Yes" onClick={() => onQuickChipClick('yes')} />
            <QuickChip icon="✍️" label="No" onClick={() => onQuickChipClick('no')} />
          </div>
        )}
        {showRelationshipChips && (
          <div className="flex flex-wrap justify-center gap-3 mt-4">
            {['wife', 'husband', 'son', 'daughter', 'mother', 'father'].map((rel) => (
              <QuickChip
                key={rel}
                icon="👤"
                label={rel}
                onClick={() => onQuickChipClick(rel)}
              />
            ))}
          </div>
        )}
        {showHouseholdSkip && (
          <div className="flex justify-center gap-3 mt-4">
            <QuickChip icon="⏭️" label="Skip" onClick={() => onQuickChipClick('skip')} />
          </div>
        )}
        {!isLoading && pendingFields?.length > 0 && (
          <div className="flex justify-center gap-3 mt-4">
            <QuickChip icon="✏️" label="Edit last answer" onClick={() => onQuickChipClick('edit last answer')} />
          </div>
        )}

        {/* Loading indicator */}
        {isLoading && (
          <div className="flex items-start gap-3 animate-slide-up">
            <div className="w-8 h-8 bg-primary-orange/10 rounded-full flex items-center justify-center">
              <span className="text-primary-orange text-sm font-medium">N</span>
            </div>
            <div className="message-assistant">
              <div className="flex gap-1">
                <span className="w-2 h-2 bg-primary-orange rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                <span className="w-2 h-2 bg-primary-orange rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                <span className="w-2 h-2 bg-primary-orange rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>
    </div>
  )
}

export default ChatWindow
