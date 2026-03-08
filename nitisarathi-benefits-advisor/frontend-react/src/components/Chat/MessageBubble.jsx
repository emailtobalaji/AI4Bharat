import { User } from 'lucide-react'
import FamilyMembersTable from './FamilyMembersTable'

function MessageBubble({ role, content, timestamp, metadata }) {
  const isUser = role === 'user'

  return (
    <div className={`flex items-start gap-3 animate-slide-up ${isUser ? 'flex-row-reverse' : ''}`}>
      {/* Avatar */}
      <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
        isUser ? 'bg-primary-orange' : 'bg-primary-orange/10'
      }`}>
        {isUser ? (
          <User size={16} className="text-white" />
        ) : (
          <span className="text-primary-orange text-sm font-medium">N</span>
        )}
      </div>

      {/* Message Content */}
      <div className={`max-w-[70%] ${isUser ? 'message-user' : 'message-assistant'}`}>
        <div className="whitespace-pre-wrap">{content}</div>
        {metadata?.familyMembers && (
          <FamilyMembersTable members={metadata.familyMembers} />
        )}
        {timestamp && (
          <div className={`text-xs mt-1 ${isUser ? 'text-white/70' : 'text-text-muted'}`}>
            {formatTimestamp(timestamp)}
          </div>
        )}
      </div>
    </div>
  )
}

function formatTimestamp(timestamp) {
  const date = new Date(timestamp)
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export default MessageBubble
